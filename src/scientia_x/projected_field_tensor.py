"""Recover projected GF(2^d) multiplication from an exact bilinear tensor.

Uses relative matrices M0^-1 Mi and a cyclic matrix pencil to recover a
field isomorphism even when fewer than d output coordinates are observed.
Every proposed factorization is checked on all original tensor basis pairs.
This is recognition, not a claim of optimal tensor rank.
"""
from __future__ import annotations

def bits(x):
    while x:
        t=x&-x;yield t.bit_length()-1;x^=t

def xor(xs):
    z=0
    for v in xs:z^=v
    return z

def dot(a,b):return (a&b).bit_count()&1

def add(b,v,tag):
    while v:
        p=v.bit_length()-1
        if p in b:
            x,t=b[p];v^=x;tag^=t
        else:b[p]=(v,tag);return True
    return False

def reduce(v,b):
    tag=0
    while v:
        p=v.bit_length()-1
        if p not in b:raise ValueError('vector outside span')
        x,t=b[p];v^=x;tag^=t
    return tag

def independent(xs):
    b={};lst=[]
    for v in xs:
        if add(b,v,1<<len(lst)):lst.append(v)
    return lst,b

def apply(cols,x):return xor(cols[i] for i in bits(x))

def transpose(rows,n):return [sum(((v>>j)&1)<<i for i,v in enumerate(rows)) for j in range(n)]

def fmul(a,b,d,mod):
    q=0
    while b:
        if b&1:q^=a
        b>>=1;a<<=1
        if a>>d:a^=mod
    return q

def recover_projected_field(matrices,na,nb,d,mod,terms,max_generator_trials=4096):
    """Return rank-one factors on original A/B/output coordinates, or None.

    matrices[o][i] is the bit mask over B of scalar output o's A-row i.
    terms is a certified rank-one multiplication over GF(2^d) modulus mod.
    Both input flattenings must have exact rank d. Output may have rank < d.
    """
    if not matrices or d<1 or any(len(m)!=na or any(x<0 or x>>nb for x in m) for m in matrices):
        raise ValueError('invalid bilinear tensor')
    if not (mod>>d==1 and mod&1):raise ValueError('invalid field modulus')
    # Validate primitive supplied by caller on all field-basis products.
    if any(xor(o for l,r,o in terms if l>>i&1 and r>>j&1)!=fmul(1<<i,1<<j,d,mod)
           for i in range(d) for j in range(d)):
        raise ValueError('base multiplier does not match the field')
    LA,ab=independent(v for m in matrices for v in transpose(m,nb))
    LB,bb=independent(v for m in matrices for v in m)
    if len(LA)!=d or len(LB)!=d:return None
    reduced=[]
    for m in matrices:
        # A-mode coordinates, then express resulting B rows in LB.
        ac=[reduce(v,ab) for v in transpose(m,nb)]
        rr=transpose(ac,d)
        reduced.append([reduce(v,bb) for v in rr])
    cols=[transpose(m,d) for m in reduced]
    # Choose any nonzero invertible scalar output. In an exact projected
    # field product every nonzero scalar output is nondegenerate.
    base=None
    for i,c in enumerate(cols):
        _,ib=independent(c)
        if len(ib)==d:base=i;break
    if base is None:return None
    ops=[[reduce(v,ib) for v in c] for c in cols]
    # Check all relative operators commute (necessary for field isotopy).
    for i,u in enumerate(ops):
        for v in ops[:i]:
            if any(apply(u,x)!=apply(v,y) for x,y in zip(v,u)):return None
    space,_=independent(sum(v<<(d*j) for j,v in enumerate(c)) for c in ops)
    # A relative operator whose orbit spans the input space generates a
    # candidate degree-d algebra; search single operators then combinations.
    seen=set();orbit=None
    for h in list(space)+[apply(space,k) for k in range(1,min(1<<len(space),max_generator_trials+1))]:
        if h in seen:continue
        seen.add(h);g=[(h>>(d*j))&((1<<d)-1) for j in range(d)]
        powers=[1]
        for j in range(d):powers.append(apply(g,powers[-1]))
        _,vb=independent(powers[:d])
        if len(vb)==d:
            orbit=powers;break
    if orbit is None:return None
    poly=(1<<d)|reduce(orbit[d],vb)
    # Recover a root in the prescribed field and require full degree.
    root=None
    for x in range(1,1<<d):
        pw=[1]
        for j in range(d):pw.append(fmul(pw[-1],x,d,mod))
        if xor(pw[j] for j in bits(poly))==0 and len(independent(pw[:d])[0])==d:
            root=x;break
    if root is None:return None
    beta=[apply(pw,reduce(1<<i,vb)) for i in range(d)]
    ratios=[apply(beta,c[0]) for c in ops]
    for c,z in zip(ops,ratios):
        if any(apply(beta,c[j])!=fmul(z,beta[j],d,mod) for j in range(d)):return None
    # Pull back a nonzero scalar functional (constant coefficient) through
    # the nondegenerate field pairing to recover the A-coordinate map.
    paired=[sum((fmul(1<<i,b,d,mod)&1)<<j for j,b in enumerate(beta)) for i in range(d)]
    _,pairbasis=independent(paired)
    if len(pairbasis)!=d:return None
    alpha=[reduce(r,pairbasis) for r in reduced[base]]
    factors=[]
    for l,r,o in terms:
        a=xor(LA[i] for i,x in enumerate(alpha) if dot(x,l))
        b=xor(LB[j] for j,x in enumerate(beta) if dot(x,r))
        out=sum((fmul(o,z,d,mod)&1)<<k for k,z in enumerate(ratios))
        if a and b and out:factors.append((a,b,out))
    # Exact check in original coordinates, including zero projections.
    for i in range(na):
        for j in range(nb):
            want=sum(((m[i]>>j)&1)<<k for k,m in enumerate(matrices))
            got=xor(o for a,b,o in factors if a>>i&1 and b>>j&1)
            if got!=want:raise AssertionError('field factorization failed exact verification')
    return {'factors':factors,'field_root':root,'recovered_polynomial':poly,
            'left_rank':d,'right_rank':d,'output_rank':len(space),
            'verified_basis_pairs':na*nb,'generator_trials':len(seen)}

