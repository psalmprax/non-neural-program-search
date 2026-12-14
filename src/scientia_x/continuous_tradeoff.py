"""Exact certificates for convex variance/L1 tradeoffs.

A numerical solver proposes an active support. Rational KKT reconstruction
and verification are mandatory; failed proposals produce no certified result.
This does not globally minimize cardinality or enumerate the entire frontier.
"""
from fractions import Fraction
from time import process_time_ns, monotonic_ns
import numpy as np
from scipy.optimize import minimize
from .annihilator import construct
from .sparse_obstruction import _features
from .covariance_annihilator import _dot, _factor
from .robust_annihilator import _rational


def _linear(matrix, rhs):
    a=[[Fraction(x) for x in row]+[Fraction(y)] for row,y in zip(matrix,rhs)]
    n=len(matrix[0])
    pivots=[]
    for j in range(n):
        k=len(pivots)
        p=next((i for i in range(k,len(a)) if a[i][j]),None)
        if p is None:
            continue
        a[k],a[p]=a[p],a[k]
        v=a[k][j]
        a[k]=[x/v for x in a[k]]
        for i in range(len(a)):
            if i!=k and a[i][j]:
                v=a[i][j]
                a[i]=[x-v*y for x,y in zip(a[i],a[k])]
        pivots.append(j)
        if len(pivots)==len(a):
            break
    if any(not any(r[:-1]) and r[-1] for r in a):
        return None
    x=[Fraction(0)]*n
    for i,j in enumerate(pivots):
        x[j]=a[i][-1]
    return x


def optimize_tradeoff(points, *, degree, target, covariance, penalty):
    """Minimize w^T V w / 2 + penalty * ||w||_1 with exact constraints."""
    wall,cpu=monotonic_ns(),process_time_ns()
    base=construct(points,degree=degree,target=target)
    n=len(points)
    p=_rational(penalty)
    if p<=0:
        raise ValueError("penalty must be positive")
    if (not isinstance(covariance,(list,tuple)) or len(covariance)!=n
            or any(not isinstance(r,(list,tuple)) or len(r)!=n for r in covariance)):
        raise ValueError("invalid covariance shape")
    order={tuple(x):i for i,x in enumerate(points)}
    idx=[order[x] for x in base["points"]]
    v=[[_rational(covariance[i][j]) for j in idx] for i in idx]
    if any(v[i][j]!=v[j][i] for i in range(n) for j in range(i)):
        raise ValueError("covariance must be symmetric")
    _factor(v)
    if base["status"]!="IDENTIFIED":
        return base
    terms=base["nuisance"]+(base["target"],)
    f=[_features(x,terms) for x in base["points"]]
    m=len(terms)
    e=[0]*(m-1)+[1]
    a=np.asarray(f,dtype=float).T
    # SLSQP requires independent equality rows. Keep independent rows
    # for the numerical proposal only; verify all constraints exactly.
    selected=[]
    for j in range(m):
        trial=selected+[j]
        if np.linalg.matrix_rank(a[trial])>len(selected):
            selected=trial
    aa=a[selected]
    scale=np.maximum(1,np.max(np.abs(aa),axis=1))
    aa=aa/scale[:,None]
    rhs=np.asarray(e,dtype=float)[selected]/scale
    vv=np.asarray(v,dtype=float)
    start=np.array([float(Fraction(x)) for x in base["weights"]])
    def obj(z):
        w=z[:n]-z[n:]
        return float(w@vv@w/2+float(p)*z.sum())
    def grad(z):
        g=vv@(z[:n]-z[n:])
        return np.concatenate((g+float(p),-g+float(p)))
    mat=np.concatenate((aa,-aa),axis=1)
    def finish(r):
        r["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall)
        return r
    def unresolved(reason):
        return finish(dict(status="UNRESOLVED",reason=reason,points=base["points"],
                           degree=degree,target=base["target"]))
    try:
        sol=minimize(obj,np.concatenate((np.maximum(start,0),np.maximum(-start,0))),
                     jac=grad,method="SLSQP",bounds=[(0,None)]*(2*n),
                     constraints=[dict(type="eq",fun=lambda z:mat@z-rhs,jac=lambda z:mat)],
                     options=dict(maxiter=200,ftol=1e-10))
    except (ValueError,RuntimeError,ArithmeticError):
        return unresolved("proposal_failed")
    if not sol.success or not np.all(np.isfinite(sol.x)):
        return unresolved("proposal_failed")
    proposal=sol.x[:n]-sol.x[n:]
    support=[i for i,x in enumerate(proposal) if abs(x)>1e-8]
    if not support:
        return unresolved("empty_proposal")
    signs=[1 if proposal[i]>0 else -1 for i in support]
    # V_S w_S - F_S lambda = -p sign(w_S), F_S^T w_S=e.
    matrix=[[v[i][j] for j in support]+[-Fraction(x) for x in f[i]] for i in support]
    matrix += [[Fraction(f[i][j]) for i in support]+[Fraction(0)]*m for j in range(m)]
    exact=_linear(matrix,[-p*s for s in signs]+e)
    if exact is None:
        return unresolved("active_system_inconsistent")
    w=[Fraction(0)]*n
    for i,x in zip(support,exact[:len(support)]):
        w[i]=x
    dual=exact[len(support):]
    vw=[_dot(row,w) for row in v]
    sub=[(_dot(row,dual)-g)/p for row,g in zip(f,vw)]
    if ([_dot(col,w) for col in zip(*f)]!=e or
            any(abs(s)>1 or (x and s!=(1 if x>0 else -1)) for x,s in zip(w,sub))):
        return unresolved("exact_kkt_failed")
    variance=_dot(w,vw)
    gain=sum(map(abs,w))
    return finish(dict(base,status="CERTIFIED_OPTIMAL",weights=tuple(map(str,w)),
                       dual=tuple(map(str,dual)),subgradient=tuple(map(str,sub)),
                       covariance=tuple(tuple(map(str,row)) for row in v),
                       penalty=str(p),variance=str(variance),l1_gain=str(gain),
                       objective=str(variance/2+p*gain),support=sum(bool(x) for x in w),
                       optimality="global_strictly_convex_scalarization"))
