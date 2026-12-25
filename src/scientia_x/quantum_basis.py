"""Bounded deterministic target-basis program search for reversible synthesis."""
from itertools import permutations
import random

def neighbours(path, width):
    """Elementary fully reversible row additions on the output coordinates."""
    return tuple(path+((i,j),) for i in range(width) for j in range(width) if i!=j
                 and (not path or path[-1]!=(i,j)))

def basis_signature(path,width):
    rows=[1<<i for i in range(width)]
    for i,j in path:
        if i==j or not(0<=i<width and 0<=j<width):raise ValueError("invalid row operation")
        rows[j]^=rows[i]
    return tuple(rows)

def frontier(width,limit,seed=0,*,transfer=()):
    """Identity, transferred prefixes, exhaustive breadth layers, seeded tail.

    Results are distinct invertible output transformations, with provenance.
    Enumeration is bounded by candidate count; no claimed global optimum.
    """
    if not 1<=width<=14 or not 1<=limit<=2048:raise ValueError("bounded search")
    seen=set();out=[]
    def add(p,origin):
        sig=basis_signature(p,width)
        if sig not in seen and len(out)<limit:
            seen.add(sig);out.append((p,origin))
    add((),'identity')
    for p in transfer:
        if all(i!=j and 0<=i<width and 0<=j<width for i,j in p):
            add(tuple(tuple(x) for x in p),'transfer')
    # Enumerate a prefix without materializing an exponential tree.
    k=0
    while k<len(out) and len(out)<min(limit,1+width*(width-1)*2):
        for p in neighbours(out[k][0],width):
            add(p,'breadth')
            if len(out)>=min(limit,1+width*(width-1)*2):break
        k+=1
    rng=random.Random(seed)
    if width>1:
        for _ in range(40*limit):
            if len(out)>=limit:break
            p=[]
            for _ in range(rng.randrange(2,1+min(9,width*3))):
                i,j=rng.sample(range(width),2);p.append((i,j))
            add(tuple(p),'seeded')
    return tuple(out)

def order_neighbours(order,seed,count):
    """Finite deterministic permutation mutations for parity-frame scheduling."""
    if sorted(order)!=list(range(len(order))) or not 0<=count<=2048:raise ValueError("invalid order search")
    rng=random.Random(seed);seen={tuple(order)}
    for _ in range(count):
        a,b=rng.sample(range(len(order)),2) if len(order)>1 else (0,0)
        q=list(order)
        if rng.randrange(2):q[a],q[b]=q[b],q[a]
        else:
            lo,hi=sorted((a,b));q[lo:hi+1]=reversed(q[lo:hi+1])
        q=tuple(q)
        if q not in seen:seen.add(q);yield q
