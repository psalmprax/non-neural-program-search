"""Fraction-free homogeneous Berlekamp–Massey recurrence.
Only a general legal-domain decoder; no input-specific exceptions or claim
that this classical algorithm has a competitive reversible realization.
"""
def locator(field,syndrome):
    s=list(map(int,syndrome));n=len(s)
    if not n or n%2:raise ValueError('even syndrome count')
    C=[1]+[0]*n;B=C.copy();L=0;m=1;b=1;products=0;updates=0
    def mul(a,z):
        nonlocal products
        if not a or not z:return 0
        if a==1:return z
        if z==1:return a
        products+=1;return field.scalar(a,z)
    for k in range(n):
        d=0
        for i in range(L+1):d^=mul(C[i],s[k-i])
        if not d:m+=1;continue
        if not b:raise ValueError('projective discrepancy invariant violated')
        T=C.copy()
        C=[mul(b,v) for v in C]
        for j in range(n+1-m):C[j+m]^=mul(d,B[j])
        updates+=1
        if 2*L<=k:L=k+1-L;B=T;b=d;m=1
        else:m+=1
    if 2*L>n or not C[0] or not C[L] or any(C[L+1:]):raise ValueError('locator degree/domain')
    return C[:L+1],{'degree':L,'field_products_nontrivial':products,'field_inversions':0,'updates':updates}

def decode(field,syndrome,m=None):
    s=list(map(int,syndrome));L,rec=locator(field,s);m=field.order if m is None else m
    if not 0<m<=field.order:raise ValueError('length')
    n=len(s);degree=len(L)-1
    # S(z) Lambda(z) mod z^n: only the evaluator prefix of length degree
    # is needed, and the unused high coefficients must vanish for legal input.
    omega=[0]*n
    for i,a in enumerate(L):
        for j,b in enumerate(s[:n-i]):omega[i+j]^=field.scalar(a,b)
    if any(omega[degree:]):raise ValueError('nonzero evaluator tail')
    def ev(p,x):
        z=0
        for v in reversed(p):z=field.scalar(z,x)^v
        return z
    derivative=[L[i] if i&1 else 0 for i in range(1,len(L))]
    # Vectorized scan separately from the locator; the reversible cost is not
    # estimated from the classical NumPy speed.
    import numpy as np
    roots=field.anti[(-np.arange(m))%field.order];v=np.zeros(m,dtype=np.int64)
    for c in reversed(L):v=field.mul(v,roots)^c
    ids=np.flatnonzero(v==0);errors={}
    if len(ids)!=degree:raise ValueError('locator does not split into legal nonzero distinct roots')
    for j in ids:
        r=int(roots[j]);den=ev(derivative,r)
        if not den:raise ValueError('singular root')
        e=field.div(ev(omega[:degree],r),den)
        if not e:raise ValueError('zero located error')
        errors[int(j)]=int(e)
    # Independent semantic contract at the boundary, not just a locator test.
    want=np.zeros(n,dtype=np.int64)
    for j,e in errors.items():want^=field.mul(e,field.anti[(np.arange(1,n+1)*j)%field.order])
    if list(map(int,want))!=s:raise ValueError('syndrome reconstruction')
    return errors,rec
