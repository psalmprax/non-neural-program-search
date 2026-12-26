"""Recognize whether an observed output-row space is a weighted subfield trace.

Uses the nondegenerate absolute-trace pairing to recover dual field elements;
does not depend on the GTC synthesis implementation.
"""
from scientia_x.omega_field_isotopy import invert, apply

def mul(a,b,p):
    z=0
    for i in range(b.bit_length()):
        if b>>i&1:z^=a<<i
    while z.bit_length()>=p.bit_length():z^=p<<(z.bit_length()-p.bit_length())
    return z

def power(a,b,p):
    v=1
    while b:
        if b&1:v=mul(v,a,p)
        a=mul(a,a,p);b>>=1
    return v

def absolute_trace(a,p):
    v=0
    for _ in range(p.bit_length()-1):
        v^=a;a=mul(a,a,p)
    if v not in (0,1):raise ValueError("not a field")
    return v

def independent(rows):
    basis={}
    for x in rows:
        while x:
            k=x.bit_length()-1
            if k in basis:x^=basis[k]
            else:basis[k]=x;break
    return tuple(basis.values())

def discover_projection(c,rows):
    n=c["degree"];p=c["polynomial"];o=c["poly_to_out"]
    rows=tuple(rows)
    if any(not isinstance(x,int) or not 0<x<1<<n for x in rows):raise ValueError("row")
    basis=independent(rows);k=len(basis)
    if k==0 or n%k or k not in (1,2,3,4,6,8,12):return None
    pairing=[sum(absolute_trace(mul(1<<i,1<<j,p),p)<<j for j in range(n)) for i in range(n)]
    inverse=invert(pairing)
    dual=[apply(inverse,sum(((r&z).bit_count()&1)<<i for i,z in enumerate(o))) for r in basis]
    beta=dual[0];inv=power(beta,(1<<n)-2,p)
    if any(power(mul(z,inv,p),1<<k,p)!=mul(z,inv,p) for z in dual):return None
    return {"degree":n,"subfield_degree":k,"beta":beta,"dual_basis":dual,"row_basis":list(basis)}
