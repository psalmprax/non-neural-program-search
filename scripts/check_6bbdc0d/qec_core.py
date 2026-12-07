"""Independent check of QEC-X core results (not using its referee code for the answers).

For every candidate the proposer emits: recompute n, k, d by brute force with numpy,
and compare with the module's verify_* output. Then recompute the exact ML failure
probabilities for the Steane code (iid X/Z) and the five-qubit code (depolarizing).
"""
import sys, itertools, json, time
import numpy as np

SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qec_x as q


def bitrows(masks, n):
    return np.array([[(m >> i) & 1 for i in range(n)] for m in masks], dtype=np.uint8).reshape(len(masks), n)


def rank2(M):
    M = M.copy() % 2
    r = 0
    rows, cols = M.shape
    for c in range(cols):
        piv = None
        for i in range(r, rows):
            if M[i, c]:
                piv = i
                break
        if piv is None:
            continue
        M[[r, piv]] = M[[piv, r]]
        for i in range(rows):
            if i != r and M[i, c]:
                M[i] ^= M[r]
        r += 1
        if r == rows:
            break
    return r


def css_distance_bruteforce(checks, stabs, n):
    """min weight of v in ker(checks) not in rowspace(stabs); all 2^n vectors, vectorised."""
    v = np.arange(1, 1 << n, dtype=np.uint64)
    ok = np.ones(v.shape, dtype=bool)
    for row in checks:
        ok &= (np.bitwise_count(v & np.uint64(row)) & 1) == 0
    ker = v[ok]
    # rowspace of stabs as an explicit set
    span = {0}
    for s in stabs:
        span |= {x ^ s for x in span}
    span_arr = np.array(sorted(span), dtype=np.uint64)
    notin = ~np.isin(ker, span_arr)
    cand = ker[notin]
    if cand.size == 0:
        return None
    return int(np.bitwise_count(cand).min())


def pauli_to_xz(s):
    x = z = 0
    for i, ch in enumerate(s):
        if ch in "XY":
            x |= 1 << i
        if ch in "ZY":
            z |= 1 << i
    return x, z


def sympl(a, b):
    return (bin(a[0] & b[1]).count("1") + bin(a[1] & b[0]).count("1")) & 1


def stab_params_bruteforce(gens, n):
    """k and d of a general stabilizer code by enumerating all 4^n Paulis (n small)."""
    xz = [pauli_to_xz(g) for g in gens]
    for a in xz:
        for b in xz:
            assert sympl(a, b) == 0, "generators do not commute"
    M = np.array([[(x >> i) & 1 for i in range(n)] + [(z >> i) & 1 for i in range(n)] for x, z in xz], dtype=np.uint8)
    r = rank2(M)
    k = n - r
    span = {(0, 0)}
    for g in xz:
        span |= {(a ^ g[0], b ^ g[1]) for a, b in span}
    best = None
    for x in range(1 << n):
        for z in range(1 << n):
            if x == 0 and z == 0:
                continue
            w = bin(x | z).count("1")
            if best is not None and w >= best:
                continue
            if any(sympl((x, z), g) for g in xz):
                continue
            if (x, z) in span:
                continue
            best = w
    return k, best


out = {"css": [], "stabilizer": []}
for max_q in (24,):
    for cand in q.propose_css_candidates(max_q):
        n = cand["n_qubits"]
        hx, hz = cand["hx"], cand["hz"]
        t = time.time()
        theirs = q.verify_css_code(hx, hz, n_qubits=n, max_states=50_000_000, time_limit_seconds=600)
        t_theirs = time.time() - t
        HX, HZ = bitrows(hx, n), bitrows(hz, n)
        comm = int(((HX.astype(int) @ HZ.T.astype(int)) % 2).sum())
        k = n - rank2(HX) - rank2(HZ)
        if n <= 24:
            dx = css_distance_bruteforce(hz, hx, n)
            dz = css_distance_bruteforce(hx, hz, n)
            d = None if (dx is None or dz is None) else min(dx, dz)
        else:
            dx = dz = d = "skipped"
        row = {"family": cand["family"], "desc": cand["description"], "n": n,
               "theirs": theirs["code"].get("parameters"), "their_status": theirs["status"],
               "mine": f"[[{n},{k},{d}]]", "dx": dx, "dz": dz, "commutation_violations": comm,
               "their_seconds": round(t_theirs, 2),
               "agree": theirs["code"].get("k") == k and theirs["code"].get("d") == d}
        out["css"].append(row)
        print(row, flush=True)

