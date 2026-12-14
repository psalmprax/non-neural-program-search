"""Cluster sign-randomization obstruction tests.

Exact finite-sample null calibration requires independent centrally symmetric
error blocks and an externally fixed additive null prediction. Arbitrary
dependence inside each block is allowed. No fitted nuisance residuals are
treated as exchangeable. Unknown noise scale is allowed.
"""
from itertools import product
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
import numpy as np


def _validate(blocks, width=None):
    if not isinstance(blocks,(list,tuple)) or not 8<=len(blocks)<=16:
        raise ValueError("expected 8–16 independent blocks")
    parsed=[]
    seen=set()
    for block in blocks:
        if not isinstance(block,(list,tuple)) or not 1<=len(block)<=32:
            raise ValueError("expected 1–32 rows per block")
        rows=[]
        for row in block:
            # coordinates, measured response, externally fixed null response
            if not isinstance(row,(tuple,list)) or not 4<=len(row)<=6:
                raise ValueError("invalid row")
            if width is None:
                width=len(row)
            if len(row)!=width or any(type(v) not in (int,float) or not -1e8<=v<=1e8 for v in row):
                raise ValueError("invalid numeric observation")
            x=tuple(float(v) for v in row[:-2])
            if x in seen or any(abs(v)>128 for v in x):
                raise ValueError("duplicate or oversized coordinate")
            seen.add(x)
            rows.append(tuple(map(float,row)))
        parsed.append(sorted(rows))
    return sorted(parsed),seen,width


def _scores(blocks, terms, clip):
    scores=[]
    for block in blocks:
        a=np.array(block)
        x=a[:,:-2]/128.
        # Odd bounded score preserves central symmetry, including heavy tails.
        e=np.clip(a[:,-2]-a[:,-1],-clip,clip)
        features=np.array([np.prod(x**np.array(t),axis=1) for t in terms])
        scores.append(features@e/len(block))
    return np.array(scores)


def _randomization(scores):
    """Enumerate all signs, testing the maximum standardized score."""
    n,k=scores.shape
    scale=np.sqrt(np.sum(scores**2,axis=0))
    scale=np.where(scale>0,scale,1.)
    z=scores/scale
    observed=float(np.max(np.abs(z.sum(axis=0))))
    exceed=0
    # Fixed batches bound working memory; enumeration is exhaustive.
    for start in range(0,1<<n,1024):
        ids=np.arange(start,min(start+1024,1<<n),dtype=np.uint32)
        signs=2*((ids[:,None]>>np.arange(n,dtype=np.uint32))&1).astype(float)-1
        stats=np.max(np.abs(signs@z),axis=1)
        exceed+=int(np.sum(stats>=observed-1e-12))
    return exceed/(1<<n),observed


def assess_calibrated(training,holdout,*,clip,alpha=.05):
    """Prespecified pairwise interaction screen, followed by frozen replication.

    Null values must come from an external fixed model, not these blocks.
    Rejection means departure along interaction features, not proof that the
    null is additive or that an interaction is the unique explanation.
    Block independence and symmetry are caller assumptions.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(clip) not in (int,float) or not 0<clip<=1e8 or type(alpha) not in (int,float) or not 0<alpha<=.05:
        raise ValueError("invalid clip or alpha")
    train,seen,width=_validate(training)
    held,other,_=_validate(holdout,width)
    if seen&other:
        raise ValueError("overlapping coordinates")
    d=width-2
    terms=tuple(t for t in product(range(2),repeat=d) if sum(t)==2)
    a=_scores(train,terms,clip)
    p,stat=_randomization(a)
    direction=a.sum(axis=0)
    # Choose one direction using training only; audit independent blocks.
    index=int(np.argmax(np.abs(direction)/np.maximum(np.sqrt((a*a).sum(axis=0)),1e-300)))
    result=dict(status="UNRESOLVED",training_p=p,statistic=stat,terms=terms,
                selected=terms[index],direction=int(np.sign(direction[index])),
                holdout_evaluations=0,alpha=alpha,clip=clip,
                training_digest=sha256(json.dumps(train).encode()).hexdigest(),
                holdout_digest=sha256(json.dumps(held).encode()).hexdigest(),
                assumptions="Independent centrally symmetric blocks; externally fixed correct null.")
    if p<=alpha:
        b=_scores(held,(terms[index],),clip)
        q,_=_randomization(b)
        result.update(holdout_evaluations=1,holdout_p=q)
        if q<=alpha and direction[index]*b.sum()>0:
            result["status"]="REPLICATED_NULL_DEPARTURE"
    result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall,
                        sign_patterns=(1<<len(train))+result["holdout_evaluations"]*(1<<len(held)))
    return result
