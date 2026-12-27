"""Experimental non-polynomial discovery and compute-bounded chain search.
No production routing. Evaluation is external to these proposers.
"""
from random import Random
import math
from time import process_time_ns
import numpy as np

def binary_chain(n):
    if type(n) is not int or not 1<=n<=65535:raise ValueError('exponent')
    seq=[1];steps=[]
    for bit in bin(n)[3:]:
        j=len(seq)-1;steps.append((j,j));seq.append(seq[j]*2)
        if bit=='1':
            j=len(seq)-1;steps.append((j,0));seq.append(seq[j]+1)
    return tuple(steps)

def chain_search(n,budget,*,seed,policy='adaptive',initial='star',block=64,cpu_budget_ns=None):
    """Pair-capped online revision; optional process CPU deadline includes setup.

    Clock checks occur before each attempted pair, so one attempted pair and
    return bookkeeping may overshoot the deadline. None preserves fixed-pair mode.
    """
    started=process_time_ns() if cpu_budget_ns is not None else None
    if cpu_budget_ns is not None and (type(cpu_budget_ns) is not int or not 1<=cpu_budget_ns<=1_000_000_000):raise ValueError('CPU budget')
    base=binary_chain(n)
    if type(budget) is not int or not 1<=budget<=100000 or type(block) is not int or not 1<=block<=budget or policy not in ('star','general','adaptive') or initial not in ('star','general'):raise ValueError('search bounds')
    rng=Random(seed);best=base;arms=('star','general');scores={a:[0,0] for a in arms};selected=initial if policy=='adaptive' else policy
    chain=[1];steps=[];restarts=0;changes=[];stall=0;count=0;arm_counts={a:0 for a in arms}
    for t in range(budget):
        if started is not None and process_time_ns()-started>=cpu_budget_ns:break
        if t and t%block==0 and policy=='adaptive':
            def priority(a):
                success,visits=scores[a];return (success+1)/(visits+2)+math.sqrt(math.log(t+1)/(visits+1))
            nxt=max(arms,key=lambda a:(priority(a),a==initial))
            if nxt!=selected:changes.append((t,selected,nxt));selected=nxt
        i=len(chain)-1 if selected=='star' else rng.randrange(len(chain));j=rng.randrange(len(chain));v=chain[i]+chain[j];count+=1
        arm_counts[selected]+=1;scores[selected][1]+=1
        if chain[-1]<v<=n:
            chain.append(v);steps.append((i,j));stall=0
            if v==n:
                if len(steps)<len(best):scores[selected][0]+=len(best)-len(steps);best=tuple(steps)
                chain=[1];steps=[];restarts+=1
            elif len(steps)>=len(best)-1:chain=[1];steps=[];restarts+=1
        else:
            stall+=1
            if stall>=16:chain=[1];steps=[];restarts+=1;stall=0
    return {'steps':best,'pair_proposals':count,'arm_proposals':arm_counts,'policy_changes':changes,'restarts':restarts}

def predict(x,model):
    x=np.asarray(x,float);p=np.asarray(model['parameters'],float);family=model['family']
    if not np.isfinite(x).all() or np.any(x<=0) or p.shape!=(2,) or not np.isfinite(p).all():raise ValueError('positive finite predictors and two parameters')
    if family=='linear':y=p[0]+p[1]*x
    elif family=='power':y=p[0]*x**p[1]
    elif family=='saturation':
        if p[1]<=0:raise ValueError('saturation pole')
        y=p[0]*x/(p[1]+x)
    elif family=='shifted_inverse':y=p[0]+p[1]/(1+x)
    elif family=='exponential':y=p[0]*np.exp(-p[1]*x)
    else:raise ValueError('family')
    if not np.isfinite(y).all():raise ValueError('nonfinite prediction')
    return y

def fit_candidates(x,y,*,robust=True,max_nfev=160):
    """Fit bounded competing laws on observed rows only. No holdout exposure."""
    from scipy.optimize import least_squares
    x=np.asarray(x,float);y=np.asarray(y,float)
    if x.ndim!=1 or x.shape!=y.shape or type(max_nfev) is not int or not 1<=max_nfev<=500:raise ValueError('rows')
    good=np.isfinite(x)&np.isfinite(y)&(x>0);x=x[good];y=y[good]
    if len(x)<4 or len(np.unique(x))<3:raise ValueError('insufficient observed rows')
    scale=max(float(np.median(np.abs(y-np.median(y)))),float(np.max(np.abs(y)))*1e-4,1e-9)
    normal=max(float(np.max(np.abs(y))),1e-9);m=float(np.median(y));sx=float(np.median(x))
    specs=[('linear',[m,0],[-100*normal,-100*normal],[100*normal,100*normal]),('power',[m,1],[-100*normal,-4],[100*normal,4]),('saturation',[m,sx],[0,max(sx*1e-5,1e-8)],[100*normal,max(sx*1e4,1)]),('shifted_inverse',[m,0],[-100*normal,-100*normal],[100*normal,100*normal]),('exponential',[m,1/max(sx,1e-8)],[-100*normal,0],[100*normal,100/max(sx,1e-8)])]
    out=[]
    for family,p,lo,hi in specs:
        p=np.clip(p,lo,hi)
        def fun(v):return (predict(x,{'family':family,'parameters':v})-y)/scale
        try:
            fit=least_squares(fun,p,bounds=(lo,hi),loss='soft_l1' if robust else 'linear',max_nfev=max_nfev)
            r=fun(fit.x);out.append({'family':family,'parameters':fit.x.tolist(),'nfev':int(fit.nfev),'observations':int(len(y)),'train_median_absolute_error':float(np.median(np.abs(r))*scale),'converged':bool(fit.success)})
        except (ValueError,FloatingPointError,OverflowError):continue
    return out
