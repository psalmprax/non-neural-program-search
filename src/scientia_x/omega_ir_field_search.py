"""Bounded projective interpolation search for the pinned DQI GF(4096) field.

Candidate generation only. Every returned tensor must be independently checked
in original polynomial coordinates before reversible lowering or promotion.
"""
from itertools import combinations
from functools import lru_cache

MOD = 4179
SUB = 11


def mul(a, b, p):
    z = 0
    while b:
        if b & 1:
            z ^= a
        b >>= 1
        a <<= 1
        if a >= 1 << (p.bit_length()-1):
            a ^= p
    return z


def power(a, n, p):
    z = 1
    while n:
        if n & 1:
            z = mul(z, a, p)
        n >>= 1
        a = mul(a, a, p)
    return z


def xor(xs):
    z = 0
    for x in xs:
        z ^= x
    return z


def horner(coeffs, a, p):
    z = 0
    for c in reversed(coeffs):
        z = mul(z, a, p) ^ c
    return z


def invert_matrix(rows):
    n = len(rows)
    a = [list(r) + [int(i == j) for j in range(n)] for i,r in enumerate(rows)]
    for i in range(n):
        j = next((j for j in range(i,n) if a[j][i]), None)
        if j is None:
            raise ValueError('singular interpolation')
        a[j],a[i] = a[i],a[j]
        k = power(a[i][i], 6, SUB)
        a[i] = [mul(k,v,SUB) for v in a[i]]
        for j in range(n):
            if i != j and a[j][i]:
                k = a[j][i]
                a[j] = [u ^ mul(k,v,SUB) for u,v in zip(a[j],a[i])]
    return [r[n:] for r in a]


def apply(cols, x):
    return xor(c for i,c in enumerate(cols) if x >> i & 1)


def invert_binary(cols):
    n = len(cols)
    rows = [sum((c >> j & 1) << i for i,c in enumerate(cols)) | (1 << (n+j)) for j in range(n)]
    for i in range(n):
        j = next((j for j in range(i,n) if rows[j] >> i & 1),None)
        if j is None:
            return None
        rows[i],rows[j] = rows[j],rows[i]
        for j in range(n):
            if i != j and rows[j] >> i & 1:
                rows[j] ^= rows[i]
    return tuple(sum((r >> (n+i) & 1) << j for j,r in enumerate(rows)) for i in range(n))


@lru_cache(maxsize=36)
def interpolation(points):
    rows = [tuple(int(i == 6) if a==8 else power(a,i,SUB) for i in range(7)) for a in points]
    return invert_matrix(rows)


def gf8_terms():
    """Fixed six-product binary CRT multiplier (independent of tower choice)."""
    def residues(c):
        x = tuple(c >> i & 1 for i in range(5))
        return x[0] | x[4]<<1 | ((sum(x)&1)<<2) | ((x[0]^x[2]^x[3])<<3) | ((x[1]^x[2]^x[4])<<4)
    rev = {residues(c):c for c in range(32)}
    out=[]
    for r,s in zip((1,4,7,5,6,3),(1,2,4,24,8,16)):
        x=rev[s]
        while x.bit_length()>3:
            x ^= SUB<<(x.bit_length()-4)
        out.append((r,r,x))
    return out


def candidates(generators=8):
    """Deterministic bounded search: roots × first full-degree generators × 36 projective subsets.

    Infinity is represented by 8. This does not search arbitrary rank decompositions.
    """
    if not 1 <= generators <= 64:
        raise ValueError('generator budget')
    points = tuple(combinations(range(9),7))
    for root in range(2,4096):
        if horner([1,1,0,1],root,MOD):
            continue
        emb = [1,root,mul(root,root,MOD)]
        seen = 0
        for w in range(2,4096):
            cols = tuple(mul(c,power(w,i,MOD),MOD) for i in range(4) for c in emb)
            inv = invert_binary(cols)
            if inv is None:
                continue
            seen += 1
            for pts in points:
                inv_interp = interpolation(pts)
                terms=[]
                for j,a in enumerate(pts):
                    L = horner([apply(emb,inv_interp[i][j]) for i in range(7)],w,MOD)
                    ev = [c>>9 if a==8 else horner([(c>>(3*i))&7 for i in range(4)],a,SUB) for c in inv]
                    for l,r,o in gf8_terms():
                        lm = sum(((l&v).bit_count()&1)<<i for i,v in enumerate(ev))
                        rm = sum(((r&v).bit_count()&1)<<i for i,v in enumerate(ev))
                        terms.append((lm,rm,mul(L,apply(emb,o),MOD)))
                yield {'root':root,'w':w,'points':pts,'terms':tuple(terms),
                       'independent_frame_cx':2*sum(a.bit_count()+b.bit_count()+c.bit_count()-3 for a,b,c in terms)}
            if seen>=generators:
                break


