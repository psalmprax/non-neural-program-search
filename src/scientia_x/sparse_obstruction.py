"""Bounded exact recovery from irregular samples in a declared polynomial class.

Full rank identifies coefficients only within that class. Rank deficiency
returns a nullspace witness; inconsistency never triggers holdout tuning.
"""
from fractions import Fraction
from itertools import product
from math import prod
from hashlib import sha256
import json
from time import process_time_ns, monotonic_ns
from .obstruction_synthesis import _rows


def _basis(d, degree):
    return tuple(sorted((i for i in product(range(degree+1), repeat=d)
                         if sum(i)<=degree), key=lambda i:(sum(i),i)))


def _features(point, basis):
    return [prod(x**k for x,k in zip(point,i)) for i in basis]


def _solve(rows, basis):
    a = [[Fraction(v) for v in _features(x,basis)]+[Fraction(y)]
         for x,y in sorted(rows.items())]
    n = len(basis)
    pivots = []
    work = 0
    for j in range(n):
        k = len(pivots)
        p = next((p for p in range(k,len(a)) if a[p][j]),None)
        if p is None:
            continue
        a[k],a[p] = a[p],a[k]
        v = a[k][j]
        a[k] = [x/v for x in a[k]]
        work += n+1
        for r in range(len(a)):
            if r != k and a[r][j]:
                v = a[r][j]
                a[r] = [x-v*y for x,y in zip(a[r],a[k])]
                work += 2*(n+1)
        pivots.append(j)
    rank = len(pivots)
    if any(not any(r[:-1]) and r[-1] for r in a):
        return dict(status="INCONSISTENT",rank=rank,work=work)
    if rank<n:
        free = next(j for j in range(n) if j not in pivots)
        witness = [Fraction(0)]*n
        witness[free] = Fraction(1)
        for k,j in enumerate(pivots):
            witness[j] = -a[k][free]
        return dict(status="UNDERIDENTIFIED",rank=rank,work=work,
                    nullspace=[str(v) for v in witness])
    return dict(status="IDENTIFIED",rank=rank,work=work,
                coefficients=[str(a[k][-1]) for k in range(n)])


def assess_sparse(training, holdout, *, degree):
    """Compare separately fitted additive and interaction models.

    Degree is declared before inspecting evaluation labels. A rank-deficient
    candidate is never promoted, even when some predictions are identifiable.
    Limits bound matrix dimensions, not OS runtime or integer bit complexity.
    """
    wall,cpu = monotonic_ns(),process_time_ns()
    if type(degree) is not int or not 1<=degree<=3:
        raise ValueError("degree must be 1–3")
    train,width = _rows(training)
    test,_ = _rows(holdout,width)
    if len(train)>256 or not 4<=len(test)<=256 or train.keys() & test.keys():
        raise ValueError("expected bounded disjoint evaluation")
    if any(abs(v)>128 for point in (*train,*test) for v in point):
        raise ValueError("coordinate outside bounded domain")
    basis = _basis(width-1,degree)
    additive = tuple(i for i in basis if sum(k>0 for k in i)<=1)
    fit = _solve(train,basis)
    baseline = _solve(train,additive)
    result = dict(status="UNRESOLVED",degree=degree,basis=basis,fit=fit,
                  additive_basis=additive,additive_fit=baseline,holdout_evaluations=0,
                  training_digest=sha256(json.dumps(sorted(train.items())).encode()).hexdigest(),
                  holdout_digest=sha256(json.dumps(sorted(test.items())).encode()).hexdigest(),
                  interpretation="Identification within declared polynomial class, not causal identification.")
    if fit["status"]=="IDENTIFIED" and len(train)>=len(basis)+2:
        c = list(map(Fraction,fit["coefficients"]))
        mixed = any(v and sum(k>0 for k in i)>1 for i,v in zip(basis,c))
        predictions = [sum(v*f for v,f in zip(c,_features(x,basis))) for x in sorted(test)]
        error = sum(abs(v-test[x]) for x,v in zip(sorted(test),predictions))
        result.update(holdout_evaluations=1,exact_error=str(error),predictions=list(map(str,predictions)))
        # Inconsistency of additive equations is an exact training obstruction.
        if mixed and baseline["status"]=="INCONSISTENT" and error==0:
            result["status"]="VALIDATED_INTERACTION"
    result["cost"]=dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-wall,
                        elimination_operations=fit["work"]+baseline["work"])
    return result
