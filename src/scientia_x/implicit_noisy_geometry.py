"""Experimental calibrated noisy implicit polynomial chart discovery.

Error-in-variables refinement uses the local gradient to approximate
orthogonal residual variance. Integer reconstruction is a DECLARED prior
on small coefficients, never an exact proof from noisy measurements.
Only training rows propose equations; independent splits admit/reject.
"""
from itertools import combinations
from math import gcd
from hashlib import sha256
import numpy as np
from .implicit_geometry import monomials

def _block(x,width=None):
    a=np.asarray(x,float)
    if a.ndim!=2 or not 16<=len(a)<=4096 or not 2<=a.shape[1]<=16 or (width is not None and width!=a.shape[1]) or not np.isfinite(a).all() or np.max(abs(a))>1000:
        raise ValueError("bounded finite observation matrix required")
    return np.ascontiguousarray(a)

def _design(x,basis):
    # Local monomial values and spatial derivatives, without divisions by
    # zero coordinates (derivatives use exponent lowering).
    n=len(x);k=x.shape[1];m=len(basis)
    a=np.ones((n,m));grad=np.zeros((n,m,k))
    for j,e in enumerate(basis):
        for i,p in enumerate(e):
            if p:a[:,j]*=x[:,i]**p
        for i,p in enumerate(e):
            if not p:continue
            val=np.full(n,float(p))
            for h,q in enumerate(e):
                q-=int(h==i)
                if q:val*=x[:,h]**q
            grad[:,j,i]=val
    return a,grad

def score(a,grad,coeff,sigma):
    residual=a@coeff
    derivative=np.einsum('nmk,m->nk',grad,coeff,optimize=True)
    variance=np.sum((derivative*sigma[None,:])**2,axis=1)
    # A singular gradient is not useful first-order evidence.
    if np.min(variance)<=1e-14:return float('inf')
    return float(np.sqrt(np.mean(residual**2/variance)))

def _fit(a,grad,sigma,mode,relaxed=False):
    scale=np.sqrt(np.mean(a*a,axis=0))
    if np.min(scale)<1e-12:return None
    b=a/scale
    _,s,v=np.linalg.svd(b,full_matrices=False)
    if len(s)<2 or s[-2]<1e-10:return None
    ratio=float(s[-1]/s[-2])
    if ratio>(.98 if relaxed else .23):return None
    coef=v[-1]/scale;coef/=np.max(abs(coef))
    if mode=='irls':
        for _ in range(6):
            derivative=np.einsum('nmk,m->nk',grad,coef,optimize=True)
            den=np.sqrt(np.sum((derivative*sigma[None,:])**2,axis=1))
            den=np.maximum(den,max(np.median(den)*.05,1e-8))
            _,_,v=np.linalg.svd(b/den[:,None],full_matrices=False)
            nxt=v[-1]/scale;nxt/=np.max(abs(nxt))
            if np.dot(nxt,coef)<0:nxt=-nxt
            if np.max(abs(nxt-coef))<1e-9:coef=nxt;break
            coef=nxt
    return coef,ratio

def _moment_fit(x,basis,sigma):
    """Gaussian deconvolution of the polynomial Gram matrix.

    For Y=X+N(0,sigma^2), E[H_k(Y;sigma^2)|X]=X^k. Thus a product
    of per-coordinate corrected monomials estimates each clean Gram entry.
    Finite-sample corrected Gram need not be PSD: this only proposes
    a direction, independently tested on actual noisy observations.
    """
    d=max(sum(e) for e in basis)
    h=[np.ones_like(x),x.copy()]
    for k in range(2,2*d+1):h.append(x*h[-1]-(k-1)*sigma[None,:]**2*h[-2])
    moments={}
    def moment(e):
        if e not in moments:
            v=np.ones(len(x))
            for j,k in enumerate(e):
                if k:v*=h[k][:,j]
            moments[e]=float(np.mean(v))
        return moments[e]
    m=len(basis);G=np.empty((m,m))
    for i,e in enumerate(basis):
        for j in range(i,m):
            G[i,j]=G[j,i]=moment(tuple(a+b for a,b in zip(e,basis[j])))
    scale=np.sqrt(np.maximum(np.diag(G),1e-10))
    if np.min(np.diag(G))<=0:return None
    values,v=np.linalg.eigh(G/(scale[:,None]*scale[None,:]))
    if len(values)<2 or values[1]<=1e-10:return None
    ratio=float(np.sqrt(abs(values[0])/values[1]))
    # No hard gap assertion: lattice admission plus four separate observed
    # blocks, not eigenvalue separation, decides the noisy proposal.
    coef=v[:,0]/scale;coef/=np.max(abs(coef))
    return coef,ratio


