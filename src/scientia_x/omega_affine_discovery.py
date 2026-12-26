"""Bounded affine conjectures and exact CNOT graph enumeration (n <= 4).

Hypotheses inferred from 0 and basis probes are not proofs. The independent
APEDP verifier checks the entire domain, including the phase and scratch.
"""
from collections import deque
from functools import lru_cache
from types import MappingProxyType

MAX_WIDTH=4

def identity(n):
    if type(n) is not int or not 1<=n<=MAX_WIDTH: raise ValueError('unsupported graph width')
    return tuple(1<<i for i in range(n))

def conjecture(n,observe):
    identity(n)
    y0,p0=observe(0)
    if type(y0) is not int or not 0<=y0<1<<n or type(p0) is not int or p0 not in (0,1):raise ValueError('invalid observation')
    rows=[0]*n;phase=0
    for j in range(n):
        y,p=observe(1<<j)
        if type(y) is not int or not 0<=y<1<<n or type(p) is not int or p not in (0,1):raise ValueError('invalid observation')
        phase|=(p^p0)<<j
        for i in range(n): rows[i]|=((y^y0)>>i&1)<<j
    return {'rows':tuple(rows),'offset':y0,'phase_mask':phase,'phase_constant':p0,'probes':n+1,'status':'CONJECTURE'}

def _next(rows,control,target):
    a=list(rows);a[target]^=a[control];return tuple(a)

@lru_cache(maxsize=4)
def distance_table(n):
    """Exhaustive Cayley graph over invertible linear maps, immutable distances."""
    root=identity(n);todo=deque([root]);dist={root:0};edges=0
    pairs=tuple((a,b) for a in range(n) for b in range(n) if a!=b)
    while todo:
        state=todo.popleft()
        for a,b in pairs:
            edges+=1;child=_next(state,a,b)
            if child not in dist:dist[child]=dist[state]+1;todo.append(child)
    return MappingProxyType(dist),edges

def shortest_path(rows):
    rows=tuple(rows);n=len(rows);root=identity(n);dist,_=distance_table(n)
    if rows not in dist:raise ValueError('noninvertible conjecture')
    state=rows;out=[]
    while state!=root:
        for a in range(n):
            for b in range(n):
                if a!=b:
                    child=_next(state,a,b)
                    if dist[child]+1==dist[state]:break
            else:continue
            break
        else:raise RuntimeError('invalid distance table')
        out.append((a,b));state=child
    return tuple(reversed(out))
