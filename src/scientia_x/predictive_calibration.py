"""Marginal split-conformal prediction for frozen polynomial models.

Exchangeability of clean calibration and future scores, conditional on
training, is required. No Gaussianity or finite moments are required.
Arbitrary replacement of at most c calibration scores is allowed.
No claim of conditional-on-features coverage or arbitrary shift robustness.
"""
from fractions import Fraction
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .sparse_obstruction import _basis, _features


def _number(x):
    if type(x) is int:
        q=Fraction(x)
    elif type(x) is str and len(x)<=64:
        q=Fraction(x)
    else:
        raise ValueError("use bounded integers or rational strings")
    if abs(q)>10**8 or q.denominator>10**6:
        raise ValueError("number outside bounds")
    return q


def _points(rows, d, labels):
    if not isinstance(rows,(list,tuple)) or not 1<=len(rows)<=512:
        raise ValueError("expected 1–512 rows")
    out=[]
    for row in rows:
        if not isinstance(row,(list,tuple)) or len(row)!=d+int(labels):
            raise ValueError("invalid row width")
        p=tuple(_number(x) for x in row[:d])
        if any(abs(x)>128 for x in p):
            raise ValueError("coordinate outside bounds")
        out.append((p,_number(row[-1]) if labels else None))
    # Repeated coordinates are allowed: exchangeability concerns sampling
    # units, not whether feature values happen to be equal.
    return out


def _quantile(scores, alpha, contamination):
    n=len(scores)
    # Clean conformal rank ceil((n+1)*(1-alpha)), plus worst-case
    # downward displacement of the ordered scores under replacements.
    rank=(n+1)*(1-alpha)
    k=-(-rank.numerator//rank.denominator)+contamination
    if k>n:
        return None,k
    return sorted(scores)[k-1],k


def predict_intervals(calibration, queries, *, dimension, degree, coefficients,
                      alpha_power=4, contamination=0, shift_budget=0):
    """Calibrate a prespecified frozen predictor on separate labeled samples.

    Coefficients use the existing total-degree basis order. The caller
    guarantees the predictor was fixed without calibration/query outcomes.
    A known total variation budget between the joint clean calibration-and-target
    score law and an exchangeable reference joint law may be supplied. The coverage failure
    bound then increases by that budget; it is not estimated here.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(dimension) is not int or not 2<=dimension<=4 or type(degree) is not int or not 1<=degree<=3:
        raise ValueError("invalid model class")
    if type(alpha_power) is not int or not 2<=alpha_power<=12:
        raise ValueError("invalid confidence exponent")
    if type(contamination) is not int or not 0<=contamination<=32:
        raise ValueError("invalid contamination budget")
    alpha=Fraction(1,2**alpha_power)
    shift=_number(shift_budget)
    if not 0<=shift<1 or alpha+shift>=1:
        raise ValueError("invalid shift budget")
    basis=_basis(dimension,degree)
    if not isinstance(coefficients,(list,tuple)) or len(coefficients)!=len(basis):
        raise ValueError("invalid coefficient vector")
    c=tuple(_number(x) for x in coefficients)
    cal=_points(calibration,dimension,True)
    future=_points(queries,dimension,False)
    def pred(p):
        return sum(a*b for a,b in zip(c,_features(p,basis)))
    scores=[abs(y-pred(p)) for p,y in cal]
    radius,rank=_quantile(scores,alpha,contamination)
    model=dict(basis=basis,coefficients=tuple(map(str,c)))
    result=dict(status="UNRESOLVED",reason="insufficient_calibration_rank",
                model=model,rank=rank,calibration_size=len(cal),contamination=contamination,
                failure_bound=str(alpha+shift),reference_failure_bound=str(alpha),
                shift_budget=str(shift),
                model_digest=sha256(json.dumps(model).encode()).hexdigest(),
                calibration_digest=sha256(json.dumps(calibration).encode()).hexdigest(),
                assumptions="Frozen predictor; exchangeable clean calibration and reference target scores; declared replacement budget and joint-law TV budget.",
                intervals=[])
    if radius is not None:
        result.update(status="CALIBRATED_PREDICTIONS",reason="finite_rank",
                      radius=str(radius),intervals=[
                          dict(point=tuple(map(str,p)),prediction=str(v),
                               interval=(str(v-radius),str(v+radius)))
                          for p,_ in future for v in (pred(p),)])
    result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
    return result
