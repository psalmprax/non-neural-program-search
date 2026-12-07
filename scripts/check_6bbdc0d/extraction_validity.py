"""Does the committed extraction circuit measure the stabilizers it says it measures?

Heisenberg check: pull each ancilla measurement operator back through the circuit to time 0.
A valid extraction gives (check on the data) x (operators absorbed by the ancilla resets).
If the pulled-back operator hits a reset with the wrong Pauli, the outcome is random even with no noise.
"""
import sys, json
sys.path.insert(0, sys.argv[1])
import qec_x_advanced as qa, qec_x_temporal as qt


def pullback(circuit, n_total, index):
    op = circuit[index]
    q = op["qubits"][0]
    x = [0] * n_total; z = [0] * n_total
    if op["op"] == "MZ":
        z[q] = 1
    else:
        x[q] = 1
    problems = []
    for i in range(index - 1, -1, -1):
        g = circuit[i]; name = g["op"]
        if name == "CX":
            c, t = g["qubits"]
            # conjugation by CX: X_c -> X_c X_t ; Z_t -> Z_c Z_t
            x[t] ^= x[c]
            z[c] ^= z[t]
        elif name in ("R0", "R+"):
            a = g["qubits"][0]
            want = (0, 1) if name == "R0" else (1, 0)
            got = (x[a], z[a])
            if got == (0, 0):
                pass
            elif got == want:
                x[a] = z[a] = 0          # absorbed: the reset state is a +1 eigenstate
            else:
                problems.append({"at": i, "reset": name, "qubit": a, "operator_on_it": "X" if got == (1, 0) else "Y"if got == (1, 1) else "Z"})
                x[a] = z[a] = 0
        elif name in ("MZ", "MX"):
            a = g["qubits"][0]
            if (x[a], z[a]) != (0, 0):
                problems.append({"at": i, "measurement": name, "qubit": a})
    return x, z, problems


out = []
for rows, cols in ((2, 2), (2, 3), (3, 3), (3, 4), (4, 4)):
    code = qa.bacon_shor_subsystem(rows, cols)
    n = code["n_qubits"]
    ext = qt.build_subsystem_extraction_circuit(code["gauge_generators"], n_data_qubits=n, rounds=2)
    circ = ext["circuit"]; nt = ext["n_total_qubits"]
    bad = 0; total = 0; examples = []
    for i, op in enumerate(circ):
        if op["op"] in ("MZ", "MX"):
            total += 1
            x, z, problems = pullback(circ, nt, i)
            meas = ext["measurements"][op["measurement_id"]]
            check = ext["stabilizer_generators"][meas["check"]]
            data = "".join("Y" if x[d] and z[d] else "X" if x[d] else "Z" if z[d] else "I" for d in range(n))
            ok = (not problems) and data == check and not any(x[n:]) and not any(z[n:])
            if not ok:
                bad += 1
                if len(examples) < 3:
                    examples.append({"measurement": op["measurement_id"], "check": check, "pulled_back_data": data, "problems": problems[:3]})
    row = {"grid": [rows, cols], "measurements": total, "not_measuring_the_declared_check": bad,
           "cx_layers_per_round": ext["schedule"]["cx_layers_per_round"], "examples": examples}
    out.append(row)
    print(json.dumps(row))
json.dump(out, open(sys.argv[2], "w"), indent=1)
