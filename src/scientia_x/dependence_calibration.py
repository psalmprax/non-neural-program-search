"""Finite-sample dependence calibration for fixed ordered coefficient designs.

Replicate trajectories are iid vectors; entries within a trajectory may
have arbitrary dependence. The target trajectory must share the same
covariance and marginal means. Bounds and ordering are prespecified.
"""
from fractions import Fraction
from math import isqrt
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .dependent_obstruction import mean_interval


def calibrate_dependence(replicates, *, bound, alpha_power=6):
    """Simultaneous entrywise covariance bounds using disjoint paired vectors.

    Coordinates represent ordered transformed coefficient estimates, not
    necessarily raw sensor observations. No stationarity is assumed.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(bound) is not int or not 1<=bound<=100:
        raise ValueError("invalid bounded support")
    if type(alpha_power) is not int or not 2<=alpha_power<=12:
        raise ValueError("invalid confidence exponent")
    if not isinstance(replicates,(list,tuple)) or not 16<=len(replicates)<=4096 or len(replicates)%2:
        raise ValueError("expected an even number of 16–4096 trajectories")
    if not isinstance(replicates[0],(list,tuple)):
        raise ValueError("invalid trajectory")
    n=len(replicates[0])
    if not 8<=n<=64 or any(not isinstance(r,(list,tuple)) or len(r)!=n
                           or any(type(x) is not int or abs(x)>bound for x in r)
                           for r in replicates):
        raise ValueError("invalid bounded trajectory")
    m=len(replicates)//2
    differences=[[a-b for a,b in zip(replicates[2*i],replicates[2*i+1])]
                 for i in range(m)]
    empirical=[[Fraction(sum(r[i]*r[j] for r in differences),2*m)
                 for j in range(n)] for i in range(n)]
    # Paired products lie in [-2B^2, 2B^2]. Hoeffding + union bound.
    k=(2*n*n*(1<<alpha_power)).bit_length()
    q=8*k*1024**2
    u=isqrt(q//m)
    u+=int(m*u*u<q)
    radius=Fraction(bound**2*u,1024)
    # Round upwards to a common denominator accepted by inference.
    def upper(x):
        x=min(Fraction(bound**2),x)
        return Fraction(-((-x.numerator*1024)//x.denominator),1024)
    variance=upper(max(empirical[i][i] for i in range(n))+radius)
    lags=[min(variance,upper(max(abs(empirical[i][i+h]) for i in range(n-h))+radius))
          for h in range(1,n)]
    return dict(status="CALIBRATED",variance_bound=str(variance),
                lag_bounds=tuple(map(str,lags)),entry_radius=str(radius),
                failure_bound=str(Fraction(1,1<<alpha_power)),pairs=m,
                dimension=n,bound=bound,
                digest=sha256(json.dumps(replicates,separators=(",",":")).encode()).hexdigest(),
                assumptions="IID bounded replicate trajectories; matched target covariance; fixed ordering.",
                cost=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall))


def calibrated_mean(values, replicates, *, bound, calibration_alpha_power=6,
                    inference_alpha_power=6):
    """Combine calibration and inference error by unconditional union bound.

    The target vector must have a common coordinate mean. Its covariance
    must match the replicate population. No independence between target
    and calibration is needed for the union-bound argument, but the
    calibration trajectories themselves must be iid.
    """
    c=calibrate_dependence(replicates,bound=bound,alpha_power=calibration_alpha_power)
    if not isinstance(values,(list,tuple)) or len(values)!=c["dimension"]:
        raise ValueError("target trajectory does not match calibration dimension")
    if any(type(x) is not int or abs(x)>bound for x in values):
        raise ValueError("invalid bounded target estimate")
    interval=mean_interval(values,variance_bound=c["variance_bound"],
                           lag_bounds=c["lag_bounds"],alpha_power=inference_alpha_power)
    # On simultaneous coverage, the random radius dominates the fixed
    # radius from the true covariance. No conditional coverage is claimed.
    failure=Fraction(c["failure_bound"])+Fraction(interval["failure_bound"])
    return dict(status="CALIBRATED_INTERVAL",calibration=c,inference=interval,
                joint_failure_bound=str(failure),
                interpretation="Unconditional common-mean confidence interval under matched covariance.")
