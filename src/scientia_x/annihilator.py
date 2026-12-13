"""Exact design-dependent nuisance annihilation, without fitting responses.

For a declared finite-dimensional nuisance space A and target b, construct
a rational vector w with w^T A=0 and w^T b=1 if one exists.
This identifies a linear coefficient only under the declared model.
"""
from fractions import Fraction
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .sparse_obstruction import _basis, _features
from .obstruction_synthesis import _rows


def _solve_dual(a, b):
    # Rows are constraints, columns are observation weights.
    n=len(b)
    m=[[Fraction(v) for v in col]+[Fraction(0)] for col in zip(*a)]
    m.append([Fraction(v) for v in b]+[Fraction(1)])
    pivots=[]
    work=0
    for j in range(n):
        k=len(pivots)
        p=next((i for i in range(k,len(m)) if m[i][j]),None)
        if p is None:
            continue
        m[k],m[p]=m[p],m[k]
        v=m[k][j]
        m[k]=[x/v for x in m[k]]
        work+=n+1
        for i in range(len(m)):
            if i!=k and m[i][j]:
                v=m[i][j]
                m[i]=[x-v*y for x,y in zip(m[i],m[k])]
                work+=2*(n+1)
        pivots.append(j)
        if len(pivots)==len(m):
            break
    if any(not any(r[:-1]) and r[-1] for r in m):
        return None,work
    w=[Fraction(0)]*n
    for k,j in enumerate(pivots):
        w[j]=m[k][-1]
    return w,work


def construct(points, *, degree, target):
    """Build a response-blind certificate on 4–64 distinct integer points."""
    if type(degree) is not int or not 2<=degree<=3:
        raise ValueError("degree must be 2–3")
    if not isinstance(points,(tuple,list)) or not 4<=len(points)<=64:
        raise ValueError("expected 4–64 points")
    if any(not isinstance(p,(tuple,list)) or not 2<=len(p)<=4 for p in points):
        raise ValueError("invalid point")
    d=len(points[0])
    if any(len(p)!=d or any(type(v) is not int or abs(v)>128 for v in p) for p in points):
        raise ValueError("invalid coordinates")
    points=tuple(sorted(map(tuple,points)))
    if len(set(points))!=len(points):
        raise ValueError("duplicate coordinate")
    basis=_basis(d,degree)
    if not isinstance(target,(tuple,list)) or any(type(k) is not int for k in target):
        raise ValueError("invalid target")
    target=tuple(target)
    if target not in basis or sum(k>0 for k in target)<2:
        raise ValueError("target must be a mixed monomial")
    # Eliminate every other declared monomial, not merely additive terms.
    nuisance=tuple(i for i in basis if i!=target)
    a=[_features(p,nuisance) for p in points]
    b=[_features(p,(target,))[0] for p in points]
    w,work=_solve_dual(a,b)
    result=dict(points=points,degree=degree,target=target,nuisance=nuisance,
                status="UNDERIDENTIFIED",work=work)
    if w is not None:
        if any(sum(v*x for v,x in zip(w,col)) for col in zip(*a)) or sum(v*x for v,x in zip(w,b))!=1:
            raise ArithmeticError("invalid annihilation certificate")
        result.update(status="IDENTIFIED",weights=tuple(map(str,w)),
                      l1_gain=str(sum(map(abs,w))))
    return result


def assess_annihilator(training,holdout,*,degree,target):
    """Independent coefficient replication on exact integer observations.

    Agreement of a coefficient is not validation of the whole model.
    No alternative target is selected using holdout labels.
    """
    wall,cpu=monotonic_ns(),process_time_ns()
    train,width=_rows(training)
    held,_=_rows(holdout,width)
    if train.keys()&held.keys():
        raise ValueError("overlapping coordinates")
    a=construct(list(train),degree=degree,target=target)
    b=construct(list(held),degree=degree,target=target)
    result=dict(status="UNRESOLVED",training=a,holdout_design=b,holdout_evaluations=0,
                training_digest=sha256(json.dumps(sorted(train.items())).encode()).hexdigest(),
                holdout_digest=sha256(json.dumps(sorted(held.items())).encode()).hexdigest(),
                interpretation="Coefficient replication within a declared polynomial class.")
    if a["status"]==b["status"]=="IDENTIFIED":
        def apply(c,rows):
            return sum(Fraction(w)*rows[p] for w,p in zip(c["weights"],c["points"]))
        x=apply(a,train)
        result["training_coefficient"]=str(x)
        if x:
            y=apply(b,held)
            result.update(holdout_evaluations=1,holdout_coefficient=str(y))
            if x==y:
                result["status"]="REPLICATED_COEFFICIENT"
    result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall,
                        elimination_operations=a["work"]+b["work"])
    return result
