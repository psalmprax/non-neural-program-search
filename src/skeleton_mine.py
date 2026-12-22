"""The UMSD skeleton miner, Phase 0 (docs/umsd_skeleton_miner_v0.1.md).

Systems pass gates in order (parse and budget, polyhedron redundancy, canonicalization within 5 s, semantic envelope,
non-triviality), are clustered by canonical bytes, and clusters pass provenance support, diversity, replay and result
transfer before they are lifted and ranked. Every decision goes to the hash-chained store; nothing is deleted.
"""
from __future__ import annotations

import random
import time
from fractions import Fraction
from itertools import combinations_with_replacement

import skeleton_canon as K
from skeleton_store import SkeletonStore
from umsd.polyhedral_equivalence import _fourier_motzkin_witness

NODES_MIN = 4
SYMMETRY_MAX = Fraction(1, 2)
DIVERSITY_MIN = 3
SUPPORT_MIN = 2
SECONDS = 5.0
CLUSTER_CAP = 200
PH_OPS = 100_000
TIME_DIM = (Fraction(0), Fraction(0), Fraction(1), Fraction(0), Fraction(0), Fraction(0), Fraction(0))


def record_bytes(rec: dict) -> bytes:
    return K.encode(rec["kind"], rec["n"], rec["body"])


# ----------------------------------------------------------------------------------- polyhedra: redundant rows
def _normal(row):
    a, b = row
    d = abs(next(v for v in a if v != 0))
    return tuple(v / d for v in a), b / d


def irredundant(sys_: K.System) -> tuple[K.System, list, int, bool]:
    """Collapse positive multiples, then remove every row that is implied by the rows that no other row implies.
    The rule is symmetric (no order of rows enters), so the result does not depend on how rows or variables are
    listed. Returns (system, removed rows, elimination rows generated, within budget)."""
    rows = sorted(set(_normal(r) for r in sys_.data), key=lambda r: (r[1], r[0]))
    n, ops = sys_.n, 0

    def implied(row, others):
        nonlocal ops
        comp = (tuple(-v for v in row[0]), -row[1], True)
        status, _, used = _fourier_motzkin_witness(tuple((a, b, False) for a, b in others) + (comp,), n,
                                                   max(1, PH_OPS - ops))
        ops += used
        if status not in ("FEASIBLE", "INFEASIBLE"):
            raise OverflowError(status)
        return status == "INFEASIBLE"

    try:
        redundant = {r for r in rows if implied(r, [o for o in rows if o != r])}
        essential = [r for r in rows if r not in redundant]
        removed = sorted((r for r in redundant if implied(r, essential)), key=lambda r: (r[1], r[0]))
    except OverflowError:
        return sys_, [], ops, False
    keep = tuple(r for r in rows if r not in removed)
    return K.System(K.PH, n, keep), removed, ops, ops <= PH_OPS


# ------------------------------------------------------------------------------------------- semantic envelope
def _dimv(values) -> tuple:
    return tuple(Fraction(v) for v in values)


def envelope(rec: dict, sys_: K.System) -> str:
    """PASS, FAIL, or UNDECLARED: every term of equation i must have dim(x_i) / time."""
    if sys_.kind != K.VF or not rec.get("dims") or not rec.get("cdims"):
        return "UNDECLARED"
    dims = [_dimv(d) for d in rec["dims"]]
    for i, eq in enumerate(sys_.data):
        target = tuple(x - t for x, t in zip(dims[i], TIME_DIM))
        for m, _ in eq:
            key = K.mono_key(m)
            if key not in rec["cdims"][i]:
                return "FAIL"
            d = _dimv(rec["cdims"][i][key])
            for j, e in enumerate(m):
                d = tuple(x + e * y for x, y in zip(d, dims[j]))
            if d != target:
                return "FAIL"
    return "PASS"