for cand in q.propose_stabilizer_candidates(18):
    n = cand["n_qubits"]
    gens = cand["generators"]
    theirs = q.verify_stabilizer_code(gens, n_qubits=n, max_states=50_000_000, time_limit_seconds=600)
    if n <= 9:
        k, d = stab_params_bruteforce(gens, n)
        mine = f"[[{n},{k},{d}]]"
        agree = theirs["code"].get("k") == k and theirs["code"].get("d") == d
    else:
        mine, agree = "skipped (n>9)", None
    row = {"family": cand["family"], "n": n, "theirs": theirs["code"].get("parameters"),
           "their_status": theirs["status"], "mine": mine, "agree": agree}
    out["stabilizer"].append(row)
    print(row, flush=True)

# ---- exact ML decoder, Steane, iid X and Z with p = 0.01 ----
st = q.steane_7_1_3()
n = 7
p = 0.01


def ml_fail_css(checks, stabs, n, p):
    span = {0}
    for s in stabs:
        span |= {x ^ s for x in span}
    mass = {}
    for e in range(1 << n):
        syn = tuple(bin(e & c).count("1") & 1 for c in checks)
        rep = min(e ^ s for s in span)          # canonical coset representative
        w = bin(e).count("1")
        mass[(syn, rep)] = mass.get((syn, rep), 0.0) + p ** w * (1 - p) ** (n - w)
    tot, best = {}, {}
    for (syn, rep), m in mass.items():
        tot[syn] = tot.get(syn, 0.0) + m
        best[syn] = max(best.get(syn, 0.0), m)
    return sum(tot[s] - best[s] for s in tot)


fx = ml_fail_css(st["hz"], st["hx"], n, p)
fz = ml_fail_css(st["hx"], st["hz"], n, p)
mine = 1 - (1 - fx) * (1 - fz)
theirs = q.evaluate_css_iid_noise(st["hx"], st["hz"], n_qubits=7, p_x=p, p_z=p, max_states=128)
out["steane_ml"] = {"mine": mine, "theirs": theirs["logical_failure_probability"],
                    "closed_form_single_channel": 1 - (1 - p) ** 7 - 7 * p * (1 - p) ** 6}
print(out["steane_ml"])

# ---- exact ML decoder, five-qubit code, depolarizing p = 0.01 ----
five = q.five_qubit_perfect_code()
gens = [pauli_to_xz(g) for g in five["generators"]]
n = 5
span = {(0, 0)}
for g in gens:
    span |= {(a ^ g[0], b ^ g[1]) for a, b in span}
mass = {}
for x in range(1 << n):
    for z in range(1 << n):
        syn = tuple(sympl((x, z), g) for g in gens)
        rep = min((x ^ a, z ^ b) for a, b in span)
        w = bin(x | z).count("1")
        mass[(syn, rep)] = mass.get((syn, rep), 0.0) + (p / 3) ** w * (1 - p) ** (n - w)
tot, best = {}, {}
for (syn, rep), m in mass.items():
    tot[syn] = tot.get(syn, 0.0) + m
    best[syn] = max(best.get(syn, 0.0), m)
mine5 = sum(tot[s] - best[s] for s in tot)
theirs5 = q.evaluate_stabilizer_depolarizing_noise(five["generators"], n_qubits=5, p=p, max_states=4 ** 5)
out["five_ml"] = {"mine": mine5, "theirs": theirs5["logical_failure_probability"],
                  "closed_form": 1 - (1 - p) ** 5 - 5 * p * (1 - p) ** 4}
print(out["five_ml"])

d = q.run_qec_discovery(max_qubits=18)
out["discovery"] = {"verdict": d.get("verdict"), "unique_support": d.get("unique_support"),
                    "keys": sorted(d.keys())}
print(out["discovery"])
json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
