"""The repaired CSS BP+OSD decoder on every error of weight 1 and 2 of every proposed CSS code.

Usage: after_css_decoder.py SRC OUT.json

For each code and each error type: how many errors are corrected, how many end in a logical
error, and how many corrections are heavier than the error that caused the syndrome.
"""
import sys, json, itertools
sys.path.insert(0, sys.argv[1])
import qec_x as q
import qec_x_advanced as qa


def rowspace(rows):
    space = {0}
    for row in rows:
        space |= {value ^ row for value in space}
    return space


out = []
for code in q.propose_css_candidates(24):
    n = code["n_qubits"]
    proof = q.verify_css_code(code["hx"], code["hz"], n_qubits=n, max_states=50_000_000, time_limit_seconds=600)
    for label, checks, stabilizers in (("X errors", code["hz"], code["hx"]), ("Z errors", code["hx"], code["hz"])):
        trivial = rowspace(stabilizers)
        row = {"code": code["description"], "parameters": proof["code"]["parameters"], "errors": label}
        for weight in (1, 2):
            corrected = failed = heavier = 0
            for positions in itertools.combinations(range(n), weight):
                error = sum(1 << i for i in positions)
                syndrome = [bin(error & check).count("1") & 1 for check in checks]
                decoded = qa.decode_css_bp_osd(checks, syndrome, n_qubits=n, p=0.01)
                assert decoded["status"] == "DECODED"
                heavier += decoded["correction_weight"] > weight
                if (error ^ decoded["correction_mask"]) in trivial:
                    corrected += 1
                else:
                    failed += 1
            row[f"weight_{weight}"] = {"corrected": corrected, "logical_error": failed, "correction_heavier_than_error": heavier}
        out.append(row)
        print(json.dumps(row))
json.dump(out, open(sys.argv[2], "w"), indent=1)
