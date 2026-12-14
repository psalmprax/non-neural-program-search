"""Exact full-covariance operator design and bounded support comparisons."""
from fractions import Fraction
from itertools import combinations
from math import comb
from .annihilator import construct, _solve_dual
from .sparse_obstruction import _features


def _dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def _factor(v):
    """Exact LDL transpose factorization, rejecting non-positive pivots."""
    n=len(v)
    l=[[Fraction(int(i==j)) for j in range(n)] for i in range(n)]
    d=[]
    for i in range(n):
        pivot=v[i][i]-sum(l[i][k]**2*d[k] for k in range(i))
        if pivot<=0:
            raise ValueError("covariance must be positive definite")
        d.append(pivot)
        for j in range(i+1,n):
            l[j][i]=(v[j][i]-sum(l[j][k]*l[i][k]*d[k] for k in range(i)))/pivot
    return l,d


def _inverse_apply(l,d,b):
    y=[]
    for i,x in enumerate(b):
        y.append(x-_dot(l[i][:i],y))
    z=[x/q for x,q in zip(y,d)]
    w=z[:]
    for i in reversed(range(len(w))):
        w[i]=z[i]-sum(l[j][i]*w[j] for j in range(i+1,len(w)))
    return w


def _optimal(f,v):
    l,d=_factor(v)
    cols=list(zip(*f))
    inv=[_inverse_apply(l,d,col) for col in cols]
    gram=[[_dot(col,u) for u in inv] for col in cols]
    dual,_=_solve_dual([r[:-1] for r in gram],[r[-1] for r in gram])
    if dual is None:
        return None
    w=[_dot(row,dual) for row in zip(*inv)]
    vw=[_dot(row,w) for row in v]
    if ([_dot(c,w) for c in cols]!=[0]*(len(cols)-1)+[1]
            or vw!=[_dot(row,dual) for row in f]
            or _dot(w,vw)!=dual[-1]):
        raise ArithmeticError("invalid optimality certificate")
    return w,dual


def optimize_covariance(points, *, degree, target, covariance, support_budget=0):
    """Full integer SPD covariance, supplied in original observation order.

    Enumerate all subsets of size 1 through support_budget only if the
    declared search fits the fixed cap. The frontier compares subset-wise
    variance optima; it is not the global continuous L1 Pareto frontier.
    """
    base=construct(points,degree=degree,target=target)
    n=len(points)
    if (not isinstance(covariance,(list,tuple)) or len(covariance)!=n
            or any(not isinstance(r,(list,tuple)) or len(r)!=n
                   or any(type(x) is not int or abs(x)>10**6 for x in r)
                   for r in covariance)):
        raise ValueError("expected bounded integer covariance matrix")
    if any(covariance[i][j]!=covariance[j][i] for i in range(n) for j in range(i)):
        raise ValueError("covariance must be symmetric")
    if type(support_budget) is not int or not 0<=support_budget<=n:
        raise ValueError("invalid support budget")
    count=sum(comb(n,k) for k in range(1,support_budget+1))
    if count>512 or (support_budget and n>12):
        raise ValueError("subset enumeration exceeds budget")
    order={tuple(p):i for i,p in enumerate(points)}
    idx=[order[p] for p in base["points"]]
    v=[[Fraction(covariance[i][j]) for j in idx] for i in idx]
    _factor(v)
    if base["status"]!="IDENTIFIED":
        return base
    terms=base["nuisance"]+(base["target"],)
    f=[_features(p,terms) for p in base["points"]]

    def record(indices):
        sol=_optimal([f[i] for i in indices],[[v[i][j] for j in indices] for i in indices])
        if sol is None:
            return None
        w,dual=sol
        full=[Fraction(0)]*n
        for i,x in zip(indices,w):
            full[i]=x
        return dict(weights=tuple(map(str,full)),dual=tuple(map(str,dual)),
                    subset=tuple(indices),support=sum(bool(x) for x in full),
                    l1_gain=str(sum(map(abs,full))),variance=str(dual[-1]))

    optimum=record(tuple(range(n)))
    candidates=[optimum]
    pivot=list(map(Fraction,base["weights"]))
    candidates.append(dict(weights=base["weights"],support=sum(bool(x) for x in pivot),
                           l1_gain=base["l1_gain"],variance=str(_dot(pivot,[_dot(r,pivot) for r in v]))))
    for k in range(1,support_budget+1):
        for subset in combinations(range(n),k):
            candidate=record(subset)
            if candidate is not None:
                candidates.append(candidate)
    def metrics(c):
        return c["support"],Fraction(c["l1_gain"]),Fraction(c["variance"])
    unique={c["weights"]:c for c in reversed(candidates)}
    frontier=[]
    for c in unique.values():
        m=metrics(c)
        if not any(all(a<=b for a,b in zip(metrics(q),m)) and metrics(q)!=m
                   for q in unique.values()):
            frontier.append(c)
    frontier.sort(key=lambda c:(metrics(c),c["weights"]))
    return dict(base,optimum=optimum,frontier=frontier,subsets_checked=count,
                covariance=tuple(tuple(map(str,r)) for r in v),
                minimum_support_within_budget=min((c["support"] for c in candidates
                    if c["support"]<=support_budget),default=None),
                scope="Exact full variance optimum; candidate-only Pareto comparison.")
