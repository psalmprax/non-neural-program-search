"""Finite witness certificates against fixed low-degree carry invariants.

Squarefree degree-1/2/3 monomials form a GF(2) basis for Boolean polynomials.
Full affine rank of lifted carry rows excludes any nonconstant low-degree polynomial
being constant over those rows, not all nonlinear encodings.
"""
from itertools import combinations
from scientia_x.omega_ir_carry_affine import affine_basis

def monomial_masks(width,degree=2):
    if not 1<=degree<=3 or not 1<=width<=24:raise ValueError("supported degree 1/2/3, width 1..24")
    return [sum(1<<j for j in c) for d in range(1,degree+1) for c in combinations(range(width),d)]

def lifted(word,masks):
    return sum(1<<i for i,m in enumerate(masks) if word&m==m)

def annihilators(certificate):
    """Basis for linear orthogonal complement of GF2 affine differences.

    Triangular pivot rows hold a leading 1 and only lower-index bits.
    Free variables are selected one at a time; solve pivot variables in
    ascending order. Every output is checked against every row.
    """
    w=certificate['width'];rows=dict(certificate['pivot_rows'])
    if len(rows)!=certificate['rank'] or any(p != v.bit_length()-1 for p,v in rows.items()):
        raise ValueError("bad pivot rows")
    out=[]
    for f in range(w):
        if f in rows:continue
        v=1<<f
        for p,row in sorted(rows.items()):
            if (v&row).bit_count()%2:v^=1<<p
        if not v or any((v&row).bit_count()%2 for row in rows.values()):raise AssertionError("incorrect nullspace")
        out.append(v)
    if len(out)!=w-len(rows) or len(set(out))!=len(out):raise AssertionError("nullspace size")
    return out

def quadratic_certificate(indexed,width):
    masks=monomial_masks(width)
    p=[(i,lifted(v,masks)) for i,v in indexed]
    c=affine_basis(p,len(masks));N=annihilators(c)
    survivors=[]
    for v in N:
        vals={(v&word).bit_count()%2 for i,word in p}
        if len(vals)!=1:raise AssertionError("polynomial not constant")
        survivors.append({'monomial_masks':[m for j,m in enumerate(masks) if v>>j&1],'constant':vals.pop()})
    return {'original_width':width,'maximum_degree':2,'nonconstant_monomials':len(masks),
            'affine_feature_certificate':c,'surviving_quadratic_basis':survivors,
            'all_nonconstant_quadratic_invariants_rejected':not survivors}

def compact_polynomial_certificate(indexed,width,degree):
    """Exact lifted rank and compact nullspace for degree <=3.

    Monomial masks are ordered by degree, then combinations(range(width),d).
    Each hexadecimal coefficient bitmap indexes that list low bit first.
    The represented polynomial's constant value on the sample is explicit.
    No untested invariance is implied.
    """
    masks=monomial_masks(width,degree)
    indexed=tuple(indexed)
    if any(not 0<=word<(1<<width) for i,word in indexed):raise ValueError("word width")
    features=[(i,lifted(v,masks)) for i,v in indexed]
    c=affine_basis(features,len(masks));N=annihilators(c)
    basis=[]
    for v in N:
        vals={(v&word).bit_count()%2 for i,word in features}
        if len(vals)!=1:raise AssertionError("nonconstant null vector")
        basis.append({'coefficients_hex':format(v,'x'),'sample_constant':vals.pop()})
    return {'original_width':width,'maximum_degree':degree,'nonconstant_monomials':len(masks),
            'sample_size':len(features),'affine_feature_certificate':c,
            'nullspace_dimension':len(N),'nullspace_basis_hex':basis,
            'all_nonconstant_fixed_invariants_within_degree_rejected':not N,
            'note':'Nonzero nullspace means the candidate polynomial merely survives this finite sample.'}
