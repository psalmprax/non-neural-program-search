"""Exact reusable design factorization for the ODE-X amortization control.

The cache stores only input-dependent row transforms, never target values,
predictions or evaluation data. It is shared in design across all cached arms.
"""
from collections import OrderedDict
from fractions import Fraction
from math import lcm
from .axiom_obstruction import Work, Exhausted
from .axiom_obstruction_transfer import BASE, FEATURES, FULL, CAP, validate, feature, solve

ARMS=("direct","incremental","cached_full","cached_static",
      "cached_successful","cached_obstruction")
CACHE_LIMIT=16

def factor(xs,keys,work):
    n,w=len(xs),len(keys)
    work.charge("row_checks",n*w)
    matrix=[[Fraction(feature(x,k)) for k in keys]+
            [Fraction(int(i==j)) for j in range(n)] for i,x in enumerate(xs)]
    pivots=[]
    pos=0
    for col in range(w):
        pivot=None
        for i in range(pos,n):
            work.charge("algebra_ops")
            if matrix[i][col]:
                pivot=i
                break
        if pivot is None:
            continue
        matrix[pos],matrix[pivot]=matrix[pivot],matrix[pos]
        f=matrix[pos][col]
        work.charge("algebra_ops",w+n)
        matrix[pos]=[v/f for v in matrix[pos]]
        for i in range(n):
            if i==pos:
                continue
            work.charge("algebra_ops")
            f=matrix[i][col]
            if f:
                work.charge("algebra_ops",2*(w+n))
                matrix[i]=[a-f*b for a,b in zip(matrix[i],matrix[pos])]
        pivots.append(col)
        pos+=1
    # Compile each rational row transformation to an integer dot product
    # with a common denominator. Sparse zero weights are omitted.
    transforms=[]
    for row in matrix:
        weights=row[w:]
        work.charge("algebra_ops",2*n)
        den=lcm(*(v.denominator for v in weights))
        transforms.append((den,tuple((i,int(v*den)) for i,v in enumerate(weights) if v)))
    return tuple(pivots),tuple(transforms)

class FactorCache:
    def __init__(self,capacity=CACHE_LIMIT):
        if type(capacity) is not int or not 1<=capacity<=CACHE_LIMIT:
            raise ValueError("invalid cache capacity")
        self.capacity=capacity
        self.entries=OrderedDict()
        self.hits=self.misses=self.evictions=0

    def fit(self,rows,keys,work):
        # Canonical row order permits reuse across row permutations.
        rows=sorted(validate(rows))
        xs=tuple(x for x,_ in rows)
        ys=tuple(y for _,y in rows)
        key=(xs,tuple(keys))
        if key in self.entries:
            self.hits+=1
            self.entries.move_to_end(key)
            pivots,transforms=self.entries[key]
        else:
            self.misses+=1
            pivots,transforms=factor(xs,keys,work)
            if len(self.entries)==self.capacity:
                self.entries.popitem(last=False)
                self.evictions+=1
            self.entries[key]=(pivots,transforms)
        rhs=[]
        for den,weights in transforms:
            work.charge("algebra_ops",2*len(weights)+1)
            rhs.append((sum(ys[i]*v for i,v in weights),den))
        if any(num for num,_ in rhs[len(pivots):]):
            return "INCONSISTENT",None
        if len(pivots)!=len(keys):
            return "AMBIGUOUS",None
        return "CONSISTENT",tuple(Fraction(num,den) for num,den in rhs[:len(keys)])

def cached_solve(rows,arm,cache,selected=()):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    if arm in ("direct","incremental"):
        return solve(rows,arm)
    if any(k not in FEATURES for k in selected) or len(set(selected))!=len(selected):
        raise ValueError("invalid feature set")
    work=Work(CAP)
    keys=FULL
    c=None
    status="UNRESOLVED_BUDGET"
    fallback=False
    try:
        if arm!="cached_full":
            keys=((),)+BASE+(FEATURES[:2] if arm=="cached_static" else tuple(selected))
            status,c=cache.fit(rows,keys,work)
            if status!="CONSISTENT":
                fallback=True
                keys=FULL
                status,c=cache.fit(rows,keys,work)
        else:
            status,c=cache.fit(rows,keys,work)
    except Exhausted:
        status,c="UNRESOLVED_BUDGET",None
    return dict(status=status,keys=[list(k) for k in keys],
                coefficients=[str(v) for v in c] if c is not None else None,
                scope="declared_basis_only",fallback=fallback,work=vars(work))
