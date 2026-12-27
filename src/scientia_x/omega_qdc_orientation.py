"""Experimental local Clifford axis orientation proposer."""
import random
from itertools import permutations
AXES=tuple(permutations((1,2,3)))
def orient(n,value,axes):
    out=0
    for i in range(n):
        x=(value>>i)&1;z=(value>>(n+i))&1;a=x+2*z
        if a:
            b=AXES[axes[i]][a-1];out|=(b&1)<<i;out|=(b>>1)<<(n+i)
    return out
def orientation_candidates(n,checks,lx,lz,seed=0,budget=128):
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('orientation budget')
    rng=random.Random(seed);seen=set()
    for i in range(budget):
        a=(0,)*n if i==0 else tuple(rng.randrange(6) for _ in range(n))
        if a in seen:continue
        seen.add(a);yield {'axes':a,'checks':[orient(n,x,a) for x in checks],'lx':orient(n,lx,a),'lz':orient(n,lz,a)}