def _integer_candidate(coef,a,grad,sigma,max_coefficient):
    # Integer prior: primitive vectors with largest coefficient <= bound.
    # Enumerate explicit amplitude scales, not arbitrary denominator lcms.
    if coef[np.argmax(abs(coef))]<0:coef=-coef
    seen=set();candidates=[]
    for q in range(1,max_coefficient+1):
        v=np.rint(coef*q).astype(int)
        if not np.any(v):continue
        common=gcd(*map(abs,v));v//=common
        if v[np.flatnonzero(v)[0]]<0:v=-v
        key=tuple(map(int,v))
        if key in seen:continue
        seen.add(key)
        # Reject zero/constant-only equations before gradient normalization.
        if not np.any(v[1:]):continue
        res=score(a,grad,v,sigma)
        # Fixed, disclosed preference for smaller rational description;
        # criterion uses training data only.
        if res<=1.65:
            objective=res**2+.035*sum(np.log2(1+abs(j)) for j in v)+.025*np.count_nonzero(v)
            candidates.append((objective,res,key))
    return min(candidates) if candidates else None

def discover_noisy(observations,sigma,*,degree=3,max_scope=3,mode='irls',max_coefficient=16):
    x=_block(observations);p=x.shape[1];sigma=np.asarray(sigma,float)
    if sigma.shape!=(p,) or not np.isfinite(sigma).all() or not np.all((sigma>0)&(sigma<1)):
        raise ValueError("positive calibrated noise standard deviations required")
    if mode not in ('tls','irls','lattice','moment') or type(degree) is not int or not 1<=degree<=3 or type(max_scope) is not int or not 1<=max_scope<=min(p,3) or type(max_coefficient) is not int or not 1<=max_coefficient<=64:
        raise ValueError("search bounds")
    proposed=[];fits=0
    # One relation per minimal variable support; do not extend an already
    # discovered chart in this noisy prototype. Overlapping/multiple laws
    # are an explicit limitation, unlike the exact graded engine.
    for k in range(1,max_scope+1):
        for scope in combinations(range(p),k):
            if any(set(z['scope']).issubset(scope) for z in proposed):continue
            local=x[:,scope];noise=sigma[list(scope)]
            for d in range(1,degree+1):
                basis=monomials(k,d);a,grad=_design(local,basis);fits+=1
                fit=(_moment_fit(local,basis,noise) if mode=='moment' else _fit(a,grad,noise,'irls' if mode=='lattice' else mode,relaxed=mode=='lattice'))
                if fit is None:continue
                coef,ratio=fit
                candidate=_integer_candidate(coef,a,grad,noise,max_coefficient)
                continuous_score=score(a,grad,coef,noise)
                if candidate is None or (mode in ('tls','irls') and continuous_score>1.65):continue
                _,res,v=candidate;v=np.array(v)
                # Full support and all terms constrained by both training halves.
                used={i for j,e in enumerate(basis) if v[j] for i,q in enumerate(e) if q}
                if used!=set(range(k)):continue
                if max(score(a[:len(a)//2],grad[:len(a)//2],v,noise),
                       score(a[len(a)//2:],grad[len(a)//2:],v,noise))>1.9:continue
                proposed.append(dict(scope=list(scope),degree=d,terms=[[list(e),int(q)] for e,q in zip(basis,v) if q],
                    train_scaled_rms=res,continuous_coefficients=coef.tolist(),continuous_train_scaled_rms=continuous_score if np.isfinite(continuous_score) else None,singular_ratio=ratio))
                break
    return dict(schema="noisy-implicit-v1",width=p,degree=degree,max_scope=max_scope,mode=mode,
        noise_sigma=sigma.tolist(),training_binding=sha256(x.tobytes()).hexdigest(),training_rows=len(x),max_coefficient=max_coefficient,chart_fits=fits,proposals=proposed)


def verify_noisy(proposal,observations,*,adjudication,forward,replication,sigma_by_split=None):
    """Independent gradient evaluation, no fitting or candidate alteration."""
    width=proposal['width'];sigma=np.asarray(proposal['noise_sigma'],float)
    train=_block(observations,width)
    if proposal.get('schema')!='noisy-implicit-v1' or proposal.get('training_binding')!=sha256(train.tobytes()).hexdigest() or proposal.get('training_rows')!=len(train):
        raise ValueError("training binding mismatch")
    if sigma.shape!=(width,) or not np.isfinite(sigma).all() or not np.all((sigma>0)&(sigma<1)):
        raise ValueError("invalid noise calibration")
    blocks={k:_block(x,width) for k,x in [('adjudication',adjudication),('forward',forward),('replication',replication)]}
    split_noise={k:sigma for k in blocks}
    if sigma_by_split is not None:
        if not isinstance(sigma_by_split,dict) or not set(sigma_by_split).issubset(blocks):
            raise ValueError("invalid calibration splits")
        for k,v in sigma_by_split.items():
            a=np.asarray(v,float)
            if a.shape!=(width,) or not np.isfinite(a).all() or not np.all((a>0)&(a<1)):
                raise ValueError("invalid independent calibration")
            split_noise[k]=a
    seen={r.tobytes() for r in train}
    for block in blocks.values():
        u={r.tobytes() for r in block}
        if seen&u:raise ValueError("overlapping validation observations")
        seen.update(u)
    statuses=[]
    for rec in proposal['proposals']:
        scope=rec['scope'];results={}
        if not isinstance(scope,list) or not 1<=len(scope)<=proposal['max_scope'] or any(type(i) is not int or not 0<=i<width for i in scope) or sorted(set(scope))!=scope:
            raise ValueError("proposal scope")
        if type(rec['degree']) is not int or not 1<=rec['degree']<=proposal['degree'] or not rec['terms']:
            raise ValueError("proposal degree")
        seen_terms=set();ints=[]
        for e,c in rec['terms']:
            if not isinstance(e,list) or len(e)!=len(scope) or any(type(k) is not int or k<0 for k in e) or sum(e)>rec['degree'] or tuple(e) in seen_terms or type(c) is not int or not 0<abs(c)<=proposal['max_coefficient']:
                raise ValueError("invalid polynomial proposal")
            seen_terms.add(tuple(e));ints.append(c)
        if gcd(*map(abs,ints))!=1:raise ValueError("nonprimitive proposal")
        for name,x in blocks.items():
            value=np.zeros(len(x));derivative=np.zeros((len(x),len(scope)))
            for e,c in rec['terms']:
                v=np.full(len(x),float(c))
                for i,k in zip(scope,e):v*=x[:,i]**k
                value+=v
                for j,k in enumerate(e):
                    if not k:continue
                    v=np.full(len(x),float(c*k))
                    for h,i in enumerate(scope):v*=x[:,i]**(e[h]-int(h==j))
                    derivative[:,j]+=v
            den=np.sum((derivative*split_noise[name][scope][None,:])**2,axis=1)
            z=np.sqrt(np.mean(value**2/den)) if np.min(den)>1e-14 else float('inf')
            results[name]=float(z) if np.isfinite(z) else None
        statuses.append(dict(scope=scope,terms=rec['terms'],scaled_rms=results,admitted=all(v is not None and v<=2. for v in results.values())))
    return dict(admitted=sum(z['admitted'] for z in statuses),statuses=statuses,
        scope="first-order calibrated residual validation, not a proof of law uniqueness")
