"""RDTE V: bounded planar information geometry and finite tensor obstructions.

Price is a mathematical resource model, not elapsed time, memory, or energy.
All tensors and local maps are over Q (integer input); rank tests are necessary
only. A network edge is a shared-label (GHZ) resource, not arbitrary hardware.
"""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
from math import isqrt, prod
import json
from time import process_time_ns, monotonic_ns

SCALE = 10**6
MAX_CELLS = 4096


def _bounded(seq, n, message):
    from itertools import islice
    result = tuple(islice(iter(seq), n+1))
    if len(result) > n:
        raise ValueError(message)
    return result


def _int(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError("integer outside declared bounds")
    return x


def _points(points):
    pts = tuple(tuple(_bounded(p, 2, "planar coordinates")) for p in
                _bounded(points, 32, "too many points"))
    if not pts or any(len(p) != 2 for p in pts):
        raise ValueError("expected nonempty planar points")
    return tuple(tuple(_int(x, -10**6, 10**6) for x in p) for p in pts)


def hull(points):
    """Integer monotone chain; collinear interior and duplicate sites vanish."""
    pts = sorted(set(_points(points)))
    if len(pts) <= 1:
        return tuple(pts)
    def half(order):
        out = []
        for p in order:
            while len(out) >= 2:
                a, b = out[-2:]
                if (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]) > 0:
                    break
                out.pop()
            out.append(p)
        return out
    return tuple(half(pts)[:-1] + half(reversed(pts))[:-1])


def _distance(a, b):
    square = sum((x-y)**2 for x, y in zip(a, b))*SCALE**2
    lo = isqrt(square)
    return lo, lo + (lo*lo != square)


def price(points, bits):
    """Outward integer interval for half-perimeter times integral log2(q).

    Endpoints are in units of 1/SCALE. Degenerate segments have width length.
    No floating point estimate is used in a certificate.
    """
    bits = _int(bits, 0, 64)
    h = hull(points)
    if len(h) == 1:
        return (0, 0)
    lengths = [_distance(a, b) for a,b in zip(h, h[1:]+h[:1])]
    lo = sum(x[0] for x in lengths)*bits
    hi = sum(x[1] for x in lengths)*bits
    return lo//2, (hi+1)//2


def width_bounds(points,bits):
    """Higher-dimensional conservative interval, normalized on segments.

    Diameter <= mean width <= length of any spanning tree: a translated
    zonotope of tree edges contains the hull, and widths add on Minkowski
    sums. Use a minimum spanning tree of the outward upper edge lengths.
    This is not exact integration of widths in dimension > 2.
    """
    pts=tuple(tuple(_bounded(p,8,"dimension cap")) for p in
              _bounded(points,32,"too many points"))
    if not pts or not 1<=len(pts[0])<=8 or any(len(p)!=len(pts[0]) for p in pts):
        raise ValueError("consistent dimension required")
    pts=tuple(tuple(_int(x,-10**6,10**6) for x in p) for p in pts)
    bits=_int(bits,0,64)
    if len(pts[0])==2:
        return price(pts,bits)
    if len(pts[0])==1:
        distance=(max(p[0] for p in pts)-min(p[0] for p in pts))*SCALE*bits
        return distance,distance
    if len(pts)==1:
        return 0,0
    lengths=[(_distance(a,b),i,j) for (i,a),(j,b) in combinations(enumerate(pts),2)]
    lower=max(lo for (lo,_),_,_ in lengths)
    components=[{i} for i in range(len(pts))]
    upper=0
    for (_,hi),i,j in sorted(lengths,key=lambda r:(r[0][1],r[1],r[2])):
        a=next(c for c in components if i in c)
        b=next(c for c in components if j in c)
        if a!=b:
            components.remove(a)
            components.remove(b)
            components.append(a|b)
            upper+=hi
    return lower*bits,upper*bits


def _shape(shape):
    s = _bounded(shape, 6, "too many axes")
    if len(s) < 2:
        raise ValueError("at least two sites")
    s = tuple(_int(x, 1, 8) for x in s)
    if prod(s) > MAX_CELLS:
        raise ValueError("tensor cell cap")
    return s


def _tensor(shape, values):
    s = _shape(shape)
    v = _bounded(values, MAX_CELLS, "tensor cell cap")
    if len(v) != prod(s):
        raise ValueError("tensor size mismatch")
    return s, tuple(_int(x, -2**32, 2**32) for x in v)


def _index(coord, shape):
    i = 0
    for x, d in zip(coord, shape):
        i = i*d+x
    return i


def _coords(shape):
    return product(*(range(d) for d in shape))


def _cut(cut, n):
    c = tuple(sorted(_bounded(cut, n, "cut cap")))
    if not c or len(c) >= n or len(set(c)) != len(c):
        raise ValueError("nontrivial unique cut required")
    return tuple(_int(x, 0, n-1) for x in c)


