"""Distribution-free block-median inference for a declared target coefficient.

Each independent block supplies an exact design-dependent annihilator.
For asymmetric noise the required assumption is a common median of the
*transformed block estimates*, not a zero median of individual errors.
This is not mean inference and does not infer a causal mechanism.
"""
from fractions import Fraction
from math import comb
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .annihilator import construct
from .obstruction_synthesis import _rows


def _partition(blocks, degree, target, width=None):
    if not isinstance(blocks,(list,tuple)) or not 8<=len(blocks)<=64:
        raise ValueError("expected 8–64 independent blocks")
    seen=set()
    estimates=[]
    certificates=[]
    for block in blocks:
        if not isinstance(block,(list,tuple)) or not 4<=len(block)<=64:
            raise ValueError("expected 4–64 rows per block")
        rows,width=_rows(block,width)
        if seen.intersection(rows):
            raise ValueError("overlapping coordinates")
        seen.update(rows)
        cert=construct(list(rows),degree=degree,target=target)
        certificates.append(cert)
        if cert["status"]=="IDENTIFIED":
            estimates.append(sum(Fraction(w)*rows[p] for w,p in zip(cert["weights"],cert["points"])))
    return estimates,certificates,seen,width


def _interval(values, alpha, contamination):
    """Conservative order-statistic interval with up to c arbitrary replacements.

    For n independent clean estimates sharing median theta, the probability
    of at least n-k+1 estimates strictly above (or below) theta is bounded by
    the corresponding Binomial(n, 1/2) tail. Arbitrary replacements move
    order statistics by at most c positions. No continuity is required.
    """
    n=len(values)
    ranks=[k for k in range(1,(n+1)//2+1)
           if Fraction(2*sum(comb(n,j) for j in range(k)),2**n)<=alpha]
    if not ranks or ranks[-1]<=contamination:
        return None
    k=ranks[-1]-contamination
    ordered=sorted(values)
    return ordered[k-1],ordered[n-k]


def assess_median(training,holdout,*,degree,target,alpha_power=5,contamination=0):
    """Prespecified coefficient inference with independent replication.

    At most contamination arbitrary block replacements per partition are
    permitted. The unobserved clean block estimates must be independent
    and share a common median equal to the declared coefficient within
    each partition. Training and holdout are independent. Alpha and
    contamination must be fixed in advance. No label-driven block removal.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(alpha_power) is not int or not 2<=alpha_power<=12:
        raise ValueError("invalid confidence exponent")
    if type(contamination) is not int or not 0<=contamination<=16:
        raise ValueError("invalid contamination budget")
    a,ac,seen,width=_partition(training,degree,target)
    b,bc,other,_=_partition(holdout,degree,target,width)
    if seen&other:
        raise ValueError("overlapping coordinates")
    alpha=Fraction(1,2**alpha_power)
    result=dict(status="UNRESOLVED",reason="underidentified_block",
                training_certificates=ac,holdout_design_certificates=bc,
                holdout_evaluations=0,alpha=str(alpha),contamination=contamination,
                training_digest=sha256(json.dumps(training).encode()).hexdigest(),
                holdout_digest=sha256(json.dumps(holdout).encode()).hexdigest(),
                interpretation="Common median of transformed block estimates; not mean or causal inference.")
    def finish():
        result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
        return result
    if len(a)!=len(ac) or len(b)!=len(bc):
        return finish()
    ci=_interval(a,alpha,contamination)
    if ci is None:
        result["reason"]="insufficient_clean_evidence"
        return finish()
    result["training_interval"]=tuple(map(str,ci))
    if ci[0]<=0<=ci[1]:
        result["reason"]="training_interval_includes_zero"
        return finish()
    hi=_interval(b,alpha,contamination)
    result["holdout_evaluations"]=1
    if hi is None:
        result["reason"]="insufficient_holdout_evidence"
        return finish()
    result["holdout_interval"]=tuple(map(str,hi))
    if max(ci[0],hi[0])<=min(ci[1],hi[1]) and (ci[0]>0 and hi[0]>0 or ci[1]<0 and hi[1]<0):
        result.update(status="REPLICATED_MEDIAN_COEFFICIENT",reason="compatible_nonzero_intervals")
    else:
        result["reason"]="frozen_replication_failed"
    return finish()