# ------------------------------------------------------------------------------------------------- one system
def ingest(rec: dict) -> tuple[dict, K.System | None, K.Canonical | None]:
    out = {"id": rec["id"], "kind": rec["kind"], "n": rec["n"], "stratum": rec.get("stratum"),
           "field": rec.get("field"), "source": rec.get("source"), "status": None}
    data = record_bytes(rec)
    if len(data) >= 7 and data[6] > K.N_MAX:
        out["status"] = "BUDGET_N"
        return out, None, None
    try:
        sys_ = K.parse(data)
    except K.SkeletonInputError as exc:
        out.update(status="PARSE", reason=str(exc))
        return out, None, None
    if sys_.kind == K.PH:
        sys_, removed, ops, ok = irredundant(sys_)
        out.update(removed_rows=[[[K.fmt(v) for v in a], K.fmt(b)] for a, b in removed], ph_ops=ops)
        if not ok:
            out["status"] = "BUDGET_PH"
            return out, sys_, None
    t0 = time.perf_counter()
    can = K.canonical_of(sys_)
    out["seconds"] = round(time.perf_counter() - t0, 4)
    out.update(canonical=can.canonical.hex(), digest=can.sha256.hex(), sigma=list(can.sigma), lam=K.fmt(can.lam),
               orbit=can.orbit_size)
    if out["seconds"] > SECONDS:
        out["status"] = "BUDGET_TIME"
        return out, sys_, can
    out["envelope"] = envelope(rec, sys_)
    if out["envelope"] == "FAIL":
        out["status"] = "ENVELOPE"
        return out, sys_, can
    out["nodes"] = K.nodes(can)
    sym = K.symmetry(can)
    out["symmetry"] = K.fmt(sym)
    if out["nodes"] < NODES_MIN:
        out["status"] = "TRIVIAL_NODES"
    elif sym > SYMMETRY_MAX:
        out["status"] = "TRIVIAL_SYMMETRY"
    else:
        out["status"] = "OK"
    return out, sys_, can


# ------------------------------------------------------------------------------- lift: replay and transfer
def _padd(a, b):
    out = dict(a)
    for m, c in b.items():
        out[m] = out.get(m, 0) + c
    return {m: c for m, c in out.items() if c != 0}


def _pmul(a, b):
    out = {}
    for m1, c1 in a.items():
        for m2, c2 in b.items():
            m = tuple(x + y for x, y in zip(m1, m2))
            out[m] = out.get(m, 0) + c1 * c2
    return {m: c for m, c in out.items() if c != 0}


def _deriv(p, k):
    out = {}
    for m, c in p.items():
        if m[k]:
            mm = list(m)
            mm[k] -= 1
            out[tuple(mm)] = out.get(tuple(mm), 0) + c * m[k]
    return out


def _lie(inv, field):
    total = {}
    for k, fk in enumerate(field):
        total = _padd(total, _pmul(_deriv(inv, k), fk))
    return total


def _eval(p, x):
    total = Fraction(0)
    for m, c in p.items():
        term = c
        for j, e in enumerate(m):
            term *= x[j] ** e
        total += term
    return total


def _results_hold(field, invariants, equilibria):
    if any(_lie(inv, field) for inv in invariants):
        return False
    return all(all(_eval(fk, x) == 0 for fk in field) for x in equilibria)


def rebuild(can: K.Canonical) -> K.System:
    """The member rebuilt from the canonical system with its sigma and lambda (section 6): canonical variable j is the
    member's variable tau(j), tau = sigma^-1, and every coefficient is multiplied back by lambda."""
    c = K.parse(can.canonical)
    n, sigma, lam = c.n, can.sigma, can.lam
    tau = [0] * n
    for i, j in enumerate(sigma):
        tau[j] = i
    tau = tuple(tau)
    if c.kind == K.VF:
        eqs = [None] * n
        for j, eq in enumerate(c.data):
            eqs[tau[j]] = tuple((K._rename(m, tau), v * lam) for m, v in eq)
        return K.System(K.VF, n, tuple(eqs))
    if c.kind == K.PI:
        return K.System(K.PI, n, (tuple((K._rename(m, tau), v * lam) for m, v in c.data[0]),))
    if c.kind == K.IF:
        return K.System(K.IF, n, tuple(tuple((K._rename(m, tau), v) for m, v in g) for g in c.data))
    if c.kind == K.PH:
        return K.System(K.PH, n, tuple((tuple(a[sigma[i]] for i in range(n)), b) for a, b in c.data))
    table = tuple(tuple(tau[c.data[sigma[a]][sigma[b]]] for b in range(n)) for a in range(n))
    return K.System(K.OT, n, table)


def _row_basis(gens) -> tuple:
    """Reduced row echelon basis of a span, eliminated here and not by the canonicalizer, whose faults the replay is
    there to catch."""
    rows = [dict(g) for g in gens]
    basis: list[tuple] = []
    for r in rows:
        r = {m: Fraction(c) for m, c in r.items() if c != 0}
        for p, b in basis:
            if p in r:
                k = r[p]
                r = {m: v for m in set(r) | set(b) if (v := r.get(m, 0) - k * b.get(m, 0)) != 0}
        if not r:
            continue
        p = min(r)
        r = {m: v / r[p] for m, v in r.items()}
        basis = [(q, {m: v for m in set(b) | set(r) if (v := b.get(m, 0) - b.get(p, 0) * r.get(m, 0)) != 0})
                 for q, b in basis] + [(p, r)]
    return tuple(sorted((p, tuple(sorted(b.items()))) for p, b in basis))


