"""Bounded equality saturation over sums of binary rank-one terms.

A term encodes three linear masks (left, right, destination). For two terms
sharing one factor, bilinearity admits a two-term shear. Sharing two factors
also permits a merge. Every edge records the two replaced terms. No candidate
is accepted here. An independent checker must compare the original tensor.
"""
from itertools import combinations
from heapq import heappush, heappop


def neighbors(state):
    for x,y in combinations(state,2):
        for axis in range(3):
            if x[axis] != y[axis]:
                continue
            a,b = (k for k in range(3) if k!=axis)
            for i,j in ((a,b),(b,a)):
                if x[i] == y[i]:
                    z = list(x)
                    z[j] ^= y[j]
                    yield (x,y), (tuple(z),) if z[j] else ()
                elif x[j]!=y[j]:
                    u,v = list(x),list(y)
                    u[i] ^= y[i]
                    v[j] ^= x[j]
                    yield (x,y), (tuple(u),tuple(v))


def weight(state):
    return len(state), sum(q.bit_count()-1 for term in state for q in term)


def saturate(terms, limit=256):
    if type(limit) is not int or not 1<=limit<=10000:
        raise ValueError("state limit")
    root = tuple(sorted(tuple(t) for t in terms))
    if not 1<=len(root)<=128 or any(len(t)!=3 or any(type(q) is not int or
            not 1<=q<1<<32 for q in t) for t in root):
        raise ValueError("term bounds")
    parents = {root:None}
    queue = [(weight(root),root)]
    stopped = False
    while queue and not stopped:
        _,state = heappop(queue)
        for old,new in neighbors(state):
            rest = list(state)
            for t in old:
                rest.remove(t)
            nxt = tuple(sorted(rest+list(new)))
            if nxt in parents:
                continue
            if len(parents)>=limit:
                stopped = True
                break
            parents[nxt] = (state,old,new)
            heappush(queue,(weight(nxt),nxt))
    best = min(parents,key=lambda s:(weight(s),s))
    path = []
    node = best
    while parents[node] is not None:
        node,old,new = parents[node]
        path.append(dict(remove=old,insert=new))
    return dict(status="LIMIT" if stopped else "SATURATED_IN_GRAMMAR",
                states=len(parents),terms=best,proof=path[::-1],cost=weight(best))
