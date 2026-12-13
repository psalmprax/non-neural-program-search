"""Separate structural identification from train-selected point prediction.

Nested, contiguous interior blocks test interpolation across gaps. The
evaluation is retrospective and supplies no exchangeability guarantee.
The predictor refuses extrapolation; no held-out labels select a method.
"""
from time import process_time_ns, monotonic_ns

import numpy as np
from scipy.interpolate import PchipInterpolator

from .hidden_structure import _rows, _digest, fit_transition, predict, assess


def _models(train, proposal, x):
    a,b,_=train.T
    x=np.asarray(x,dtype=float)
    if x.ndim!=1 or not 1<=len(x)<=128 or not np.isfinite(x).all():
        raise ValueError("bounded finite prediction coordinates")
    if np.any((x<a[0])|(x>a[-1])):
        raise ValueError("extrapolation outside observed support")
    models={"linear":np.interp(x,a,b),"pchip":PchipInterpolator(a,b)(x)}
    if "smooth" in proposal:
        models["smooth"]=predict(proposal["smooth"],x)
    if proposal["status"]=="CANDIDATE":
        models["joined"]=predict(proposal["alternative"],x)
    return {k:v for k,v in models.items() if np.isfinite(v).all()}


def _block_indices(n):
    count=max(2,n//8)
    for start in (n//5,n//2,4*n//5):
        start=min(start,n-1-count)
        yield np.arange(start,start+count)


def fit_predictor(training,*,max_fits=48_000):
    """Choose one predictor from blocked training-only loss, then freeze it."""
    train=_rows(training,24)
    losses=[]
    fits=0
    for ix in _block_indices(len(train)):
        mask=np.ones(len(train),dtype=bool)
        mask[ix]=False
        fit=fit_transition(train[mask],max_fits=max_fits)
        fits+=fit["fits"]
        x,y,_=train[ix].T
        losses.append({k:float(np.mean(abs(p-y))) for k,p in _models(train[mask],fit,x).items()})
    final=fit_transition(train,max_fits=max_fits)
    fits+=final["fits"]
    available=_models(train,final,train[:,0])
    common=set.intersection(set(available),*(set(x) for x in losses))
    scores={k:float(np.mean([r[k] for r in losses])) for k in sorted(common)}
    method=min(scores,key=lambda k:(scores[k],k))
    return dict(schema=1,selected=method,training=train.tolist(),scores=scores,
                folds=losses,fit=final,fits=fits,max_fits=max_fits)


def predict_frozen(frozen,coordinates):
    train=_rows(frozen["training"],24)
    return _models(train,frozen["fit"],coordinates)[frozen["selected"]]


def evaluate(training,holdout,*,max_fits=48_000):
    start,wall=process_time_ns(),monotonic_ns()
    rows,test=_rows(training,24),_rows(holdout,4)
    if (test[0,0]<=rows[0,0] or test[-1,0]>=rows[-1,0]
            or np.intersect1d(rows[:,0],test[:,0]).size):
        raise ValueError("disjoint interior evaluation required")
    frozen=fit_predictor(rows,max_fits=max_fits)
    x,y,_=test.T
    estimates=_models(rows,frozen["fit"],x)
    scores={k:float(np.mean(abs(p-y))) for k,p in estimates.items()}
    # Independently grade the structural claim using the existing one-submit
    # rule. Prediction selection does not change that verdict.
    structure=assess(rows,test,max_fits=max_fits)
    cost=structure.pop("cost")
    result=dict(schema=1,frozen=frozen,frozen_digest=_digest(frozen),
                evaluation_digest=_digest(test.tolist()),prediction_mae=scores,
                selected_mae=scores[frozen["selected"]],structure=structure,
                predictions=estimates[frozen["selected"]].tolist(),scored=len(test))
    result["digest"]=_digest(result)
    result["cost"]=dict(cpu_us=(process_time_ns()-start)//1000,
                        wall_us=(monotonic_ns()-wall)//1000,
                        fits=frozen["fits"]+cost["fits"])
    return result


def replay(training,holdout,report,pin,*,max_fits=48_000):
    try:
        fresh=evaluate(training,holdout,max_fits=max_fits)
        a={k:v for k,v in report.items() if k!="cost"}
        b={k:v for k,v in fresh.items() if k!="cost"}
        return (a==b and fresh["digest"]==pin and
                report["cost"]["fits"]==fresh["cost"]["fits"])
    except (ValueError,TypeError,KeyError,ArithmeticError):
        return False
