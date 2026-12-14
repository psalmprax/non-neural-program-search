"""Exact minimum-variance design for a declared positive diagonal covariance.

The optimum is among all linear unbiased target estimators in the declared
polynomial class. No empirical covariance estimation or causal claim.
"""
from fractions import Fraction
from .annihilator import construct, _solve_dual
from .sparse_obstruction import _features


def optimize(points, *, degree, target, variances=None):
    """Return exact primal and dual certificates; weights follow sorted points.

    Variances, when supplied, follow the original point order and must be
    positive bounded integers. Unit variances are the default design metric.
    """
    base=construct(points,degree=degree,target=target)
    if variances is None:
        variances=[1]*len(points)
    if (not isinstance(variances,(list,tuple)) or len(variances)!=len(points)
            or any(type(v) is not int or not 1<=v<=10**6 for v in variances)):
        raise ValueError("expected positive bounded integer variances")
    lookup=dict(zip(map(tuple,points),variances))
    v=[Fraction(lookup[p]) for p in base["points"]]
    if base["status"]!="IDENTIFIED":
        return base
    terms=base["nuisance"]+(base["target"],)
    f=[_features(p,terms) for p in base["points"]]
    # Gram = F^T V^-1 F. Redundant nuisance constraints are allowed.
    gram=[[sum(Fraction(row[i]*row[j],q) for row,q in zip(f,v))
           for j in range(len(terms))] for i in range(len(terms))]
    # Solve Gram lambda = e_target using the existing dual constraint solver.
    dual,work=_solve_dual([row[:-1] for row in gram],[row[-1] for row in gram])
    if dual is None:
        raise ArithmeticError("feasible primal but inconsistent Gram system")
    w=[sum(Fraction(x)*a for x,a in zip(row,dual))/q for row,q in zip(f,v)]
    moments=[sum(a*x for a,x in zip(w,col)) for col in zip(*f)]
    if moments!=[0]*(len(terms)-1)+[1]:
        raise ArithmeticError("primal certificate failed")
    if any(q*a!=sum(Fraction(x)*b for x,b in zip(row,dual))
           for q,a,row in zip(v,w,f)):
        raise ArithmeticError("stationarity certificate failed")
    variance=sum(q*a*a for q,a in zip(v,w))
    old=sum(q*Fraction(a)**2 for q,a in zip(v,base["weights"]))
    if variance>old or variance!=dual[-1]:
        raise ArithmeticError("optimality certificate failed")
    return dict(base,weights=tuple(map(str,w)),dual=tuple(map(str,dual)),
                variances=tuple(map(str,v)),variance=str(variance),
                pivot_variance=str(old),l1_gain=str(sum(map(abs,w))),
                support=sum(bool(a) for a in w),
                pivot_support=sum(Fraction(a)!=0 for a in base["weights"]),
                work=base["work"]+work,optimality="exact_minimum_declared_diagonal_variance")
