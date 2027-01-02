"""Experimental scalar ODE family generation, including unknown rational denominators."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from functools import lru_cache
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.integrate import solve_ivp
from scipy.ndimage import gaussian_filter1d
from scipy.signal import savgol_filter
from .raw_weak_discovery import _weights


@dataclass(frozen=True)
class Law:
    family: str
    scale: float
    coefficients: tuple[float,...]
    denominator: tuple[float,float] = (0.,0.)

    def rhs(self,u):
        u=np.asarray(u,dtype=float)
        c=self.coefficients
        value=sum(c[k]*u**k for k in range(4))
        if self.family not in ("polynomial","rational"):
            value=value+c[4]*_basis(self.family,self.scale,u)
        b1,b2=self.denominator
        if self.family=="rational":
            q=1+b1*u+b2*u*u
            if np.any(q<=.1) or not np.isfinite(q).all():
                raise FloatingPointError("rational denominator unsafe")
            value=value/q
        return value


@dataclass(frozen=True)
class OpenDiscovery:
    law: Law | None
    status: str
    screened: int
    finalists: int
    validation_error: float | None = None


def _basis(f,s,u):
    if f=="sin": return np.sin(s*u)
    if f=="cos": return np.cos(s*u)
    if f=="tanh": return np.tanh(s*u)
    if f=="expm1": return np.expm1(s*u)
    raise ValueError("unknown basis")


@lru_cache(maxsize=32)
def _cached_weights(dt,half):
    out=_weights(dt,half,True)
    for arr in out: arr.flags.writeable=False
    return out

def _mom(a,dt,half,derivative=False):
    w,dw,_=_cached_weights(dt,half)
    return sliding_window_view(a,2*half+1)[::8] @ (-dw if derivative else w)


def _parts(a,dt):
    # Equal weight per scale; no derivative data supplied.
    return tuple((half,np.sqrt(len(_mom(a,dt,half)))) for half in (16,32))


def _aggregate(a,dt,parts,derivative=False):
    return np.concatenate([_mom(a,dt,h,derivative)/n for h,n in parts])


def _trace(a,dt):
    a=np.asarray(a,dtype=float)
    if a.ndim!=1 or len(a)<65 or not np.isfinite(a).all() or np.max(np.abs(a))>50:
        raise ValueError("unsupported raw trace")
    a=gaussian_filter1d(a,1.,mode="nearest")
    parts=_parts(a,dt)
    target=_aggregate(a,dt,parts,True)
    poly=np.column_stack([_aggregate(a**k,dt,parts) for k in range(4)])
    rat=np.column_stack([poly, -_aggregate(a*a/2,dt,parts,True),-_aggregate(a*a*a/3,dt,parts,True)])
    return a,parts,target,poly,rat


def _prep_design(trace,dt,family,scale):
    a,parts,y,poly,rat=trace
    if family=="rational": return rat
    if family=="polynomial": return poly
    return np.column_stack([poly,_aggregate(_basis(family,scale,a),dt,parts)])


def _family_grid():
    yield "polynomial",0.
    yield "rational",0.
    for family in ("sin","cos","tanh","expm1"):
        for scale in (.5,1.,1.5,2.):
            yield family,scale
            if family=="expm1": yield family,-scale


def _supports(family,p):
    limit=4 if family=="rational" else 3
    for k in range(1,limit+1):
        for ix in combinations(range(p),k):
            if family=="rational" and (all(i<4 for i in ix) or all(i>=4 for i in ix)): continue
            if family not in ("polynomial","rational") and 4 not in ix: continue
            yield ix


def _fit(x,y,ix):
    z=x[:,ix]
    scale=np.sqrt(np.mean(z*z,axis=0))
    if (scale<=1e-12).any(): return None
    z=z/scale
    if np.linalg.cond(z)>1e5: return None
    c=np.linalg.lstsq(z,y,rcond=None)[0]/scale
    return c if np.isfinite(c).all() else None


def _law(f,s,ix,coefs):
    c=np.zeros(6 if f=="rational" else 4 if f=="polynomial" else 5)
    c[list(ix)]=coefs
    return Law(f,s,tuple(c[:4] if f=="rational" else c),tuple(c[4:]) if f=="rational" else (0.,0.))


def _pole_safe(law,lo,hi):
    if law.family!="rational": return True
    b1,b2=law.denominator
    pts=[lo,hi]
    if b2!=0 and lo<-b1/(2*b2)<hi: pts.append(-b1/(2*b2))
    return min(1+b1*u+b2*u*u for u in pts)>.1


def _loss(law,tr,dt):
    a,parts,y,_,_=tr
    try:
        rhs=law.rhs(a)
    except FloatingPointError:
        return float("inf")
    return float(np.linalg.norm(_aggregate(rhs,dt,parts)-y)/max(np.linalg.norm(y),1e-12))


def _gate(law,validation,dt):
    obs=np.asarray(validation,dtype=float)
    if len(obs)<34: return False,None
    for part in np.array_split(obs,2):
        a=gaussian_filter1d(part,1.,mode="nearest")
        try: rhs=law.rhs(a)
        except FloatingPointError: return False,None
        y=_mom(a,dt,8,True); prediction=_mom(rhs,dt,8)
        error=np.linalg.norm(prediction-y)/max(np.linalg.norm(y),1e-12)
        if not np.isfinite(error) or error>.65: return False,None
    calls=0
    def rhs(t,u):
        nonlocal calls
        calls+=1
        if calls>5000 or np.max(np.abs(u))>50 or not np.isfinite(u).all(): raise FloatingPointError
        return law.rhs(u)
    initial=gaussian_filter1d(obs,1.,mode="nearest")[0]
    ts=np.arange(len(obs))*dt
    try:
        sol=solve_ivp(rhs,(0,ts[-1]),[initial],t_eval=ts,method="RK45",rtol=2e-8,atol=1e-10)
    except (FloatingPointError,ValueError,OverflowError):
        return False,None
    if not sol.success or sol.y.shape[1]!=len(obs): return False,None
    err=float(np.sqrt(np.mean((sol.y[0]-obs)**2))/max(np.std(obs),1e-12))
    return bool(np.isfinite(err) and err<=.15),err


def discover_openbasis(train,validation,*,dt):
    if len(train)!=3 or not np.isfinite(dt) or dt<=0:
        raise ValueError("three scalar training traces and positive dt required")
    tr=[_trace(a,dt) for a in train]
    va=np.asarray(validation,dtype=float)
    if va.ndim!=1 or len(va)<65 or not np.isfinite(va).all():
        raise ValueError("invalid validation trace")
    lo=min(t[0].min() for t in tr); hi=max(t[0].max() for t in tr)
    spread=hi-lo
    if spread<.1*max(1.,abs(lo),abs(hi)):
        return OpenDiscovery(None,"UNIDENTIFIABLE",0,0)
    lo-=.1*spread; hi+=.1*spread
    yy=np.concatenate([t[2] for t in tr])
    if np.linalg.norm(yy)<1e-9: return OpenDiscovery(None,"UNIDENTIFIABLE",0,0)
    amp_noise=[]; weak_noise=[]
    for a in map(np.asarray,train):
        residual=a-savgol_filter(a,41,3)
        parts=_parts(a,dt)
        amp_noise.append(np.std(residual)/max(np.std(a),1e-12))
        weak_noise.append(np.linalg.norm(_aggregate(residual,dt,parts,True))/
                          max(np.linalg.norm(_aggregate(a,dt,parts,True)),1e-12))
    noise_ratio=float(np.median(amp_noise))
    penalty=.001+min(.03,.3*noise_ratio)
    ambiguity=max(1e-5,min(.003,.12*noise_ratio))
    training_limit=max(.002,3*float(np.median(weak_noise)))
    screened=[]; count=0
    for f,s in _family_grid():
        xs=[_prep_design(t,dt,f,s) for t in tr]
        x=np.concatenate(xs)
        for ix in _supports(f,x.shape[1]):
            count+=1
            c=_fit(x,yy,ix)
            if c is None or np.any(c==0): continue
            law=_law(f,s,ix,c)
            if not _pole_safe(law,lo,hi): continue
            if f=="rational":
                loss=float(np.mean([_loss(law,t,dt) for t in tr]))
            else:
                loss=float(np.mean([np.linalg.norm(z[:,ix]@c-t[2])/max(np.linalg.norm(t[2]),1e-12)
                                    for z,t in zip(xs,tr)]))
            if loss>training_limit: continue
            score=loss+penalty*len(ix)
            if np.isfinite(score): screened.append((score,len(ix),f,s,ix,law,xs,c))
    finalists=[]
    for _,k,f,s,ix,law,xs,c in sorted(screened,key=lambda r:r[:5])[:12]:
        errors=[]
        for i in range(3):
            x=np.concatenate([a for j,a in enumerate(xs) if j!=i])
            y=np.concatenate([a[2] for j,a in enumerate(tr) if j!=i])
            cf=_fit(x,y,ix)
            if cf is None or not np.array_equal(np.sign(cf),np.sign(c)): break
            lf=_law(f,s,ix,cf)
            if not _pole_safe(lf,lo,hi): break
            error=_loss(lf,tr[i],dt)
            if not np.isfinite(error) or error>.65: break
            errors.append(error)
        if len(errors)==3: finalists.append((float(np.mean(errors))+penalty*k,k,f,s,ix,law))
    if not finalists: return OpenDiscovery(None,"UNSTABLE_SUPPORT",count,0)
    finalists.sort(key=lambda r:r[:5])
    best=finalists[0]
    if any(r[0]-best[0]<=ambiguity for r in finalists[1:]):
        return OpenDiscovery(best[-1],"AMBIGUOUS",count,len(finalists))
    ok,err=_gate(best[-1],va,dt)
    return OpenDiscovery(best[-1],"ADMITTED" if ok else "ROLLOUT_REFUSED",count,len(finalists),err)
