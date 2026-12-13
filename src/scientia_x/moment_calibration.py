"""Finite-sample covariance confidence sets under declared fourth-moment bounds.

Independent identically distributed clean replicate vectors may be asymmetric
and unbounded in distribution. The caller supplies an upper bound on the
fourth central moment of each coordinate. Integer input limits are engineering
limits, not a statistical bounded-support assumption.
"""
from fractions import Fraction
from hashlib import sha256
from math import comb, isqrt
from time import process_time_ns, monotonic_ns
import json
from .robust_annihilator import minimize_spectral


def _ceil_sqrt(q):
    u=isqrt(q.numerator//q.denominator)
    return u+int(u*u<q)


def calibrate_moments(replicates, *, fourth_bound, alpha_power=6, contamination=0):
    """Median of paired-product block means with exact binomial tail bound.

    At most contamination whole paired-product groups may be replaced
    arbitrarily. Clean groups are disjoint and independent. This assumes
    an underlying clean iid sample before replacements.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    if type(fourth_bound) is not int or not 1<=fourth_bound<=10**12:
        raise ValueError("invalid fourth central moment bound")
    if type(alpha_power) is not int or not 2<=alpha_power<=12:
        raise ValueError("invalid confidence exponent")
    if type(contamination) is not int or not 0<=contamination<=8:
        raise ValueError("invalid group contamination budget")
    if not isinstance(replicates,(tuple,list)) or not 16<=len(replicates)<=4096 or len(replicates)%2:
        raise ValueError("expected even number of 16–4096 replicates")
    if not isinstance(replicates[0],(tuple,list)):
        raise ValueError("invalid replicate")
    d=len(replicates[0])
    if not 4<=d<=32 or any(not isinstance(r,(tuple,list)) or len(r)!=d
                         or any(type(x) is not int or abs(x)>10**9 for x in r)
                         for r in replicates):
        raise ValueError("invalid replicate vector")
    m=len(replicates)//2
    alpha=Fraction(1,2**alpha_power)
    # A clean paired product has variance <= 4 M by Cauchy-Schwarz
    # and (a-b)^4 <= 8(a^4+b^4). Chebyshev gives group failure <= 1/8.
    # A median fails only when at least ceil(g/2)-c clean groups fail.
    chosen=None
    for g in range(3,min(m,127)+1,2):
        k=(g+1)//2-contamination
        if k<=0:
            continue
        tail=sum(Fraction(comb(g,j)*7**(g-j),8**g) for j in range(k,g+1))
        if d*d*tail<=alpha:
            chosen=(g,m//g,tail)
            break
    if chosen is None:
        return dict(status="UNRESOLVED",reason="insufficient_independent_groups")
    g,size,tail=chosen
    differences=[[a-b for a,b in zip(replicates[2*i],replicates[2*i+1])]
                 for i in range(g*size)]
    raw=[[Fraction(0) for _ in range(d)] for _ in range(d)]
    for i in range(d):
        for j in range(i,d):
            means=sorted(Fraction(sum(r[i]*r[j] for r in differences[k*size:(k+1)*size]),2*size)
                         for k in range(g))
            raw[i][j]=raw[j][i]=means[g//2]
    entry=Fraction(_ceil_sqrt(Fraction(32*fourth_bound*1024**2,size)),1024)
    # Raw entrywise median need not be PSD. A Gershgorin diagonal shift
    # guarantees SPD without numerical eigensolvers; account for full shift.
    ridge=max(Fraction(0),max(sum(abs(x) for j,x in enumerate(row) if i!=j)-row[i]
                              for i,row in enumerate(raw)))+Fraction(1,1024)
    nominal=[[x+(ridge if i==j else 0) for j,x in enumerate(row)] for i,row in enumerate(raw)]
    radius=d*entry+ridge
    return dict(status="CALIBRATED",covariance=[[str(x) for x in row] for row in nominal],
                radius=str(radius),entry_radius=str(entry),ridge=str(ridge),
                groups=g,pairs_per_group=size,unused_pairs=m-g*size,
                confidence_failure_bound=str(d*d*tail),fourth_bound=fourth_bound,
                contamination=contamination,
                digest=sha256(json.dumps(replicates,separators=(",",":")).encode()).hexdigest(),
                assumptions="Underlying iid clean vectors, common distribution, declared fourth central moment bound, bounded group replacements.",
                cost=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall))


def optimize_moments(points, replicates, *, degree, target, fourth_bound, alpha_power=6, contamination=0):
    r=calibrate_moments(replicates,fourth_bound=fourth_bound,alpha_power=alpha_power,
                        contamination=contamination)
    if r["status"]!="CALIBRATED":
        return r
    if len(points)!=len(r["covariance"]):
        raise ValueError("replicates must align with points")
    values=[Fraction(x) for row in r["covariance"] for x in row]+[Fraction(r["radius"])]
    if any(abs(x)>10**6 or x.denominator>10**6 for x in values):
        return dict(status="UNRESOLVED",reason="optimizer_rational_bounds",calibration=r)
    operator=minimize_spectral(points,degree=degree,target=target,
                               covariance=r["covariance"],radius=r["radius"])
    return dict(status=operator["status"],calibration=r,operator=operator)
