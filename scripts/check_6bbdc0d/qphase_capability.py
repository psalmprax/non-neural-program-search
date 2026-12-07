"""How far do the three QPhase synthesizers get? Random 3-qubit targets of growing length.

For each target: status, output size, and an independent numpy check of every 'proved' output.
Baselines: (a) a trivial peephole written here (cancel adjacent inverse pairs after commuting
gates on disjoint wires past each other), (b) the true minimum gate count from an exhaustive
breadth-first search over all 3-qubit X/CX/T/Tdg circuits up to depth 5 (written here).
"""
import sys, json, random, time
import numpy as np
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qphase_n as qn
import qphase_n_search as qs
import qphase_n_ensemble as qe
import qphase_superopt as q3

N = 3
W = np.exp(1j * np.pi / 4)
GATES = [("x", (q,)) for q in range(N)] + [("cx", (c, t)) for c in range(N) for t in range(N) if c != t] \
    + [("t", (q,)) for q in range(N)] + [("tdg", (q,)) for q in range(N)]


def unitary(ops, n=N):
    dim = 1 << n
    U = np.eye(dim, dtype=complex)
    for name, t in qn.normalize_operations(ops):
        G = np.zeros((dim, dim), dtype=complex)
        for x in range(dim):
            if name == "x":
                G[x ^ (1 << t[0]), x] = 1
            elif name == "cx":
                G[(x ^ (1 << t[1])) if (x >> t[0]) & 1 else x, x] = 1
            elif name == "t":
                G[x, x] = W if (x >> t[0]) & 1 else 1
            else:
                G[x, x] = np.conj(W) if (x >> t[0]) & 1 else 1
        U = G @ U
    return U


def sig_of(ops):
    """(image, phase) of each of the 8 basis states: an exact fingerprint of the unitary."""
    out = []
    for x in range(8):
        s = qn.apply_sequence(qn.encode_state(x, 0, n_qubits=N), ops, n_qubits=N)
        out.append(s)
    return tuple(out)


def apply_gate_sig(sig, g):
    return tuple(qn.apply_gate(s, g, n_qubits=N) for s in sig)


# exhaustive BFS: minimum gate count for every unitary reachable in <= DEPTH gates
DEPTH = int(sys.argv[3]) if len(sys.argv) > 3 else 5
t0 = time.time()
start = sig_of([])
best = {start: 0}
frontier = [start]
for d in range(1, DEPTH + 1):
    nxt = []
    for s in frontier:
        for g in GATES:
            u = apply_gate_sig(s, g)
            if u not in best:
                best[u] = d
                nxt.append(u)
    frontier = nxt
    print(f"depth {d}: {len(nxt)} new unitaries, {len(best)} total, {time.time()-t0:.1f}s", flush=True)


def inv(g):
    return ("tdg" if g[0] == "t" else "t" if g[0] == "tdg" else g[0], g[1])


def commute_disjoint(a, b):
    return not (set(a[1]) & set(b[1]))


def peephole(ops):
    ops = [(n, tuple(t)) for n, t in ops]
    changed = True
    while changed:
        changed = False
        for i in range(len(ops)):
            j = i + 1
            while j < len(ops):
                if ops[j] == inv(ops[i]):
                    del ops[j]; del ops[i]
                    changed = True
                    break
                if not commute_disjoint(ops[i], ops[j]):
                    break
                j += 1
            if changed:
                break
    return ops


def gl(d):
    ops = d.get("operations") if isinstance(d, dict) else d.operations
    out = []
    for o in ops:
        out.append((o["name"], tuple(o["targets"])) if isinstance(o, dict) else (o[0], tuple(o[1])))
    return out


rng = random.Random(7)
rows = []
TL = 5.0
for L in (2, 4, 6, 8, 12, 20, 40):
    for rep in range(6):
        tgt = list(qn.random_circuit(N, L, seed=rng.randrange(10**9)))
        opt = best.get(sig_of(tgt))
        row = {"L": L, "optimal_if_le_%d" % DEPTH: opt, "peephole": len(peephole(tgt))}
        U = unitary(tgt)
        # 1. fixed 3-qubit engine (xe.c) + CEGIS
        t = time.time()
        try:
            r = q3.synthesize(tgt, time_limit=TL)
            st, ops = r.status, gl(r)
        except Exception as e:
            st, ops = "error:" + type(e).__name__, []
        row["xe"] = {"status": st, "gates": len(ops) if st == "proved" else None, "s": round(time.time() - t, 2),
                     "numpy_equal": bool(np.allclose(unitary(ops), U)) if st == "proved" else None}
        # 2. variable-width bidirectional BFS + CEGIS
        t = time.time()
        r = qs.synthesize(tgt, n_qubits=N, time_limit=TL)
        st = r["status"]; ops = gl(r) if st == "proved" else []
        row["bfs"] = {"status": st, "gates": len(ops) if st == "proved" else None, "s": round(time.time() - t, 2),
                      "numpy_equal": bool(np.allclose(unitary(ops), U)) if st == "proved" else None}
        # 3. ensemble
        t = time.time()
        r = qe.synthesize_ensemble(tgt, n_qubits=N, time_limit=TL, objective="gate_count")
        st = r["status"]; ops = gl(r) if st == "proved" else []
        row["ens"] = {"status": st, "gates": len(ops) if st == "proved" else None, "s": round(time.time() - t, 2),
                      "numpy_equal": bool(np.allclose(unitary(ops), U)) if st == "proved" else None,
                      "winner": (r.get("winner") or {}).get("proposer") if isinstance(r.get("winner"), dict) else r.get("winning_proposer")}
        rows.append(row)
        print(json.dumps(row), flush=True)

# 61-qubit entry point
tgt61 = [("cx", (0, 60)), ("t", (60,)), ("cx", (0, 60)), ("x", (30,)), ("x", (30,)), ("t", (5,)), ("tdg", (5,)), ("cx", (10, 20))]
t = time.time()
r61 = qe.synthesize_ensemble(tgt61, n_qubits=61, time_limit=20)
r62 = qe.synthesize_ensemble(tgt61, n_qubits=62, time_limit=20)
wide = {"n61": {"status": r61["status"], "gates_in": len(tgt61), "gates_out": len(r61.get("operations", [])),
                "seconds": round(time.time() - t, 2), "optimality": r61.get("optimality")},
        "n62_status": r62["status"]}
print(json.dumps(wide, default=str))
json.dump({"rows": rows, "wide": wide, "bfs_depth": DEPTH, "distinct_unitaries": len(best)}, open(sys.argv[2], "w"), indent=1, default=str)
