"""Exact combinatorial index of sparse GF(q) error patterns.

This is a classical research representation, not a reversible circuit. For
2*k syndromes at distinct nonzero evaluation points, Vandermonde uniqueness
makes every correctable error pattern correspond to a distinct syndrome.
An in-place reversible syndrome-to-index transform is still required.
"""
from math import comb

def _check(m,q,k):
    if not (1<=m<q and q>=2 and q&(q-1)==0 and 0<=k<=m):raise ValueError("parameters")
def space(m,q,k):
    _check(m,q,k)
    return sum(comb(m,w)*(q-1)**w for w in range(k+1))
def rank_pattern(m,q,k,positions,values):
    _check(m,q,k);p=tuple(positions);v=tuple(values);w=len(p)
    if w!=len(v) or w>k or any(not isinstance(x,int) or not 0<=x<m for x in p) or any(x>=y for x,y in zip(p,p[1:])) or any(not isinstance(x,int) or not 1<=x<q for x in v):raise ValueError("pattern")
    rank=sum(comb(x,i+1) for i,x in enumerate(p))
    z=0
    for x in v:z=z*(q-1)+x-1
    return sum(comb(m,j)*(q-1)**j for j in range(w))+rank*(q-1)**w+z
def unrank_pattern(m,q,k,index):
    _check(m,q,k)
    if not isinstance(index,int) or not 0<=index<space(m,q,k):raise ValueError("index")
    w=0
    while index>=comb(m,w)*(q-1)**w:
        index-=comb(m,w)*(q-1)**w;w+=1
    r,z=divmod(index,(q-1)**w)
    v=[0]*w
    for i in range(w-1,-1,-1):z,v[i]=divmod(z,q-1);v[i]+=1
    p=[0]*w;hi=m-1
    for i in range(w,0,-1):
        lo=i-1
        while lo<hi:
            mid=(lo+hi+1)//2
            if comb(mid,i)<=r:lo=mid
            else:hi=mid-1
        p[i-1]=lo;r-=comb(lo,i);hi=lo-1
    if r or z:raise ValueError("rank remainder")
    return tuple(p),tuple(v)
def information_bound(m,q,k):
    bits=(space(m,q,k)-1).bit_length()
    input_bits=2*k*(q.bit_length()-1)
    return {"m":m,"q":q,"max_weight":k,"index_bits":bits,"syndrome_bits":input_bits,
            "potential_clean_bits":input_bits-bits,"reversible_circuit_compiled":False}