def recover_mixed_field(polarizations,n,d,mod,terms,max_generator_trials=256):
    """Recognize hidden field multiplication after arbitrary input mixing.

    The scalar quadratic polarizations are alternating symmetric forms.
    Quotient their common radical. Relative operators identify a degree-d
    field algebra on a 2d-dimensional space; two cyclic isotropic field lines
    supply the hidden bipartition. Linear square corrections are returned
    separately. All original polar matrix entries are checked exactly.
    """
    if not polarizations or any(len(m)!=n or any(v<0 or v>>n for v in m) for m in polarizations):
        raise ValueError('invalid alternating tensor')
    polarizations=[list(Q) for Q in polarizations]
    for Q in polarizations:
        if any(Q[i]>>i&1 for i in range(n)) or Q!=transpose(Q,n):
            raise ValueError('polarization must be alternating symmetric')
    L,_=independent(v for Q in polarizations for v in Q)
    dim=2*d
    if len(L)!=dim:return None
    cols=transpose(L,n)
    ps=[];cb={}
    for j,c in enumerate(cols):
        if add(cb,c,1<<len(ps)):ps.append(j)
    assert len(ps)==dim
    section=[xor(1<<ps[j] for j in bits(reduce(1<<i,cb))) for i in range(dim)]
    compact=[]
    for Q in polarizations:
        compact.append([sum(dot(a,apply(Q,b))<<j for j,b in enumerate(section)) for a in section])
    # Choose invertible alternating form and relative operators.
    base=None
    for Q in compact:
        _,ib=independent(Q)
        if len(ib)==dim:base=Q;break
    if base is None:return None
    operators=[[reduce(v,ib) for v in Q] for Q in compact]
    for i,u in enumerate(operators):
        for v in operators[:i]:
            if any(apply(u,x)!=apply(v,y) for x,y in zip(v,u)):return None
    # Search a generator with two invariant cyclic degree-d field lines.
    space,_=independent(sum(v<<(dim*j) for j,v in enumerate(c)) for c in operators)
    seen=set();cycles=None
    for h in list(space)+[apply(space,k) for k in range(1,min(1<<len(space),max_generator_trials+1))]:
        if h in seen:continue
        seen.add(h)
        g=[(h>>(dim*j))&((1<<dim)-1) for j in range(dim)]
        u=[1]
        for j in range(d):u.append(apply(g,u[-1]))
        _,ub=independent(u[:d])
        if len(ub)!=d:continue
        try:poly=(1<<d)|reduce(u[d],ub)
        except ValueError:continue
        # A full-degree root in GF(2^d) certifies irreducibility.
        found=False
        for x in range(1,1<<d):
            pw=[1]
            for j in range(d):pw.append(fmul(pw[-1],x,d,mod))
            if xor(pw[j] for j in bits(poly))==0 and len(independent(pw[:d])[0])==d:
                found=True;break
        if not found:continue
        v0=None
        for i in range(dim):
            try:reduce(1<<i,ub)
            except ValueError:v0=1<<i;break
        if v0 is None:continue
        v=[v0]
        for j in range(d):v.append(apply(g,v[-1]))
        U,V=u[:d],v[:d];basis,db=independent(U+V)
        if len(basis)!=dim or v[-1]!=apply(V,poly^(1<<d)):continue
        if any(dot(a,apply(Q,b)) for Q in compact for W in (U,V) for a in W for b in W):
            continue
        cycles=(U,V,db,poly);break
    if cycles is None:return None
    U,V,db,poly=cycles
    cross=[[sum(dot(a,apply(Q,b))<<j for j,b in enumerate(V)) for a in U] for Q in compact]
    factor=recover_projected_field(cross,d,d,d,mod,terms,max_generator_trials)
    if factor is None:return None
    coords=[reduce(c,db) for c in cols];mask=(1<<d)-1
    mapped=[]
    for a,b,o in factor['factors']:
        aa=sum(dot(a,c&mask)<<j for j,c in enumerate(coords))
        bb=sum(dot(b,c>>d)<<j for j,c in enumerate(coords))
        mapped.append((aa,bb,o))
    for i in range(n):
        for j in range(i+1,n):
            want=sum(((Q[i]>>j)&1)<<k for k,Q in enumerate(polarizations))
            got=xor(o for a,b,o in mapped if (((a>>i)&(b>>j))^((a>>j)&(b>>i)))&1)
            if got!=want:raise AssertionError('mixed tensor polarization mismatch')
    corrections=[xor(a&b for a,b,o in mapped if o>>k&1) for k in range(len(polarizations))]
    return {**factor,'factors':mapped,'linear_corrections':corrections,
            'hidden_input_rank':dim,'mixed_generator_polynomial':poly,
            'mixed_generator_trials':len(seen),'verified_polar_pairs':n*(n-1)//2}
