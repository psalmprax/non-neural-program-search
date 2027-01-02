"""Experimental multiscale support selection with unchanged PR #58 admission gate."""
from __future__ import annotations

from itertools import combinations
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import gaussian_filter1d

from .raw_weak_discovery import RawDiscovery, _weights, _strict_gate


def multiscale_features(values, dt, dx, mode):
    if mode not in ("local","spectral"):
        raise ValueError("unknown mode")
    a=np.asarray(values,dtype=float)
    if a.ndim!=(1 if dx is None else 2) or not np.isfinite(a).all() or len(a)<65:
        raise ValueError("bad trace")
    if not np.isfinite(dt) or dt<=0 or dx is not None and (not np.isfinite(dx) or dx<=0 or a.shape[1]<17):
        raise ValueError("bad grid")
    a=gaussian_filter1d(a,1,axis=0,mode="nearest")
    if dx is not None and mode=="spectral":
        # Restrict spatial frequencies without a model-specific wave number.
        sp=np.fft.fft(a,axis=1)
        k=2*np.pi*np.fft.fftfreq(a.shape[1],dx)
        mask=np.abs(np.fft.fftfreq(a.shape[1])*a.shape[1])<=max(2,a.shape[1]//8)
        sp[:,~mask]=0
        a=np.fft.ifft(sp,axis=1).real
        ux=np.fft.ifft(sp*(1j*k),axis=1).real
        uxx=np.fft.ifft(sp*(-k*k),axis=1).real
    elif dx is not None:
        a=gaussian_filter1d(a,1,axis=1,mode="wrap")
    out=[]
    for half in (16,32):
        wt,dwt,_=_weights(dt,half,True)
        def tm(v,w):
            return sliding_window_view(v,len(w),axis=0)[::8] @ w
        if dx is None:
            cols=[tm(v,wt) for v in (np.ones_like(a),a,a*a,a*a*a)]
            target=tm(a,-dwt)
        elif mode=="spectral":
            cols=[tm(v,wt)[:,::4] for v in (np.ones_like(a),a,a*a,a*a*a,ux,uxx)]
            target=tm(a,-dwt)[:,::4]
        else:
            w,dw,ddw=_weights(dx,8,True)
            def sm(v,weight):
                return sliding_window_view(np.pad(v,((0,0),(8,8)),mode="wrap"),17,axis=1)[:,::4] @ weight
            cols=[sm(tm(v,wt),w) for v in (np.ones_like(a),a,a*a,a*a*a)]
            cols.extend([sm(tm(a,wt),-dw),sm(tm(a,wt),ddw)])
            target=sm(tm(a,-dwt),w)
        x=np.column_stack([v.ravel() for v in cols])
        y=target.ravel()
        # Each scale contributes equal aggregate squared loss.
        norm=np.sqrt(len(y))
        out.append((x/norm,y/norm))
    return np.concatenate([x for x,y in out]),np.concatenate([y for x,y in out])


def _solve(x,y,indices):
    z=x[:,indices]
    scale=np.sqrt(np.mean(z*z,axis=0))
    if (scale<=1e-12).any() or np.linalg.cond(z/scale)>1e5:
        return None
    c=np.linalg.lstsq(z/scale,y,rcond=None)[0]/scale
    if not np.isfinite(c).all():
        return None
    return c


def discover_multiscale(train, validation, *, dt, dx=None, mode="local"):
    """Train-only finite support search; independent validation never selects."""
    if len(train)!=3:
        raise ValueError("exactly three training traces required")
    tr=[multiscale_features(a,dt,dx,mode) for a in train]
    va=multiscale_features(validation,dt,dx,mode)
    full_x=np.concatenate([x for x,y in tr]); full_y=np.concatenate([y for x,y in tr])
    p=full_x.shape[1]; zero=tuple(0.0 for _ in range(p))
    scale=np.sqrt(np.mean(full_x*full_x,axis=0))
    if (scale<=1e-12).any() or np.linalg.cond(full_x/scale)>1e5 or np.std(full_y)<1e-10:
        return RawDiscovery(zero,"UNIDENTIFIABLE",None,None)
    folds=[]
    for i in range(3):
        fit_x=np.concatenate([x for j,(x,y) in enumerate(tr) if i!=j])
        fit_y=np.concatenate([y for j,(x,y) in enumerate(tr) if i!=j])
        xv,yv=tr[i]
        folds.append((fit_x,fit_y,xv,yv))
    candidates=[]
    for k in range(1,p+1):
        for support in combinations(range(p),k):
            errors=[]; coefs=[]
            for x,y,xv,yv in folds:
                c=_solve(x,y,support)
                if c is None:
                    break
                error=np.linalg.norm(xv[:,support]@c-yv)/max(np.linalg.norm(yv),1e-12)
                if not np.isfinite(error) or error>.65:
                    break
                errors.append(error); coefs.append(c)
            if len(errors)!=3 or not np.all(np.sign(coefs)==np.sign(coefs[0])):
                continue
            candidates.append((float(np.mean(errors))+.015*k,k,support, np.sign(coefs[0])))
    if not candidates:
        return RawDiscovery(zero,"UNSTABLE_SUPPORT",None,None)
    _,_,support,sign=min(candidates,key=lambda x:x[:3])
    selected=_solve(full_x,full_y,support)
    if selected is None or not np.array_equal(np.sign(selected),sign) or not np.all(selected!=0):
        return RawDiscovery(zero,"UNSTABLE_SUPPORT",None,None)
    c=np.zeros(p);c[list(support)]=selected
    x,y=va
    error=float(np.linalg.norm(x@c-y)/max(np.linalg.norm(y),1e-12))
    status="ADMITTED" if np.isfinite(error) and error<=.65 else "VALIDATION_FAILED"
    if status=="ADMITTED" and not _strict_gate(c,validation,dt,dx):
        status="ROLLOUT_REFUSED"
    return RawDiscovery(tuple(c),status,None,error)
