"""Exact complement lookup for the bounded (a+b)^2 template.

Only a proved affine square root enables the lookup. Other cases abstain;
all surviving concrete bindings still receive exact substitution and replay.
"""
from fractions import Fraction
from math import isqrt
from ._rational_kernel import _combine


def _key(p, budget):
    budget.charge(1 + len(p) * max(1, len(p).bit_length()))
    return tuple(sorted(p.items()))


def _root(target, d, budget):
    budget.charge(1 + len(target))
    if not target:
        return {}
    if any(sum(e)>2 for e in target):
        return None
    axes = [(0,)*d] + [tuple(int(i==j) for i in range(d)) for j in range(d)]
    def coefficient(a,b):
        budget.charge(1)
        return target.get(tuple(x+y for x,y in zip(a,b)),Fraction(0))
    for i,a in enumerate(axes):
        c=coefficient(a,a)
        if not c:
            continue
        if c<0:
            return None
        budget.charge(2)
        n,m=isqrt(c.numerator),isqrt(c.denominator)
        if n*n!=c.numerator or m*m!=c.denominator:
            return None
        pivot=Fraction(n,m)
        root={a:pivot}
        for j,b in enumerate(axes):
            if i!=j:
                budget.charge(2)
                v=coefficient(a,b)/(2*pivot)
                if v:
                    root[b]=v
        return root if _combine(root,root,'mul',budget)==target else None
    return None


class ComplementJoin:
    def __init__(self, root, pool, budget):
        index={_key(p,budget):i for i,p in enumerate(pool)}
        self.matches=[]
        for p in pool:
            found=set()
            for sign in (-1,1):
                budget.charge(1+len(p)+len(root))
                q={e:sign*c for e,c in root.items()}
                for e,c in p.items():
                    v=q.get(e,Fraction(0))-c
                    if v: q[e]=v
                    else: q.pop(e,None)
                j=index.get(_key(q,budget))
                if j is not None: found.add(j)
            self.matches.append(frozenset(found))

    def rejects(self, ids, budget):
        budget.charge(1)
        return ids[1] not in self.matches[ids[0]]


def square_join(source, target, pool, dimension, budget):
    """Return exact complement screen or None (unsupported, not impossible)."""
    budget.charge(1+len(source))
    if source!={(2,0):Fraction(1),(1,1):Fraction(2),(0,2):Fraction(1)}:
        return None
    root=_root(target,dimension,budget)
    if root is None:
        return None
    # Q[x] is an integral domain. (a+b)^2=root^2 iff a+b=+/-root.
    return ComplementJoin(root,pool,budget)
