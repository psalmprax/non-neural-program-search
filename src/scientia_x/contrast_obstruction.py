"""Nuisance-free interaction screening using exact rectangular contrasts.

For any additive response g(x)+h(y)+sum(other coordinate effects),
the alternating sum on a rectangle vanishes, regardless of the unknown
functions. Independent blocks with centrally symmetric errors permit
finite sign randomization. This does not assume Gaussian noise or known
variance, nor identify the causal source of a contrast.
"""
from fractions import Fraction
from itertools import combinations
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
import numpy as np
from .calibrated_obstruction import _randomization


def _contrasts(blocks, width=None):
    if not isinstance(blocks,(list,tuple)) or not 8<=len(blocks)<=16:
        raise ValueError("expected 8–16 independent rectangle blocks")
    seen=set()
    out=[]
    for block in blocks:
        if not isinstance(block,(list,tuple)) or len(block)!=4:
            raise ValueError("each block must contain one four-corner rectangle")
        rows={}
        for row in block:
            if not isinstance(row,(list,tuple)) or not 3<=len(row)<=5:
                raise ValueError("expected coordinates and response")
            if width is None:
                width=len(row)
            if len(row)!=width or any(type(v) not in (int,float) or not -1e8<=v<=1e8 for v in row):
                raise ValueError("invalid bounded observation")
            x=tuple(Fraction(v) for v in row[:-1])
            if x in seen or any(abs(v)>128 for v in x):
                raise ValueError("duplicate or oversized coordinate")
            seen.add(x)
            rows[x]=Fraction(row[-1])
        axes=[sorted({x[j] for x in rows}) for j in range(width-1)]
        varying=tuple(j for j,a in enumerate(axes) if len(a)>1)
        if len(varying)!=2 or any(len(axes[j])!=2 for j in varying):
            raise ValueError("not an axis-aligned rectangle")
        i,j=varying
        value=sum(y*(1 if (x[i]==axes[i][0])==(x[j]==axes[j][0]) else -1)
                  for x,y in rows.items())
        out.append((varying,value,tuple(sorted(rows.items()))))
    return sorted(out,key=lambda r:r[2]),seen,width


def assess_contrasts(training,holdout,*,clip,alpha=.05):
    """Test unknown additive functions without fitting nuisance coefficients.

    Each block measures one rectangle at distinct coordinates. Pair coverage
    must match in both partitions; clipping is fixed before observing labels.
    The null is additivity on sampled rectangles, with independent centrally
    symmetric block errors. Rejection is not causal identification.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(clip) not in (int,float) or not 0<clip<=1e8 or type(alpha) not in (int,float) or not 0<alpha<=.05:
        raise ValueError("invalid clip or alpha")
    train,seen,width=_contrasts(training)
    held,other,_=_contrasts(holdout,width)
    if seen&other:
        raise ValueError("overlapping coordinates")
    pairs=tuple(sorted({r[0] for r in train}))
    if set(pairs)!={r[0] for r in held}:
        raise ValueError("pair coverage differs")
    def score(rows):
        return np.array([[float(max(-clip,min(clip,v))) if pair==p else 0.
                          for p in pairs] for pair,v,_ in rows])
    a=score(train)
    p,t=_randomization(a)
    direction=a.sum(axis=0)
    index=int(np.argmax(np.abs(direction)/np.maximum(np.sqrt((a*a).sum(axis=0)),1e-300)))
    def digest(rows):
        return sha256(json.dumps([[list(pair),str(v),[[list(map(str,x)),str(y)] for x,y in r]]
                                  for pair,v,r in rows]).encode()).hexdigest()
    result=dict(status="UNRESOLVED",training_p=p,statistic=t,selected=pairs[index],
                direction=int(np.sign(direction[index])),holdout_evaluations=0,
                training_digest=digest(train),holdout_digest=digest(held),
                alpha=alpha,clip=clip,
                interpretation="Departure from additivity on sampled rectangles, not causality.")
    if p<=alpha:
        b=score(held)[:,index:index+1]
        q,_=_randomization(b)
        result.update(holdout_evaluations=1,holdout_p=q)
        if q<=alpha and direction[index]*b.sum()>0:
            result["status"]="REPLICATED_ADDITIVITY_OBSTRUCTION"
    result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall,
                        sign_patterns=(1<<len(train))+result["holdout_evaluations"]*(1<<len(held)))
    return result
