"""Conservative inference under declared covariance envelopes.

No independence, Gaussianity, or symmetry is required. Each clean block
estimate must have a common mean and the declared covariance bounds must
hold for the sequence of estimates. Bounds are supplied, not inferred.
"""
from fractions import Fraction
from math import isqrt
from time import process_time_ns, monotonic_ns
from hashlib import sha256
import json
from .median_obstruction import _partition


def _bound(value):
    if type(value) is int:
        q=Fraction(value)
    elif type(value) is str and len(value)<=64:
        q=Fraction(value)
    else:
        raise ValueError("use integer or rational string bounds")
    if not 0<=q<=10**12 or q.denominator>10**6:
        raise ValueError("invalid covariance bound")
    return q


def mean_interval(values, *, variance_bound, lag_bounds, alpha_power=6):
    """Chebyshev interval for a common mean with arbitrary dependence.

    lag_bounds[h-1] bounds the absolute covariance of every pair at
    sequence lag h. Every lag must be supplied, including zero bounds.
    """
    if not isinstance(values,(list,tuple)) or not 8<=len(values)<=64:
        raise ValueError("expected 8–64 ordered estimates")
    n=len(values)
    if type(alpha_power) is not int or not 2<=alpha_power<=12:
        raise ValueError("invalid confidence exponent")
    if not isinstance(lag_bounds,(list,tuple)) or len(lag_bounds)!=n-1:
        raise ValueError("all nonzero lag bounds must be declared")
    v=_bound(variance_bound)
    # Cauchy-Schwarz supplies an additional universally valid ceiling.
    lag=[min(v,_bound(x)) for x in lag_bounds]
    var=(n*v+2*sum((n-h)*q for h,q in enumerate(lag,1)))/n**2
    q=var*(1<<alpha_power)*1024**2
    u=isqrt(q.numerator//q.denominator)
    u+=int(u*u<q)
    radius=Fraction(u,1024)
    center=sum(map(Fraction,values))/n
    return dict(mean=str(center),variance_upper=str(var),radius=str(radius),
                interval=(str(center-radius),str(center+radius)),
                failure_bound=str(Fraction(1,1<<alpha_power)))


def assess_dependent(training,holdout,*,degree,target,variance_bound,
                     training_lags,holdout_lags,alpha_power=6):
    """Compare prespecified mean coefficients on disjoint ordered blocks.

    Within- and cross-partition dependence are allowed. Joint confidence
    follows by union bound, not independence or conditional replication.
    Contamination and violations of the supplied envelopes are unsupported.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    a,ac,seen,width=_partition(training,degree,target)
    b,bc,other,_=_partition(holdout,degree,target,width)
    if seen&other:
        raise ValueError("overlapping coordinates")
    # Validate settings even for underidentified designs.
    for certs,lags in ((ac,training_lags),(bc,holdout_lags)):
        mean_interval([0]*len(certs),variance_bound=variance_bound,
                      lag_bounds=lags,alpha_power=alpha_power)
    result=dict(status="UNRESOLVED",reason="underidentified_block",
                training_certificates=ac,holdout_design_certificates=bc,
                holdout_evaluations=0,
                training_digest=sha256(json.dumps(training).encode()).hexdigest(),
                holdout_digest=sha256(json.dumps(holdout).encode()).hexdigest(),
                variance_bound=str(_bound(variance_bound)),
                training_lags=tuple(str(_bound(x)) for x in training_lags),
                holdout_lags=tuple(str(_bound(x)) for x in holdout_lags),
                alpha_power=alpha_power,
                joint_failure_bound=str(Fraction(2,1<<alpha_power)),
                assumptions="Common mean within each partition; valid absolute covariance envelopes for ordered block estimates.")
    def finish():
        result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
        return result
    if len(a)!=len(ac) or len(b)!=len(bc):
        return finish()
    ci=mean_interval(a,variance_bound=variance_bound,lag_bounds=training_lags,alpha_power=alpha_power)
    result["training"]=ci
    lo,hi=map(Fraction,ci["interval"])
    if lo<=0<=hi:
        result["reason"]="training_interval_includes_zero"
        return finish()
    audit=mean_interval(b,variance_bound=variance_bound,lag_bounds=holdout_lags,alpha_power=alpha_power)
    result.update(holdout=audit,holdout_evaluations=1)
    l,h=map(Fraction,audit["interval"])
    if max(lo,l)<=min(hi,h) and ((lo>0 and l>0) or (hi<0 and h<0)):
        result.update(status="COMPATIBLE_NONZERO_MEANS",reason="joint_marginal_intervals")
    else:
        result["reason"]="holdout_incompatible"
    return finish()
