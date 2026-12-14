"""Weighted nested polynomial models with known independent Gaussian errors.

The statistical guarantees are conditional on fixed design, known sigma,
correct additive null and independent Gaussian errors. No causal inference.
"""
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns

import numpy as np
from scipy.stats import chi2, norm
from .sparse_obstruction import _basis, _features


def _block(rows, width=None):
    if not isinstance(rows,(list,tuple)) or not 4<=len(rows)<=256:
        raise ValueError("expected 4–256 observations")
    seen=set()
    out=[]
    for row in rows:
        if not isinstance(row,(tuple,list)) or not 4<=len(row)<=6:
            raise ValueError("expected coordinates, value, sigma")
        if width is None:
            width=len(row)
        if len(row)!=width or any(type(v) not in (int,float) or abs(v)>1e8 for v in row):
            raise ValueError("invalid bounded observation")
        if not all(np.isfinite(v) for v in row) or not 1e-6<=row[-1]<=1e8:
            raise ValueError("invalid uncertainty")
        point=tuple(float(v) for v in row[:-2])
        if point in seen or any(abs(v)>128 for v in point):
            raise ValueError("duplicate or oversized coordinate")
        seen.add(point)
        out.append((*point,float(row[-2]),float(row[-1])))
    return np.array(sorted(out)),seen,width


def _fit(x,y,sigma,basis):
    a=np.array([_features(row,basis) for row in x])/sigma[:,None]
    u,s,vt=np.linalg.svd(a,full_matrices=False)
    if len(s)!=len(basis) or s[-1]<=s[0]*1e-8:
        return None
    c=vt.T@((u.T@(y/sigma))/s)
    residual=(y/sigma)-a@c
    covariance=(vt.T/s**2)@vt
    return c,covariance,float(residual@residual),float(s[0]/s[-1])


def assess_noisy(training,holdout,*,degree=2,alpha=0.01):
    """Single prespecified nested test followed by independent frozen audit.

    The holdout test is marginal predictive goodness of fit with the full
    coefficient covariance included; no alternative is tried after failure.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(degree) is not int or not 2<=degree<=3 or type(alpha) not in (int,float) or not 0<alpha<=.05:
        raise ValueError("invalid degree or alpha")
    train,seen,width=_block(training)
    held,other,_=_block(holdout,width)
    if seen & other:
        raise ValueError("overlapping coordinates")
    basis=_basis(width-2,degree)
    additive=tuple(i for i in basis if sum(k>0 for k in i)<=1)
    result=dict(status="UNRESOLVED",reason="insufficient_evidence",holdout_evaluations=0,
                basis=basis,degree=degree,alpha=alpha,
                training_digest=sha256(train.tobytes()).hexdigest(),
                holdout_digest=sha256(held.tobytes()).hexdigest(),
                assumptions="Fixed design; independent Gaussian noise with known standard deviations.")
    def finish():
        result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
        return result
    if len(train)<len(basis)+5:
        return finish()
    center=train[:,:-2].mean(axis=0)
    scale=train[:,:-2].std(axis=0)
    if min(scale)<=1e-8:
        result["reason"]="degenerate_design"
        return finish()
    x=(train[:,:-2]-center)/scale
    if np.max(np.abs(x))>32:
        result["reason"]="unstable_design"
        return finish()
    args=(x,train[:,-2],train[:,-1])
    full,base=_fit(*args,basis),_fit(*args,additive)
    if full is None or base is None:
        result["reason"]="ill_conditioned"
        return finish()
    c,cov,q,condition=full
    delta=max(0.,base[2]-q)
    p=float(chi2.sf(delta,len(basis)-len(additive)))
    adequacy=float(chi2.sf(q,len(train)-len(basis)))
    result["model"]=dict(center=center.tolist(),scale=scale.tolist(),coefficients=c.tolist(),
                         covariance=cov.tolist(),condition=condition)
    result["training"]=dict(delta_chi2=delta,p_value=p,adequacy_p=adequacy)
    if p>alpha or adequacy<alpha:
        return finish()
    hx=(held[:,:-2]-center)/scale
    if np.max(np.abs(hx))>32:
        result["reason"]="unsupported_extrapolation"
        return finish()
    design=np.array([_features(row,basis) for row in hx])
    pred=design@c
    residual=held[:,-2]-pred
    predictive=np.diag(held[:,-1]**2)+design@cov@design.T
    try:
        l=np.linalg.cholesky(predictive)
        z=np.linalg.solve(l,residual)
    except np.linalg.LinAlgError:
        result["reason"]="unstable_predictive_covariance"
        return finish()
    audit=float(chi2.sf(float(z@z),len(held)))
    base_pred=np.array([_features(row,additive) for row in hx])@base[0]
    full_loss=float(np.sum((residual/held[:,-1])**2))
    base_loss=float(np.sum(((held[:,-2]-base_pred)/held[:,-1])**2))
    result.update(holdout_evaluations=1,predictions=pred.tolist(),
                  holdout=dict(adequacy_p=audit,full_loss=full_loss,additive_loss=base_loss))
    if audit>=alpha and full_loss<base_loss:
        result.update(status="VALIDATED_INTERACTION",reason="conditional_statistical_evidence")
    else:
        result["reason"]="frozen_holdout_failed"
    return finish()