def _same_member(rebuilt: K.System, sys_: K.System) -> bool:
    """Equal as the member's own input, up to what the input grammar leaves free: term order (VF, PI exactly, with
    their scale), the basis of a span (IF) and the order and positive scale of rows (PH); OT exactly. Uses none of the
    canonicalizer's body code."""
    if sys_.kind in (K.VF, K.PI):
        return [dict(e) for e in rebuilt.data] == [dict(e) for e in sys_.data]
    if sys_.kind == K.PH:
        return {_normal(r) for r in rebuilt.data} == {_normal(r) for r in sys_.data}
    if sys_.kind == K.IF:
        return _row_basis(rebuilt.data) == _row_basis(sys_.data)
    return tuple(map(tuple, rebuilt.data)) == tuple(map(tuple, sys_.data))


def lift(members: list[tuple[dict, dict, K.System, K.Canonical]]) -> tuple[str, dict]:
    """Replay every member both ways (its sigma and lambda carry it to the canonical body, and the canonical system
    rebuilt with them is the member's own input), then carry every declared result to every other member."""
    canonical_body = members[0][3].body
    for rec, out, sys_, can in members:
        if K.apply(sys_, can.sigma, can.lam) != canonical_body or not _same_member(rebuild(can), sys_):
            return "REPLAY_FAIL", {"member": rec["id"]}
    transfers = 0
    if members[0][2].kind == K.VF:
        for a_rec, a_out, a_sys, a_can in members:
            res = a_rec.get("results") or {}
            invs = [K._poly(t, a_sys.n) for t in res.get("invariants", [])]
            eqs = [[Fraction(v) for v in x] for x in res.get("equilibria", [])]
            if not invs and not eqs:
                continue
            for b_rec, b_out, b_sys, b_can in members:
                if b_rec is a_rec:
                    if not _results_hold([dict(e) for e in a_sys.data], invs, eqs):
                        return "TRANSFER_FAIL", {"from": a_rec["id"], "to": a_rec["id"]}
                    continue
                inv_sigma_b = {c: j for j, c in enumerate(b_can.sigma)}
                to_b = [inv_sigma_b[a_can.sigma[i]] for i in range(a_sys.n)]   # A's variable i is B's variable to_b[i]
                b_invs = [{tuple(m[to_b.index(j)] for j in range(b_sys.n)): c for m, c in inv.items()} for inv in invs]
                b_eqs = []
                for x in eqs:
                    y = [None] * b_sys.n
                    for i, v in enumerate(x):
                        y[to_b[i]] = v
                    b_eqs.append(y)
                field = [dict(e) for e in b_sys.data]
                if not _results_hold(field, b_invs, b_eqs):
                    return "TRANSFER_FAIL", {"from": a_rec["id"], "to": b_rec["id"]}
                transfers += len(b_invs) + len(b_eqs)
    return "LIFTED", {"transfers_checked": transfers}


def is_empty(can: K.Canonical) -> bool:
    """The zero system, the zero polynomial, the empty span or no constraints."""
    sys_ = K.parse(can.canonical)
    if sys_.kind == K.OT:
        return False
    return all(len(part) == 0 for part in sys_.data)


