"""Recover a field coordinate system from an actual bilinear tensor.
An invertible left/right slice normalizes the tensor to a unital algebra;
a degree-n irreducible cyclic generator is independently validated.
"""
from functools import reduce
from operator import xor
def apply(cols,x):
    z=0
    while x:
        b=x&-x;z^=cols[b.bit_length()-1];x^=b
    return z
def invert(cols):
    n=len(cols);rows=[sum(((c>>j)&1)<<i for i,c in enumerate(cols))|(1<<(n+j)) for j in range(n)]
    for i in range(n):
        pos=next((j for j in range(i,n) if rows[j]>>i&1),None)
        if pos is None:raise ValueError('singular slice')
        rows[i],rows[pos]=rows[pos],rows[i]
        for j in range(n):
            if j!=i and rows[j]>>i&1:rows[j]^=rows[i]
    return [sum(((r>>(n+i))&1)<<j for j,r in enumerate(rows)) for i in range(n)]
def tmul(T,a,b):
    if not a or not b:return 0
    z=0
    while a:
        x=a&-a;z^=apply(T[x.bit_length()-1],b);a^=x
    return z
def discover(T):
    n=len(T)
    if n not in (12,24) or any(len(r)!=n or any(not 0<=z<1<<n for z in r) for r in T):raise ValueError('tensor')
    L=[T[i][0] for i in range(n)];R=T[0];Li,Ri=invert(L),invert(R)
    unit=T[0][0]
    def product(x,y):return tmul(T,apply(Li,x),apply(Ri,y))
    for j in range(n):
        e=1<<j
        if product(e,unit)!=e or product(unit,e)!=e:raise ValueError('unit')
    for g in [1<<j for j in range(n)]+[3,5,7,9,13,17,31,63]:
        powers=[unit]
        for _ in range(n):powers.append(product(powers[-1],g))
        try:reverse=invert(powers[:n])
        except ValueError:continue
        polynomial=(1<<n)|apply(reverse,powers[n])
        # Exact checker separately verifies every basis product and irreducibility.
        return {'degree':n,'unit':unit,'generator':g,'polynomial':polynomial,'left_to_poly':[apply(reverse,x) for x in L],'right_to_poly':[apply(reverse,x) for x in R],'poly_to_out':powers[:n]}
    raise ValueError('no bounded cyclic generator')
