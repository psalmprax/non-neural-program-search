"""Independent recomputation of UMSD-FROZEN-XDOMAIN-001 v1 for the delegated review of 11 December 2026.

Usage: python3 check_umsd_frozen_xdomain_v1.py src/fixtures/umsd_frozen_cross_domain_v1.json
Reads the fixture file and checks every expected outcome with Python's Fraction only: no UMSD module is imported,
so this does not share code with the implementation under review. One-state domains are intervals and the two-state
domains are boxes, so set equality is checked on interval endpoints.
"""
import json
import sys
from fractions import Fraction as Q
from itertools import product

d = json.load(open(sys.argv[1]))
r = lambda p: Q(p[0], p[1])


def field(model, override=None):
    """{component: {powers: coefficient}} from the fixture's term lists."""
    comps = override if override is not None else model["components"]
    return [{tuple(t["powers"]): r(t["coefficient"]) for t in c["terms"]} for c in comps]


def poly_mul(a, b):
    out = {}
    for (pa, ca), (pb, cb) in product(a.items(), b.items()):
        k = tuple(x + y for x, y in zip(pa, pb))
        out[k] = out.get(k, 0) + ca * cb
    return {k: v for k, v in out.items() if v != 0}


def poly_add(a, b, s=1):
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0) + s * v
    return {k: v for k, v in out.items() if v != 0}


def compose(F, A, n):
    """F(A y) as polynomials in y: substitute x_i = sum_j A_ij y_j."""
    lin = [{tuple(1 if t == j else 0 for t in range(n)): A[i][j] for j in range(n) if A[i][j] != 0} for i in range(n)]
    out = []
    for comp in F:
        acc = {}
        for powers, c in comp.items():
            term = {tuple([0] * n): c}
            for i, e in enumerate(powers):
                for _ in range(e):
                    term = poly_mul(term, lin[i])
            acc = poly_add(acc, term)
        out.append(acc)
    return out


def residual(src, tgt, A, override=None):
    n = len(A)
    F, G = field(src), field(tgt, override)
    lhs = compose(F, A, n)
    rhs = [{} for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if A[i][j] != 0:
                rhs[i] = poly_add(rhs[i], {k: A[i][j] * v for k, v in G[j].items()})
    return [poly_add(lhs[i], rhs[i], -1) for i in range(n)]


def box(dom):
    """Per variable (low, high) from one-variable constraints a*v <= b (every constraint here has one variable)."""
    n = len(dom["variables"])
    lo, hi = [None] * n, [None] * n
    for c in dom["constraints"]:
        a = [r(x) for x in c["coefficients"]]
        (i,) = [k for k in range(n) if a[k] != 0]
        b = r(c["bound"]) / a[i]
        if a[i] > 0:
            hi[i] = b if hi[i] is None else min(hi[i], b)
        else:
            lo[i] = b if lo[i] is None else max(lo[i], b)
    return lo, hi


def image_box(A, lo, hi):
    """Image of a box under x = A y when A is a scaled permutation with positive entries."""
    n = len(A)
    out_lo, out_hi = [None] * n, [None] * n
    for i in range(n):
        (j,) = [k for k in range(n) if A[i][k] != 0]
        assert A[i][j] > 0
        out_lo[i], out_hi[i] = A[i][j] * lo[j], A[i][j] * hi[j]
    return out_lo, out_hi


def si_matrix(src, tgt, A):
    sx = [r(v["unit_to_si_scale"]) for v in src["semantics"]["variables"]]
    sy = [r(v["unit_to_si_scale"]) for v in tgt["semantics"]["variables"]]
    return [[sx[i] * A[i][j] / sy[j] for j in range(len(A))] for i in range(len(A))]


report = []
pos = d["positive_control"]
A1 = [[r(x) for x in row] for row in d["coordinate_map_source_equals_A_target"]]
report.append(("POS-001 residual F(Ay) - A G(y)", residual(pos["source"], pos["target"], A1)))
report.append(("POS-001 SI-scaled map", si_matrix(pos["source"], pos["target"], A1)))
lo_s, hi_s = box(pos["source"]["state_domain"]); lo_t, hi_t = box(pos["target"]["state_domain"])
report.append(("POS-001 source box / image of target box", ((lo_s, hi_s), image_box(A1, lo_t, hi_t))))
report.append(("POS-001 vector field at the source bounds (forward invariance)",
               [sum(c * x ** p[0] for p, c in field(pos["source"])[0].items()) for x in (lo_s[0], hi_s[0])]))
report.append(("POS-001 source field just above capacity, x = 101", sum(c * Q(101) ** p[0] for p, c in field(pos["source"])[0].items())))
negs = {n["id"]: n for n in d["negative_controls"]}
nd = negs["NEG-DYN-001"]
override = nd["target_component_terms"]
override = [{"terms": override}] if override and "terms" not in override[0] else override
report.append(("NEG-DYN-001 residual (nonzero: the map must be rejected)", residual(pos["source"], pos["target"], A1, override)))
report.append(("NEG-DYN-001 expected", (nd["expected_dynamical_status"], nd["expected_semantic_status"])))
nk = negs["NEG-SEM-KIND-001"]
report.append(("NEG-SEM-KIND-001 quantity kinds, source / target",
               (pos["source"]["semantics"]["variables"][0]["quantity_kind"], nk["target_quantity_kind"], nk["expected_semantic_status"])))
nc = negs["NEG-SEM-CONTEXT-001"]
report.append(("NEG-SEM-CONTEXT-001 assumption tags, source / target",
               (pos["source"]["semantics"]["assumption_tags"], nc["target_assumption_tags"], nc["expected_semantic_status"])))
ndom = negs["NEG-DOMAIN-001"]
lo_n, hi_n = box(ndom["target_state_domain"])
img = image_box(A1, lo_n, hi_n)
witness = hi_s[0]                                   # the source upper bound, x = 100, is y = 1 in target coordinates
report.append(("NEG-DOMAIN-001 source box / image of tightened target box", ((lo_s, hi_s), img)))
report.append(("NEG-DOMAIN-001 witness x = 100: in source, in image of tightened target",
               (lo_s[0] <= witness <= hi_s[0], img[0][0] <= witness <= img[1][0]), ))
report.append(("NEG-DOMAIN-001 expected", (ndom["expected_semantic_status"], ndom["expected_polyhedral_status"])))
pos2 = d["positive_control_variable_permutation"]
A2 = [[r(x) for x in row] for row in pos2["coordinate_map_source_equals_A_target"]]
report.append(("POS-002 residual", residual(pos2["source"], pos2["target"], A2)))
report.append(("POS-002 SI-scaled map", si_matrix(pos2["source"], pos2["target"], A2)))
lo_s2, hi_s2 = box(pos2["source"]["state_domain"]); lo_t2, hi_t2 = box(pos2["target"]["state_domain"])
report.append(("POS-002 source box / image of target box", ((lo_s2, hi_s2), image_box(A2, lo_t2, hi_t2))))
for name, value in report:
    print(f"{name}: {value}")
