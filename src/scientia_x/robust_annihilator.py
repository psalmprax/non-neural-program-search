"""Robust annihilator design with exact certificates.

A floating-point LP proposes primal and dual solutions; rational verification
is mandatory. Failure to reconstruct a certificate causes abstention.
"""
from fractions import Fraction
from time import process_time_ns, monotonic_ns
import numpy as np
from scipy.optimize import linprog
from .annihilator import construct
from .sparse_obstruction import _features
from .covariance_annihilator import _factor, _optimal, _dot


def minimize_l1(points, *, degree, target):
    """Minimize worst-case amplification for uniform bounded response error."""
    wall,cpu=monotonic_ns(),process_time_ns()
    base=construct(points,degree=degree,target=target)
    if base["status"]!="IDENTIFIED":
        return base
    terms=base["nuisance"]+(base["target"],)
    f=[_features(p,terms) for p in base["points"]]
    n=len(f)
    a=np.asarray(f,dtype=float).T
    e=np.zeros(len(terms))
    e[-1]=1
    # Positive column scaling improves the dual reconstruction problem.
    scale=np.maximum(1,np.max(np.abs(a),axis=1))
    a=a/scale[:,None]
    try:
        sol=linprog(np.ones(2*n),A_eq=np.concatenate((a,-a),axis=1),
                    b_eq=e/scale,bounds=(0,None),method="highs",
                    options={"time_limit":5.0})
    except (ValueError,RuntimeError) as exc:
        return dict(base,status="UNRESOLVED",reason=type(exc).__name__)
    def finish(result):
        result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
        return result
    if not sol.success:
        return finish(dict(base,status="UNRESOLVED",reason="lp_failed"))
    w=[Fraction(float(x)).limit_denominator(10**9) for x in sol.x[:n]-sol.x[n:]]
    dual=[Fraction(float(x/s)).limit_denominator(10**9)
          for x,s in zip(sol.eqlin.marginals,scale)]
    gain=sum(map(abs,w))
    if ([_dot(col,w) for col in zip(*f)]!=[0]*(len(terms)-1)+[1]
            or any(abs(_dot(row,dual))>1 for row in f)
            or gain!=dual[-1]):
        return finish(dict(base,status="UNRESOLVED",reason="rational_certificate_failed"))
    return finish(dict(base,status="CERTIFIED_OPTIMAL",weights=tuple(map(str,w)),
                       dual=tuple(map(str,dual)),l1_gain=str(gain),
                       support=sum(bool(x) for x in w),
                       optimality="global_L1_primal_dual_equality"))


def _rational(value):
    # Explicit bounded rational representation; do not silently round floats.
    if type(value) is int:
        q=Fraction(value)
    elif type(value) is str and len(value)<=64:
        q=Fraction(value)
    else:
        raise ValueError("use integers or rational strings")
    if abs(q)>10**6 or q.denominator>10**6:
        raise ValueError("rational outside bounds")
    return q


def minimize_spectral(points, *, degree, target, covariance, radius):
    """Minimax variance over symmetric spectral-norm perturbations <= radius.

    The nominal covariance is SPD. The worst-case member V+radius*I is
    feasible even if the uncertainty set is restricted to PSD matrices.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    base=construct(points,degree=degree,target=target)
    n=len(points)
    rho=_rational(radius)
    if rho<0:
        raise ValueError("negative uncertainty radius")
    if (not isinstance(covariance,(list,tuple)) or len(covariance)!=n
            or any(not isinstance(r,(list,tuple)) or len(r)!=n for r in covariance)):
        raise ValueError("invalid covariance shape")
    order={tuple(p):i for i,p in enumerate(points)}
    idx=[order[p] for p in base["points"]]
    v=[[_rational(covariance[i][j]) for j in idx] for i in idx]
    if any(v[i][j]!=v[j][i] for i in range(n) for j in range(i)):
        raise ValueError("covariance must be symmetric")
    _factor(v)
    if base["status"]!="IDENTIFIED":
        return base
    terms=base["nuisance"]+(base["target"],)
    f=[_features(p,terms) for p in base["points"]]
    upper=[[x+(rho if i==j else 0) for j,x in enumerate(row)]
           for i,row in enumerate(v)]
    w,dual=_optimal(f,upper)
    nominal,_=_optimal(f,v)
    def worst(a):
        return _dot(a,[_dot(row,a) for row in upper])
    if worst(w)>worst(nominal):
        raise ArithmeticError("minimax comparison failed")
    return dict(base,status="CERTIFIED_OPTIMAL",weights=tuple(map(str,w)),
                dual=tuple(map(str,dual)),radius=str(rho),
                covariance=tuple(tuple(map(str,row)) for row in v),
                worst_variance=str(worst(w)),nominal_operator_worst_variance=str(worst(nominal)),
                nominal_variance=str(_dot(w,[_dot(row,w) for row in v])),
                l1_gain=str(sum(map(abs,w))),support=sum(bool(x) for x in w),
                optimality="global_spectral_ball_minimax",
                cost=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall))
