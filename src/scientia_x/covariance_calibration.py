"""Conservative finite-sample covariance calibration from bounded replicates.

Replicate vectors must be iid with a common mean and component range
[-bound,bound]. Pairwise differences cancel the unknown mean. No target
response or holdout labels are used. The result is a confidence set, not
a guarantee when independence or the declared bound is false.
"""
from fractions import Fraction
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .robust_annihilator import minimize_spectral


def calibrate(replicates, *, bound, alpha_power=6):
    """Use rational arithmetic and a conservative dyadic Hoeffding radius.

    Failure probability is at most 2**(-alpha_power).
    Inputs are independent replicate vectors in observation-coordinate order.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(bound) is not int or not 1<=bound<=100:
        raise ValueError("bound must be an integer in 1–100")
    if type(alpha_power) is not int or not 1<=alpha_power<=20:
        raise ValueError("invalid confidence exponent")
    if not isinstance(replicates,(list,tuple)) or not 16<=len(replicates)<=4096 or len(replicates)%2:
        raise ValueError("expected an even number of 16–4096 replicates")
    if not isinstance(replicates[0],(list,tuple)):
        raise ValueError("invalid replicate")
    d=len(replicates[0])
    if not 4<=d<=64 or any(not isinstance(row,(list,tuple)) or len(row)!=d
                            or any(type(x) is not int or abs(x)>bound for x in row)
                            for row in replicates):
        raise ValueError("invalid bounded replicate vector")
    m=len(replicates)//2
    differences=[[a-b for a,b in zip(replicates[2*k],replicates[2*k+1])]
                 for k in range(m)]
    # E[(X-X')(X-X')^T/2] = covariance.
    empirical=[[Fraction(sum(row[i]*row[j] for row in differences),2*m)
                 for j in range(d)] for i in range(d)]
    # Hoeffding: each entry lies in [-2B^2,2B^2].
    # Union bound <= 2*d^2 exp(-m*t^2/(8B^4)).
    # Use ln(2*d^2*2^p) <= integer bit length of that quantity.
    k=(2*d*d*(1<<alpha_power)).bit_length()
    # Find smallest dyadic multiple of B^2/1024 meeting the bound exactly.
    from math import isqrt
    q=8*k*1024**2
    u=isqrt(q//m)
    if m*u*u<q:
        u+=1
    entry=Fraction(bound**2*u,1024)
    # Symmetric entrywise bound implies spectral norm <= d*entry.
    # Ridge makes the nominal PSD empirical matrix strictly positive.
    ridge=Fraction(1,1024)
    nominal=[[x+(ridge if i==j else 0) for j,x in enumerate(row)]
             for i,row in enumerate(empirical)]
    radius=d*entry+ridge
    return dict(covariance=[[str(x) for x in row] for row in nominal],
                radius=str(radius),entry_radius=str(entry),ridge=str(ridge),
                confidence_failure_bound=str(Fraction(1,1<<alpha_power)),
                pairs=m,dimension=d,bound=bound,
                digest=sha256(json.dumps(replicates,separators=(",",":")).encode()).hexdigest(),
                assumptions="Independent identically distributed bounded replicate vectors; common mean.",
                cost=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall))


def optimize_calibrated(points, replicates, *, degree, target, bound, alpha_power=6):
    """Use calibration only; no outcome labels accepted by this interface."""
    calibration=calibrate(replicates,bound=bound,alpha_power=alpha_power)
    if len(points)!=calibration["dimension"]:
        raise ValueError("replicates must align with observation points")
    # The existing exact optimizer has explicit rational size limits.
    # Do not silently round calibration output to force acceptance.
    values=[Fraction(x) for row in calibration["covariance"] for x in row]
    values.append(Fraction(calibration["radius"]))
    if any(abs(x)>10**6 or x.denominator>10**6 for x in values):
        return dict(status="UNRESOLVED",reason="optimizer_rational_bounds",calibration=calibration)
    result=minimize_spectral(points,degree=degree,target=target,
                             covariance=calibration["covariance"],radius=calibration["radius"])
    return dict(status=result["status"],calibration=calibration,operator=result)