GF4 = 7
GF4_TERMS = ((1,1,3),(2,2,1),(3,3,2))


def poly_remainder(coeffs, a, b):
    """GF(4)[x] modulo x²+a*x+b, using ordinary coefficient arithmetic."""
    c = list(coeffs)
    while len(c)<2:c.append(0)
    for i in range(len(c)-1,1,-1):
        c[i-1] ^= mul(c[i],a,GF4)
        c[i-2] ^= mul(c[i],b,GF4)
    return c[0],c[1]


def gf4_matrix_inverse(rows):
    n=len(rows);m=[list(r)+[int(i==j) for j in range(n)] for i,r in enumerate(rows)]
    for i in range(n):
        j=next((j for j in range(i,n) if m[j][i]),None)
        if j is None:raise ValueError('singular CRT')
        m[i],m[j]=m[j],m[i];v=power(m[i][i],2,GF4)
        m[i]=[mul(v,x,GF4) for x in m[i]]
        for j in range(n):
            if i!=j and m[j][i]:
                v=m[j][i];m[j]=[x^mul(v,y,GF4) for x,y in zip(m[j],m[i])]
    return [r[n:] for r in m]


@lru_cache(maxsize=20)
def gf4_crt(quadratics):
    rows=[tuple(power(a,i,GF4) for i in range(11)) for a in range(4)]
    rows.append(tuple(int(i==10) for i in range(11)))
    for a,b in quadratics:
        rems=[poly_remainder([0]*i+[1],a,b) for i in range(11)]
        rows.extend(tuple(r[j] for r in rems) for j in range(2))
    return gf4_matrix_inverse(rows)


def gf4_candidates(generators=8):
    """Independent GF(4^6) CRT: four finite points, infinity, 3 quadratic residues.

    Each of five degree-one factors uses three binary products and each of
    three quadratic factors uses nine; all 42 terms remain in the original
    GF4096 polynomial coordinates. No external competitor code imported.
    """
    if not 1<=generators<=64:raise ValueError('generator budget')
    quads=[(a,b) for a in range(1,4) for b in range(1,4)
           if all(mul(x,x,GF4)^mul(a,x,GF4)^b for x in range(4))]
    for root in range(2,4096):
        if mul(root,root,MOD)^root^1:continue
        emb=(1,root);seen=0
        for w in range(2,4096):
            cols=tuple(mul(c,power(w,i,MOD),MOD) for i in range(6) for c in emb)
            inv=invert_binary(cols)
            if inv is None:continue
            seen+=1; coeffs=[[(c>>(2*i))&3 for i in range(6)] for c in inv]
            for qs in combinations(quads,3):
                I=gf4_crt(qs)
                lift=[horner([apply(emb,I[i][j]) for i in range(11)],w,MOD) for j in range(11)]
                terms=[]
                def add(ev,out0,out1=0,coeff0=1,coeff1=0):
                    for l,r,o in GF4_TERMS:
                        lm=sum(((l&v).bit_count()&1)<<i for i,v in enumerate(ev));rm=sum(((r&v).bit_count()&1)<<i for i,v in enumerate(ev))
                        output=mul(out0,apply(emb,mul(o,coeff0,GF4)),MOD)^mul(out1,apply(emb,mul(o,coeff1,GF4)),MOD)
                        terms.append((lm,rm,output))
                for a in range(4):add([horner(c,a,GF4) for c in coeffs],lift[a])
                add([c[-1] for c in coeffs],lift[4])
                for j,(a,b) in enumerate(qs):
                    residues=[poly_remainder(c,a,b) for c in coeffs];lo,hi=lift[5+2*j:7+2*j]
                    add([v[0] for v in residues],lo,hi,1,1)
                    add([v[0]^v[1] for v in residues],lo,hi,0,1)
                    add([v[1] for v in residues],lo,hi,b,a^1)
                yield {'root':root,'w':w,'quadratics':qs,'terms':tuple(terms),
                       'independent_frame_cx':2*sum(a.bit_count()+b.bit_count()+c.bit_count()-3 for a,b,c in terms)}
            if seen>=generators:break
