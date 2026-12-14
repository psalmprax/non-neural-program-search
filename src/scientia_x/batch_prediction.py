"""Simultaneous prediction bands using exchangeable batches, not iid points.

A frozen predictor is scored by the maximum absolute residual in each
calibration batch. Arbitrary dependence within a batch is permitted.
The clean calibration batches and future batch must be exchangeable
conditional on predictor training. Batch sizes and sampling protocol
must match. The guarantee is marginal over whole batches.
"""
from fractions import Fraction
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .predictive_calibration import _number, _points, _quantile
from .sparse_obstruction import _basis, _features


def predict_batch(calibration, queries, *, dimension, degree, coefficients,
                  alpha_power=4, contamination=0, shift_budget=0):
    """Cover every response in one future batch with one calibrated radius.

    At most contamination whole calibration batches may be replaced.
    shift_budget bounds TV of the joint clean batch-score law relative
    to an exchangeable reference. Freezing and provenance are external.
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
    future=_points(queries,dimension,False)
    if len(future)>64 or not isinstance(calibration,(list,tuple)) or not 1<=len(calibration)<=512:
        raise ValueError("expected 1–512 calibration batches of at most 64 rows")
    def pred(p):
        return sum(a*b for a,b in zip(c,_features(p,basis)))
    scores=[]
    for batch in calibration:
        rows=_points(batch,dimension,True)
        if len(rows)!=len(future):
            raise ValueError("calibration and target batch sizes must match")
        scores.append(max(abs(y-pred(p)) for p,y in rows))
    radius,rank=_quantile(scores,alpha,contamination)
    model=dict(basis=basis,coefficients=tuple(map(str,c)))
    result=dict(status="UNRESOLVED",reason="insufficient_calibration_rank",
                batch_size=len(future),calibration_batches=len(scores),rank=rank,
                failure_bound=str(alpha+shift),coverage_scope="simultaneous_one_random_batch",
                model_digest=sha256(json.dumps(model).encode()).hexdigest(),
                calibration_digest=sha256(json.dumps(calibration).encode()).hexdigest(),
                contamination=contamination,shift_budget=str(shift),intervals=[])
    if radius is not None:
        result.update(status="CALIBRATED_BATCH",reason="finite_rank",radius=str(radius),
                      intervals=[dict(point=tuple(map(str,p)),prediction=str(v),
                                      interval=(str(v-radius),str(v+radius)))
                                 for p,_ in future for v in (pred(p),)])
    result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
    return result
