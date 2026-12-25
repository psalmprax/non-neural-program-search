"""Finite nonlinear conjectures, exact permutation synthesis search (<=3 wires).
No trusted verification in this search engine; certificates are checked separately.
"""
from functools import lru_cache
from heapq import heappop, heappush
from itertools import combinations, permutations

def anf(values):
    """Boolean Möbius transform. Return monomial masks."""
    a=list(values);n=(len(a)-1).bit_length()
    if not a or len(a)!=1<<n or any(v not in (0,1) for v in a):raise ValueError("Boolean truth table")
    for i in range(n):
        for x in range(len(a)):
            if x>>i&1:a[x]^=a[x^(1<<i)]
    return tuple(i for i,v in enumerate(a) if v)

def conjecture(n, observations):
    if not 1<=n<=4:raise ValueError("bounded nonlinear search")
    ys,ps=zip(*(observations(x) for x in range(1<<n)))
    if sorted(ys)!=list(range(1<<n)):raise ValueError("non-permutation")
    return dict(permutation=tuple(ys),outputs=tuple(anf(tuple(y>>i&1 for y in ys)) for i in range(n)),phase=anf(ps))

def generators(n):
    if not 1<=n<=3:raise ValueError("graph width")
    return tuple([('X',i) for i in range(n)]+[('CX',i,j) for i,j in permutations(range(n),2)]+[('CCX',i,j,k) for k in range(n) for i,j in combinations([q for q in range(n) if q!=k],2)]+[('SWAP',i,j) for i,j in combinations(range(n),2)])

def perm_gate(g,n):
    op,*q=g
    if op=='SWAP':return tuple(x^((1<<q[0])|(1<<q[1])) if (x>>q[0]^x>>q[1])&1 else x for x in range(1<<n))
    return tuple(x^(1<<q[-1]) if all(x>>i&1 for i in q[:-1]) else x for x in range(1<<n))

def advance(p,g):return tuple(g[x] for x in p)

@lru_cache(maxsize=3)
def distance_table(n):
    """Lexicographic (Toffoli, primitive gate count) graph; all edges involutions."""
    root=tuple(range(1<<n));gs=generators(n);maps=[perm_gate(g,n) for g in gs]
    d={root:(0,0)};parent={};heap=[((0,0),root)];edges=0
    while heap:
        cost,p=heappop(heap)
        if d[p]!=cost:continue
        for g,m in zip(gs,maps):
            q=advance(p,m);c=(cost[0]+int(g[0]=='CCX'),cost[1]+1);edges+=1
            if q not in d or c<d[q]:
                d[q]=c;parent[q]=(p,g);heappush(heap,(c,q))
    return d,parent,edges

def shortest_path(p):
    p=tuple(p);n=(len(p)-1).bit_length();d,parents,_=distance_table(n)
    if p not in d:raise ValueError("not a permutation")
    gs=[]
    while p in parents:p,g=parents[p];gs.append(g)
    return tuple(reversed(gs))
