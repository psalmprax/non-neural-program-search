"""Exact polarization alternatives for paired vector-valued Boolean products."""
from __future__ import annotations

def _ids(x):
    while x:
        t=x&-x;yield t.bit_length()-1;x^=t

def _xor(xs):
    a=0
    for x in xs:a^=x
    return a

def polarized_pair(a,b,v,c,d,w,mode=0):
    """Refactor ab*v + cd*w into three products, over GF(2).

    Controls are masks of affine Boolean forms (constant is a distinct bit).
    Output masks describe XOR directions. Modes are exact identities; they
    differ in intermediate workspace and must be costed in a whole schedule.
    """
    if any(x<0 for x in (a,b,v,c,d,w)):raise ValueError('negative mask')
    if mode==1:a,b,v,c,d,w=c,d,w,a,b,v
    if mode==2:a,b,c,d=b,a,d,c
    if mode in (0,1,2):return [(a,b,v^w),(a^c,d,w),(a,b^d,w)]
    if mode==3:return [(a,d,v^w),(a,b^d,v),(a^c,d,w)]
    if mode==4:return [(c,b,v^w),(a^c,b,v),(c,b^d,w)]
    raise ValueError('unknown polarization mode')

def exact_tensor(factors,constant_index):
    """Map square-free monomials to output masks, keeping affine terms."""
    out={}
    for a,b,v in factors:
        for i in _ids(a):
            for j in _ids(b):
                key=tuple(sorted({q for q in (i,j) if q!=constant_index}))
                out[key]=out.get(key,0)^v
    return {k:v for k,v in out.items() if v}