# --------------------------------------------------------------------------------------------------- mining
def mine(records: list[dict], store: SkeletonStore | None = None, pool: str = "main") -> dict:
    systems, held = [], {}
    for rec in records:
        out, sys_, can = ingest(rec)
        out["pool"] = pool
        systems.append(out)
        if store is not None:
            store.append({"event": "system", **out})
        if out["status"] == "OK":
            held.setdefault(can.canonical, []).append((rec, out, sys_, can))
    clusters, digests = [], {}
    for canonical, members in held.items():
        dg = members[0][3].sha256.hex()
        if dg in digests and digests[dg] != canonical:
            clusters.append({"pool": pool, "status": "COLLISION", "digest": dg})
        digests[dg] = canonical
        if len(members) < 2:
            continue
        fields = sorted({m[0].get("field") for m in members})
        sources = sorted({m[0].get("source") for m in members})
        c = {"pool": pool, "canonical": canonical.hex(), "digest": dg, "kind": members[0][0]["kind"],
             "members": [m[0]["id"] for m in members], "fields": fields, "diversity": len(fields),
             "support": len(sources), "nodes": members[0][1]["nodes"], "rank": 0}
        if c["support"] < SUPPORT_MIN:
            c["status"] = "SINGLE_SOURCE"
        elif c["diversity"] < DIVERSITY_MIN:
            c["status"] = "LOW_DIVERSITY"
        elif is_empty(members[0][3]):
            c["status"] = "EMPTY"
        else:
            status, detail = lift(members)
            c["status"], c["lift"] = status, detail
            if status == "LIFTED":
                c["rank"] = c["diversity"] * c["support"] * min(Fraction(1), Fraction(c["nodes"], 8))
        clusters.append(c)
    ranked = sorted((c for c in clusters if "members" in c), key=lambda c: (-Fraction(c["rank"]), c["canonical"]))
    for i, c in enumerate(ranked):
        if i >= CLUSTER_CAP:
            c["status"] = "CAP"
        c["rank"] = str(c["rank"])
        if store is not None:
            store.append({"event": "cluster", **c})
    return {"systems": systems, "clusters": ranked + [c for c in clusters if "members" not in c]}


def clustered_share(result: dict) -> tuple[int, int]:
    """(systems in a canonical group of two or more among those that passed every system gate, all systems)."""
    clustered = {m for c in result["clusters"] if "members" in c for m in c["members"]}
    return len(clustered), len(result["systems"])


# ------------------------------------------------------------------------------------------------- null model
def _monomials(n: int, degree: int) -> list[tuple]:
    out = []
    for d in range(degree + 1):
        for combo in combinations_with_replacement(range(n), d):
            m = [0] * n
            for i in combo:
                m[i] += 1
            out.append(tuple(m))
    return out


def null_model(drawn: list[dict], base_seed: int = 35900, per_fixture: int = 10) -> list[dict]:
    """The registered null model: per drawn fixture, random systems of its kind, size and term counts, monomials
    up to its own top degree, coefficients from the drawn fixtures' canonical coefficients of that kind."""
    cans = {}
    for rec in drawn:
        out, sys_, can = ingest(rec)
        cans[rec["id"]] = (sys_, can)
    pools = {"VF": [], "IF": [], "PH_a": [], "PH_b": []}
    for rec in drawn:
        sys_, can = cans[rec["id"]]
        if can is None:
            continue
        c = K.parse(can.canonical)
        if c.kind == K.VF:
            pools["VF"] += [v for eq in c.data for _, v in eq]
        elif c.kind == K.IF:
            pools["IF"] += [v for g in c.data for _, v in g]
        elif c.kind == K.PH:
            for a, b in c.data:
                pools["PH_a"] += [v for v in a if v != 0]
                pools["PH_b"].append(b)
    nulls = []
    for idx, rec in enumerate(drawn):
        sys_, can = cans[rec["id"]]
        if can is None:
            continue
        c = K.parse(can.canonical)
        for j in range(per_fixture):
            rng = random.Random(base_seed + 10 * idx + j)
            rid = f"NULL-{rec['id']}-{j}"
            if c.kind in (K.VF, K.IF):
                gens = c.data if c.kind == K.VF else [g for g in c.data if g]
                top = max((sum(m) for g in gens for m, _ in g), default=1)
                monos = _monomials(c.n, top)
                pool = pools["VF" if c.kind == K.VF else "IF"]
                polys = [{m: rng.choice(pool) for m in rng.sample(monos, len(g))} for g in gens]
                body = (";".join(f"E{i}:" + K.poly_str(p) for i, p in enumerate(polys)) if c.kind == K.VF
                        else ";".join(K.poly_str(p) for p in polys))
            elif c.kind == K.PH:
                rows = []
                for a, _ in c.data:
                    k = sum(1 for v in a if v != 0)
                    pos = rng.sample(range(c.n), k)
                    rows.append((tuple(rng.choice(pools["PH_a"]) if i in pos else Fraction(0) for i in range(c.n)),
                                 rng.choice(pools["PH_b"])))
                body = ";".join(",".join(K.fmt(v) for v in a) + "<=" + K.fmt(b) for a, b in rows)
            else:
                body = ",".join(str(rng.randrange(c.n)) for _ in range(c.n * c.n))
            nulls.append({"id": rid, "kind": rec["kind"], "n": c.n, "body": body, "field": "null",
                          "source": rid, "stratum": "NULL"})
    return nulls
