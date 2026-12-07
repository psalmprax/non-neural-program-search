"""Independent unitary cross-check of the QPhase-N referee and synthesizers.

The referee says two X/CX/T/Tdg circuits are equal when a Z3 miter over a packed
(basis, phase) word is UNSAT. Here the same circuits are multiplied out as 2^n x 2^n
complex matrices with numpy and compared exactly (global phase included).
"""
import sys, json, random, time, itertools
import numpy as np
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qphase_n as qn

W = np.exp(1j * np.pi / 4)


def unitary(ops, n):
    dim = 1 << n
    U = np.eye(dim, dtype=complex)
    for name, t in qn.normalize_operations(ops):
        G = np.zeros((dim, dim), dtype=complex)
        for x in range(dim):
            if name == "x":
                G[x ^ (1 << t[0]), x] = 1
            elif name == "cx":
                y = x ^ (1 << t[1]) if (x >> t[0]) & 1 else x
                G[y, x] = 1
            elif name == "t":
                G[x, x] = W if (x >> t[0]) & 1 else 1
            else:
                G[x, x] = np.conj(W) if (x >> t[0]) & 1 else 1
        U = G @ U
    return U


def same(a, b, n):
    return bool(np.allclose(unitary(a, n), unitary(b, n), atol=1e-9))


def same_up_to_phase(a, b, n):
    A, B = unitary(a, n), unitary(b, n)
    M = A.conj().T @ B
    return bool(np.allclose(M, M[0, 0] * np.eye(M.shape[0]), atol=1e-9) and abs(abs(M[0, 0]) - 1) < 1e-9)


rng = random.Random(20261207)
res = {"pairs": 0, "agree": 0, "equal_pairs": 0, "disagreements": [], "unresolved": 0,
       "equal_up_to_global_phase_but_called_different": 0}


def rewrite(ops, n, k):
    """k random semantics-preserving edits (independent of the repository's rewriter)."""
    ops = list(ops)
    for _ in range(k):
        choice = rng.randrange(4)
        pos = rng.randrange(len(ops) + 1)
        if choice == 0:      # insert T, Tdg pair
            q = rng.randrange(n)
            ops[pos:pos] = [("t", (q,)), ("tdg", (q,))]
        elif choice == 1:    # insert CX CX
            c = rng.randrange(n); t = rng.choice([q for q in range(n) if q != c])
            ops[pos:pos] = [("cx", (c, t)), ("cx", (c, t))]
        elif choice == 2:    # eight T's
            q = rng.randrange(n)
            ops[pos:pos] = [("t", (q,))] * 8
        else:                # X T X  ==  global phase * Tdg  -> NOT equal; use X X instead
            q = rng.randrange(n)
            ops[pos:pos] = [("x", (q,)), ("x", (q,))]
    return ops


def mutate(ops, n):
    ops = list(ops)
    pos = rng.randrange(len(ops))
    kind = rng.randrange(3)
    if kind == 0:
        del ops[pos]
    elif kind == 1:
        ops.insert(pos, ("t", (rng.randrange(n),)))
    else:
        name, t = ops[pos]
        ops[pos] = ("tdg" if name == "t" else "t" if name == "tdg" else "x", (t[0],))
    return ops


t0 = time.time()
for trial in range(600):
    n = rng.randrange(2, 7)
    depth = rng.randrange(1, 25)
    a = list(qn.random_circuit(n, depth, seed=rng.randrange(10**9)))
    mode = trial % 3
    if mode == 0:
        b = rewrite(a, n, rng.randrange(1, 5))
    elif mode == 1:
        b = mutate(a, n) if a else a
    else:
        b = list(qn.random_circuit(n, depth, seed=rng.randrange(10**9)))
    truth = same(a, b, n)
    v = qn.verify_equivalence(a, b, n_qubits=n, timeout_ms=20000)["status"]
    res["pairs"] += 1
    res["equal_pairs"] += truth
    if v == "unresolved":
        res["unresolved"] += 1
    elif (v == "equivalent") == truth:
        res["agree"] += 1
    else:
        res["disagreements"].append({"n": n, "a": a, "b": b, "truth": truth, "verdict": v})
    if not truth and same_up_to_phase(a, b, n):
        res["equal_up_to_global_phase_but_called_different"] += 1
res["seconds_random_pairs"] = round(time.time() - t0, 1)

# Known non-trivial identities.
ident = {}
# controlled-S: T_x T_y Tdg_{x xor y}  (phase 2xy)  vs the same built the other way round
cs1 = [("t", (0,)), ("t", (1,)), ("cx", (0, 1)), ("tdg", (1,)), ("cx", (0, 1))]
cs2 = [("t", (1,)), ("t", (0,)), ("cx", (1, 0)), ("tdg", (0,)), ("cx", (1, 0))]
ident["controlled_S_two_forms"] = {"unitary_equal": same(cs1, cs2, 2),
                                   "referee": qn.verify_equivalence(cs1, cs2, n_qubits=2)["status"]}
# X T X = e^{i pi/4} Tdg : equal only up to global phase
a, b = [("x", (0,)), ("t", (0,)), ("x", (0,))], [("tdg", (0,))]
ident["XTX_vs_Tdg"] = {"unitary_equal": same(a, b, 1), "equal_up_to_global_phase": same_up_to_phase(a, b, 1),
                       "referee": qn.verify_equivalence(a, b, n_qubits=1)["status"]}


def parity_gadget(mask, n, gate):
    """Apply gate (t/tdg) to the parity of the qubits in mask, computed onto its lowest qubit and undone."""
    qs = [q for q in range(n) if (mask >> q) & 1]
    tgt = qs[0]
    ops = [("cx", (q, tgt)) for q in qs[1:]]
    ops.append((gate, (tgt,)))
    ops += [("cx", (q, tgt)) for q in reversed(qs[1:])]
    return ops


# 4-variable identity: sum over nonempty S of (-1)^{|S|+1} * parity(S) = 8*x0x1x2x3 = 0 mod 8
n = 4
big = []
for mask in range(1, 16):
    k = bin(mask).count("1")
    big += parity_gadget(mask, n, "t" if k % 2 == 1 else "tdg")
ident["fifteen_gadget_identity_vs_empty"] = {"gates": len(big), "unitary_equal": same(big, [], n),
                                             "referee": qn.verify_equivalence(big, [], n_qubits=n)["status"]}
# 3-variable version is CCZ (not identity): must be called different from empty
n = 3
ccz = []
for mask in range(1, 8):
    k = bin(mask).count("1")
    ccz += parity_gadget(mask, n, "t" if k % 2 == 1 else "tdg")
ident["seven_gadget_CCZ_vs_empty"] = {"gates": len(ccz), "unitary_equal": same(ccz, [], n),
                                      "referee": qn.verify_equivalence(ccz, [], n_qubits=n)["status"]}
res["identities"] = ident
print(json.dumps({k: v for k, v in res.items() if k != "disagreements"}, indent=1))
print("disagreements:", len(res["disagreements"]))
json.dump(res, open(sys.argv[2], "w"), indent=1, default=str)