def cuts(n):
    n = _int(n, 2, 6)
    return tuple(c for k in range(1,n) for c in combinations(range(n),k) if 0 in c)


def rank(shape, values, cut):
    s,v = _tensor(shape, values)
    c = _cut(cut, len(s))
    other = tuple(i for i in range(len(s)) if i not in c)
    left,right = tuple(s[i] for i in c), tuple(s[i] for i in other)
    rows = [[Fraction(0) for _ in range(prod(right))] for _ in range(prod(left))]
    for coord, x in zip(_coords(s),v):
        rows[_index(tuple(coord[i] for i in c),left)][
            _index(tuple(coord[i] for i in other),right)] = Fraction(x)
    r = 0
    for j in range(len(rows[0])):
        p = next((i for i in range(r,len(rows)) if rows[i][j]),None)
        if p is None:
            continue
        rows[r],rows[p] = rows[p],rows[r]
        pivot = rows[r][j]
        for i in range(r+1,len(rows)):
            if not rows[i][j]:
                continue
            q = rows[i][j]/pivot
            for k in range(j,len(rows[0])):
                val = rows[i][k]-q*rows[r][k]
                if max(val.numerator.bit_length(),val.denominator.bit_length()) > 8192:
                    raise ValueError("rank arithmetic cap")
                rows[i][k] = val
        r += 1
        if r == len(rows):
            break
    return r


def _digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def obstruction(source_shape, source, target_shape, target):
    """Exact flattening ranks obstruct local linear restrictions over Q."""
    a,x = _tensor(source_shape,source)
    b,y = _tensor(target_shape,target)
    if len(a) != len(b):
        raise ValueError("site mismatch")
    rows = [[list(c),rank(a,x,c),rank(b,y,c)] for c in cuts(len(a))]
    status = "OBSTRUCTED" if any(r<s for _,r,s in rows) else "NOT_RULED_OUT"
    return dict(schema=1,source=_digest([a,x]),target=_digest([b,y]),ranks=rows,status=status)


def verify_obstruction(source_shape,source,target_shape,target,certificate,pin):
    """Pinned, replayable receipt. Recompute; never accept an unverified rank."""
    try:
        return (_digest(certificate)==pin and certificate==
                obstruction(source_shape,source,target_shape,target))
    except (ValueError,TypeError,OverflowError):
        return False


def restrict(shape, values, maps):
    """Check a constructive integer local-linear witness by exact contraction."""
    s,v = _tensor(shape,values)
    maps = _bounded(maps,6,"map cap")
    if len(maps)!=len(s):
        raise ValueError("one map per site")
    for axis, matrix in enumerate(maps):
        m = tuple(tuple(_int(x,-2**16,2**16) for x in _bounded(row,8,"map width"))
                  for row in _bounded(matrix,8,"map height"))
        if not m or any(len(row)!=s[axis] for row in m):
            raise ValueError("local map dimensions")
        out = _shape(s[:axis]+(len(m),)+s[axis+1:])
        buf = []
        for c in _coords(out):
            val = sum(m[c[axis]][j]*v[_index(c[:axis]+(j,)+c[axis+1:],s)]
                      for j in range(s[axis]))
            if abs(val)>2**32:
                raise ValueError("contraction arithmetic cap")
            buf.append(val)
        s,v = out,tuple(buf)
    return s,v


def _edges(edges,n):
    es = []
    for edge in _bounded(edges,12,"edge cap"):
        e = tuple(sorted(_int(i,0,n-1) for i in _bounded(edge,n,"edge size")))
        if len(e)<2 or len(set(e))!=len(e):
            raise ValueError("nontrivial unique edge sites")
        es.append(e)
    if not es or len(set(es))!=len(es):
        raise ValueError("expected distinct edges")
    return tuple(es)


def _cross(edge,cut):
    return bool(set(edge)&set(cut)) and bool(set(edge)-set(cut))


def demands(shape,values):
    s,v = _tensor(shape,values)
    # ceil(log2(rank)); rank zero needs no resource in this model.
    return tuple((c,max(0,(rank(s,v,c)-1).bit_length()) if any(v) else 0)
                 for c in cuts(len(s)))


def network_obstruction(shape,values,edges,bits):
    """Necessary cut capacity for a product of shared-label tensors.

    Each crossing q=2**b hyperedge contributes rank q across that cut.
    Local linear contractions cannot increase flattening rank.
    """
    s,v = _tensor(shape,values)
    es = _edges(edges,len(s))
    bs = tuple(_int(x,0,64) for x in _bounded(bits,len(es),"capacity cap"))
    if len(bs)!=len(es):
        raise ValueError("capacity length")
    return tuple((c,d,sum(b for e,b in zip(es,bs) if _cross(e,c)))
                 for c,d in demands(s,v)
                 if sum(b for e,b in zip(es,bs) if _cross(e,c))<d)


