"""Minimum-sum scalar-rank basis search for Boolean quadratic tensors.

For each scalar linear combination, its alternating polarization rank / 2
is an exact quadratic product count (up to affine corrections). Greedy
linear matroid selection gives an optimal sum within this scalar-basis
construction family. Shared products are then merged across output rows.
Not a proof of global vector tensor rank optimality.
"""
from __future__ import annotations
from .projected_field_tensor import bits,xor,add,reduce,independent,transpose
from functools import lru_cache

def _rank(rows):return len(independent(rows)[0])

def _factor(Q):
    Q=list(Q);out=[]
    while any(Q):
        i=next(i for i,v in enumerate(Q) if v);j=next(bits(Q[i]))
        a,b=Q[i],Q[j];out.append((a,b))
        for k in bits(a):Q[k]^=b
        for k in bits(b):Q[k]^=a
    return out

@lru_cache(maxsize=256)
def optimize_quadratic_tensor(polarizations,n):
    """Return exact projected factors and affine corrections.

    Each entry in polarizations is a tuple of n symmetric alternating row
    masks. Up to 16 independent scalar outputs; exhaustive basis scan.
    """
    if not polarizations or any(len(Q)!=n or any(v<0 or v>>n for v in Q) for Q in polarizations):
        raise ValueError('invalid quadratic tensor')
    for Q in polarizations:
        if Q!=tuple(transpose(Q,n)) or any(x>>i&1 for i,x in enumerate(Q)):
            raise ValueError('non-alternating form')
    packed=[sum(v<<(n*i) for i,v in enumerate(Q)) for Q in polarizations]
    base,bb=independent(packed);r=len(base)
    if r>16:raise ValueError('scalar rank enumeration limit')
    coords=[reduce(x,bb) for x in packed]
    if not r:return dict(factors=[],linear_corrections=[0]*len(polarizations),scalar_rank=0,basis_slices=0,scalar_product_bound=0)
    # Gray traversal evaluates each scalar combination exactly once.
    candidates=[];value=0;last=0;maskn=(1<<n)-1
    for i in range(1,1<<r):
        m=i^(i>>1);k=next(bits(m^last));value^=base[k];last=m
        rows=[(value>>(n*j))&maskn for j in range(n)]
        qrank=_rank(rows);assert qrank%2==0
        candidates.append((qrank//2,m.bit_count(),m))
    selected=[];basis={}
    for cost,_,m in sorted(candidates):
        if add(basis,m,1<<len(selected)):selected.append((cost,m))
        if len(selected)==r:break
    C=[reduce(x,basis) for x in coords]
    # Merge equivalent quadratic products (normalization may change
    # diagonal terms; recompute exact affine corrections at end).
    merged={}
    for j,(cost,m) in enumerate(selected):
        flat=xor(base[i] for i in bits(m))
        rows=[(flat>>(n*i))&maskn for i in range(n)]
        factors=_factor(rows);assert len(factors)==cost
        out=sum(((x>>j)&1)<<i for i,x in enumerate(C))
        for a,b in factors:
            a,b=sorted((a,b,a^b))[:2]
            merged[a,b]=merged.get((a,b),0)^out
    factors=[(a,b,o) for (a,b),o in merged.items() if o]
    for i in range(n):
        for j in range(i+1,n):
            want=sum(((Q[i]>>j)&1)<<k for k,Q in enumerate(polarizations))
            got=xor(o for a,b,o in factors if (((a>>i)&(b>>j))^((a>>j)&(b>>i)))&1)
            if got!=want:raise AssertionError('quadratic tensor factor mismatch')
    corrections=[xor(a&b for a,b,o in factors if o>>k&1) for k in range(len(polarizations))]
    return dict(factors=factors,linear_corrections=corrections,scalar_rank=r,
                basis_slices=len(candidates),scalar_product_bound=sum(x[0] for x in selected),
                selected_scalar_masks=[x[1] for x in selected],verified_polar_pairs=n*(n-1)//2)
