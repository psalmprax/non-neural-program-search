"""Independent checks of the advanced QEC layer.

1. Bacon-Shor subsystem parameters by brute force over all 4^n Paulis (n <= 9).
2. The CSS BP+OSD decoder on every weight-1 and weight-2 error of the Steane and
   [[18,2,3]] toric codes: is the residual a stabilizer (success) or a logical (failure)?
"""
import sys, json, itertools, time
import numpy as np
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qec_x as q
import qec_x_advanced as qa


def xz(s):
    x = z = 0
    for i, ch in enumerate(s):
        if ch in "XY":
            x |= 1 << i
        if ch in "ZY":
            z |= 1 << i
    return x, z


def comm(a, b):
    return ((bin(a[0] & b[1]).count("1") + bin(a[1] & b[0]).count("1")) & 1) == 0


def span(vs):
    s = {(0, 0)}
    for v in vs:
        s |= {(a ^ v[0], b ^ v[1]) for a, b in s}
    return s


def subsystem_bruteforce(gens, n):
    G = [xz(g) for g in gens]
    Gs = span(G)                                    # gauge group mod phases
    centre = {g for g in Gs if all(comm(g, h) for h in G)}
    rank_g = int(np.log2(len(Gs)))
    rank_s = int(np.log2(len(centre)))
    gauge_qubits = (rank_g - rank_s) // 2
    k = n - rank_s - gauge_qubits
    S_basis = list(centre)
    dressed = bare = None
    for x in range(1 << n):
        for z in range(1 << n):
            if not (x or z):
                continue
            w = bin(x | z).count("1")
            p = (x, z)
            # dressed logical: commutes with the centre, not in the gauge group
            if (dressed is None or w < dressed) and all(comm(p, s) for s in S_basis) and p not in Gs:
                dressed = w
            # bare logical: commutes with every gauge generator, not in the centre
            if (bare is None or w < bare) and all(comm(p, g) for g in G) and p not in centre:
                bare = w
    return {"n": n, "k": k, "gauge_qubits": gauge_qubits, "stabilizer_rank": rank_s,
            "dressed_distance": dressed, "bare_distance": bare}


out = {"bacon_shor": []}
for rows, cols in ((2, 2), (2, 3), (3, 2), (3, 3)):
    c = qa.bacon_shor_subsystem(rows, cols)
    n = c["n_qubits"]
    theirs = qa.verify_subsystem_code(c["gauge_generators"], n_qubits=n, max_states=5_000_000, time_limit_seconds=120)
    t = time.time()
    mine = subsystem_bruteforce(c["gauge_generators"], n)
    row = {"grid": [rows, cols], "theirs": theirs["code"], "their_status": theirs["status"], "mine": mine,
           "agree": all(theirs["code"].get(k) == v for k, v in mine.items()), "my_seconds": round(time.time() - t, 1)}
    out["bacon_shor"].append(row)
    print(row, flush=True)

# decoder check
def rowspace(rows):
    s = {0}
    for r in rows:
        s |= {a ^ r for a in s}
    return s


def decoder_table(name, checks, stabs, n, p=0.01, max_w=2):
    """X-type errors: detected by `checks` (Z checks), trivial if in rowspace of `stabs` (X checks)."""
    S = rowspace(stabs)
    res = {}
    for w in range(1, max_w + 1):
        ok = fail = nosol = bpconv = 0
        t = time.time()
        combos = list(itertools.combinations(range(n), w))
        for pos in combos:
            e = sum(1 << i for i in pos)
            syn = [bin(e & c).count("1") & 1 for c in checks]
            d = qa.decode_css_bp_osd(checks, syn, n_qubits=n, p=p)
            if d["status"] != "DECODED":
                nosol += 1
                continue
            bpconv += bool(d.get("bp_converged"))
            if (e ^ d["correction_mask"]) in S:
                ok += 1
            else:
                fail += 1
        res[f"weight_{w}"] = {"errors": len(combos), "corrected": ok, "logical_failure": fail, "no_solution": nosol,
                              "bp_converged": bpconv, "seconds": round(time.time() - t, 1)}
    return {"code": name, **res}


st = q.steane_7_1_3()
out["bp_osd_steane"] = decoder_table("Steane [[7,1,3]]", st["hz"], st["hx"], 7)
print(out["bp_osd_steane"], flush=True)
toric = [c for c in q.propose_css_candidates(18) if c["n_qubits"] == 18][0]
out["bp_osd_toric"] = decoder_table("toric [[18,2,3]]", toric["hz"], toric["hx"], 18)
print(out["bp_osd_toric"], flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