def lower_bound(points,edges,shape,values,weights=None):
    """Dual certificate for geometric cost in a declared shared-label network.

    Nonnegative integer cut multipliers, in scaled price units, must load each
    permitted edge by <= its outward lower price for one bit. Then the sum
    of multiplier * required cut bits lower-bounds every feasible network.
    Greedy multipliers are feasible, not necessarily optimal.
    """
    pts = _points(points)
    s,v = _tensor(shape,values)
    if len(pts)!=len(s):
        raise ValueError("one point per tensor site")
    es = _edges(edges,len(s))
    ds = demands(s,v)
    costs = [price([pts[i] for i in e],1)[0] for e in es]
    if weights is None:
        residual = costs.copy()
        w = []
        for c,d in ds:
            ix = [i for i,e in enumerate(es) if _cross(e,c)]
            q = min((residual[i] for i in ix),default=0) if d else 0
            w.append(q)
            for i in ix:
                residual[i]-=q
    else:
        w = [_int(x,0,10**15) for x in _bounded(weights,len(ds),"dual cap")]
        if len(w)!=len(ds):
            raise ValueError("dual length")
    loads = [sum(q for (c,_),q in zip(ds,w) if _cross(e,c)) for e in es]
    if any(a>b for a,b in zip(loads,costs)):
        raise ValueError("invalid dual: edge overloaded")
    return dict(schema=1,points=[list(p) for p in pts],edges=[list(e) for e in es],
                target=_digest([s,v]),cuts=[[list(c),d] for c,d in ds],
                weights=w,costs=costs,loads=loads,bound=sum(d*q for (_,d),q in zip(ds,w)),
                scale=SCALE)


def verify_bound(points,edges,shape,values,certificate,pin):
    try:
        return (_digest(certificate)==pin and certificate==
                lower_bound(points,edges,shape,values,certificate["weights"]))
    except (ValueError,TypeError,KeyError,OverflowError):
        return False


def shared_label(n):
    n = _int(n,2,6)
    return (2,)*n,tuple(int(len(set(c))==1) for c in _coords((2,)*n))


def equality_witness(n,edges,bits):
    """Explicit binary equality-map contraction, independently of cut ranks.

    An isolated site admits either output. For each active edge sum its two
    labels and at each incident site require equality with its output.
    Returns the full tensor. Capacity here is strictly 0/1.
    """
    n = _int(n,2,6)
    es = _edges(edges,n)
    bs = tuple(_int(x,0,1) for x in _bounded(bits,len(es),"capacity cap"))
    if len(bs)!=len(es):
        raise ValueError("capacity length")
    active = tuple(e for e,b in zip(es,bs) if b)
    out = []
    for c in _coords((2,)*n):
        out.append(sum(all(all(c[i]==v for i in e) for e,v in zip(active,labels))
                       for labels in product(range(2),repeat=len(active))))
    return tuple(out)


def search_shared_label(points,edges,*,prune=True):
    """Bounded search for a binary common label with equality-map witnesses.

    Minimize summed rounded upper edge prices. This is NOT a general tensor
    restriction solver. Every accepted network is checked constructively.
    """
    start,wall=process_time_ns(),monotonic_ns()
    pts=_points(points)
    n=_int(len(pts),2,6)
    es=_edges(edges,n)
    # Avoid an exponential contraction on arbitrary 12-edge, 6-site inputs.
    if len(es)>8:
        raise ValueError("witness enumeration cap")
    s,v=shared_label(n)
    ds=demands(s,v)
    prices=[price([pts[i] for i in e],1) for e in es]
    cross=[[int(_cross(e,c)) for e in es] for c,_ in ds]
    best=None
    checks=cut_pruned=cost_pruned=0
    for bits in product(range(2),repeat=len(es)):
        hi=sum(b*p[1] for b,p in zip(bits,prices))
        if prune and best is not None and hi>=best[0]:
            cost_pruned+=1
            continue
        if prune and any(sum(b*x for b,x in zip(bits,row))<d
                         for row,(_,d) in zip(cross,ds)):
            cut_pruned+=1
            continue
        checks+=1
        if equality_witness(n,es,bits)==v and (best is None or hi<best[0]):
            best=(hi,bits)
    return dict(status="VALIDATED" if best else "NO_WITNESS",
                upper_price=best[0] if best else None,
                bits=list(best[1]) if best else None,
                candidates=2**len(es),witness_checks=checks,cut_pruned=cut_pruned,
                cost_pruned=cost_pruned,cpu_ns=process_time_ns()-start,
                wall_ns=monotonic_ns()-wall)
