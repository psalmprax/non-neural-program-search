"""State-vector confirmation: run ONE noiseless extraction round of the committed circuit on a
code state and read the probability that each stabilizer measurement gives +1.
A valid extraction gives probability 1.0 for every check.

Usage: extraction_statevector.py SRC OUT.json   (ran against commit 6bbdc0d)"""
import sys, json
import numpy as np
sys.path.insert(0, sys.argv[1])
import qec_x_advanced as qa, qec_x_temporal as qt

def one(rows, cols):
    code = qa.bacon_shor_subsystem(rows, cols)
    n = code["n_qubits"]
    ext = qt.build_subsystem_extraction_circuit(code["gauge_generators"], n_data_qubits=n, rounds=2)
    nt = ext["n_total_qubits"]
    dim = 1 << nt
    rng = np.random.default_rng(1)


    def apply_pauli_string(state, s, offset=0):
        """Apply a Pauli string on qubits offset.. to a state vector (qubit q = bit q of the index)."""
        idx = np.arange(dim)
        out = state.copy()
        for q, ch in enumerate(s):
            q += offset
            bit = (idx >> q) & 1
            if ch == "X":
                out = out[idx ^ (1 << q)]
            elif ch == "Z":
                out = out * (1 - 2 * bit)
            elif ch == "Y":
                out = (1j * (2 * bit - 1)) * out[idx ^ (1 << q)]
        return out


    # random data state, ancillas |0>, projected onto the +1 eigenspace of every stabilizer
    psi = np.zeros(dim, dtype=complex)
    data = rng.normal(size=1 << n) + 1j * rng.normal(size=1 << n)
    psi[: 1 << n] = data
    for s in ext["stabilizer_generators"]:
        psi = (psi + apply_pauli_string(psi, s)) / 2
    psi /= np.linalg.norm(psi)
    for s in ext["stabilizer_generators"]:
        assert abs(np.vdot(psi, apply_pauli_string(psi, s)) - 1) < 1e-9

    idx = np.arange(dim)
    H1 = 1 / np.sqrt(2)
    probs = {}
    for op in ext["circuit"]:
        name, qs = op["op"], op["qubits"]
        if name == "CX":
            c, t = qs
            flip = ((idx >> c) & 1) == 1
            new = psi.copy()
            new[flip] = psi[idx[flip] ^ (1 << t)]
            psi = new
        elif name in ("R0", "R+"):
            q = qs[0]
            # ancillas start in |0>; in round 0 a reset is: (nothing) for R0, Hadamard for R+
            if name == "R+":
                a = psi[idx & ~(1 << q)]; b = psi[idx | (1 << q)]
                bit = (idx >> q) & 1
                psi = H1 * (a + (1 - 2 * bit) * b)
        elif name in ("MZ", "MX"):
            q = qs[0]
            if name == "MX":                      # rotate X basis to Z basis
                a = psi[idx & ~(1 << q)]; b = psi[idx | (1 << q)]
                bit = (idx >> q) & 1
                phi = H1 * (a + (1 - 2 * bit) * b)
            else:
                phi = psi
            p_plus = float(np.sum(np.abs(phi[((idx >> q) & 1) == 0]) ** 2))
            probs[op["measurement_id"]] = p_plus
            if op["measurement_id"].startswith("r0.") and len(probs) == len(ext["stabilizer_generators"]):
                break
    out = {"grid": [rows, cols], "probability_of_plus_one": {k: round(v, 6) for k, v in probs.items()},
           "checks": ext["stabilizer_generators"]}
    return out


results = [one(r, c) for r, c in ((2, 2), (2, 3), (3, 2), (3, 3))]
for row in results:
    print(json.dumps(row))
json.dump(results, open(sys.argv[2], "w"), indent=1)
