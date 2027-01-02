"""Experimental train-only routing and batched support screening."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.signal import savgol_filter
from .raw_openbasis_discovery import (Law, OpenDiscovery, _aggregate, _family_grid,
    _fit, _gate, _law, _loss, _parts, _pole_safe, _prep_design, _supports, _trace)
from .raw_multiscale_discovery import discover_multiscale


@dataclass(frozen=True)
class RoutedDiscovery:
    law: Law | None
    status: str
    route: str
    screened: int
    finalists: int
    validation_error: float | None = None


def _batched_fits(x,y,supports):
    """Normalized Gram solves in batches, precise SVD for poorly conditioned cases."""
    scale=np.sqrt(np.mean(x*x,axis=0))
    good=scale>1e-12
    safe=np.where(good,scale,1.)
    z=x/safe
    gram=z.T@z
    rhs=z.T@y
    result=[]
    for k in sorted(set(map(len,supports))):
        indices=[ix for ix in supports if len(ix)==k and np.all(good[list(ix)])]
        if not indices: continue
        ii=np.array(indices)
        g=gram[ii[:,:,None],ii[:,None,:]]
        eig=np.linalg.eigvalsh(g)
        ratio=np.divide(eig[:,-1],eig[:,0],out=np.full(len(ii),np.inf),where=eig[:,0]>0)
        stable=(eig[:,0]>0)&(ratio<1e8)
        if stable.any():
            c=np.linalg.solve(g[stable],rhs[ii[stable]][...,None])[...,0]/safe[ii[stable]]
            result.extend((indices[j],coefs) for j,coefs in zip(np.flatnonzero(stable),c)
                          if np.isfinite(coefs).all() and np.all(coefs!=0))
        for j in np.flatnonzero(~stable):
            ix=indices[j]
            coefs=_fit(x,y,ix)
            if coefs is not None and np.all(coefs!=0): result.append((ix,coefs))
    return result


def _noise(train,dt):
    amp=[]; weak=[]
    for a in map(np.asarray,train):
        residual=a-savgol_filter(a,41,3)
        parts=_parts(a,dt)
        amp.append(np.std(residual)/max(np.std(a),1e-12))
        weak.append(np.linalg.norm(_aggregate(residual,dt,parts,True))/
                    max(np.linalg.norm(_aggregate(a,dt,parts,True)),1e-12))
    nr=float(np.median(amp))
    return .001+min(.03,.3*nr),max(1e-5,min(.003,.12*nr)),max(.002,3*float(np.median(weak)))


def _screen(tr,dt,lo,hi,penalty,limit):
    yy=np.concatenate([t[2] for t in tr])
    rows=[]; count=0
    ynorm=[max(np.linalg.norm(t[2]),1e-12) for t in tr]
    for f,s in _family_grid():
        xs=[_prep_design(t,dt,f,s) for t in tr]
        x=np.concatenate(xs)
        supports=list(_supports(f,x.shape[1]));count+=len(supports)
        fits=_batched_fits(x,yy,supports)
        if not fits: continue
        if f!="rational":
            all_c=np.zeros((x.shape[1],len(fits)))
            for j,(ix,c) in enumerate(fits): all_c[list(ix),j]=c
            losses=np.mean([np.linalg.norm(z@all_c-t[2][:,None],axis=0)/n
                            for z,t,n in zip(xs,tr,ynorm)],axis=0)
        else:
            losses=[]
            for ix,c in fits:
                law=_law(f,s,ix,c)
                losses.append(float(np.mean([_loss(law,t,dt) for t in tr])) if _pole_safe(law,lo,hi) else np.inf)
        for (ix,c),loss in zip(fits,losses):
            if np.isfinite(loss) and loss<=limit:
                rows.append((float(loss)+penalty*len(ix),len(ix),f,s,ix,xs,c))
    rows.sort(key=lambda r:r[:5])
    return rows,count


def discover_routed(train,validation,*,dt,mode="router"):
    if mode not in ("router","fast_open") or len(train)!=3 or not np.isfinite(dt) or dt<=0:
        raise ValueError("valid mode, three scalar traces and positive dt required")
    tr=[_trace(a,dt) for a in train]
    va=np.asarray(validation,dtype=float)
    if va.ndim!=1 or len(va)<65 or not np.isfinite(va).all():
        raise ValueError("invalid validation trace")
    lo=min(t[0].min() for t in tr);hi=max(t[0].max() for t in tr); spread=hi-lo
    if spread<.1*max(1.,abs(lo),abs(hi)) or np.linalg.norm(np.concatenate([t[2] for t in tr]))<1e-9:
        return RoutedDiscovery(None,"UNIDENTIFIABLE","none",0,0)
    lo-=.1*spread;hi+=.1*spread
    penalty,ambiguity,limit=_noise(train,dt)
    screened,count=_screen(tr,dt,lo,hi,penalty,limit)
    poly=next((r for r in screened if r[2]=="polynomial"),None)
    nonpoly=next((r for r in screened if r[2]!="polynomial"),None)
    # Route ranking is computed exclusively from training moments; no
    # fallback after validation failure and no gate changes in either path.
    if mode=="router" and poly is not None and (nonpoly is None or poly[0]<=nonpoly[0]+ambiguity):
        r=discover_multiscale(train,va,dt=dt,mode="local")
        law=Law("polynomial",0.,r.coefficients)
        return RoutedDiscovery(law,r.status,"polynomial",count,0,r.validation_error)
    finalists=[]
    yy=np.concatenate([t[2] for t in tr])
    # Exact checked re-fit of the same top-12 screen candidates. No normal
    # equations used for returned parameters or final decisions.
    for _,k,f,s,ix,xs,_ in screened[:12]:
        c=_fit(np.concatenate(xs),yy,ix)
        if c is None or np.any(c==0): continue
        law=_law(f,s,ix,c)
        if not _pole_safe(law,lo,hi): continue
        if float(np.mean([_loss(law,t,dt) for t in tr]))>limit: continue
        errors=[]
        for i in range(3):
            x=np.concatenate([a for j,a in enumerate(xs) if j!=i])
            y=np.concatenate([a[2] for j,a in enumerate(tr) if j!=i])
            cf=_fit(x,y,ix)
            if cf is None or not np.array_equal(np.sign(cf),np.sign(c)): break
            lf=_law(f,s,ix,cf)
            if not _pole_safe(lf,lo,hi): break
            err=_loss(lf,tr[i],dt)
            if not np.isfinite(err) or err>.65: break
            errors.append(err)
        if len(errors)==3: finalists.append((float(np.mean(errors))+penalty*k,k,f,s,ix,law))
    if not finalists: return RoutedDiscovery(None,"UNSTABLE_SUPPORT","open",count,0)
    finalists.sort(key=lambda r:r[:5]);best=finalists[0]
    if any(r[0]-best[0]<=ambiguity for r in finalists[1:]):
        return RoutedDiscovery(best[-1],"AMBIGUOUS","open",count,len(finalists))
    ok,err=_gate(best[-1],va,dt)
    return RoutedDiscovery(best[-1],"ADMITTED" if ok else "ROLLOUT_REFUSED","open",count,len(finalists),err)
