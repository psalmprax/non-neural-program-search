"""Circuit-limited floor for the repeated-round Bacon-Shor loop.

From the module's own detector model: group single faults by detector signature and give each
signature the best possible correction (a lookup-table decoder that knows every single fault).
What still fails is caused by the extraction circuit, not by the decoder.
"""
import sys, json
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qec_x_advanced as qa
import qec_x_temporal as qt

code = qa.bacon_shor_3x3(); n = 9; G = code["gauge_generators"]


def to_str(x, z):
    return "".join("Y" if (x >> q) & 1 and (z >> q) & 1 else "X" if (x >> q) & 1 else "Z" if (z >> q) & 1 else "I" for q in range(n))


_cache = {}


def in_gauge(x, z):
    k = (x, z)
    if k not in _cache:
        _cache[k] = qt._is_gauge_equivalent(to_str(x, z), G)
    return _cache[k]


def ideal_ok(x, z):
    okx = in_gauge(x, 0) or any(in_gauge(x ^ (1 << q), 0) for q in range(n))
    okz = in_gauge(0, z) or any(in_gauge(0, z ^ (1 << q)) for q in range(n))
    return okx and okz


out = []
for rounds in (2, 3):
    ext = qt.build_subsystem_extraction_circuit(G, n_data_qubits=n, rounds=rounds)
    p = 1e-3
    noise = qa.CircuitNoiseModel(two_qubit_depolarizing=p, measurement_flip=p, reset_error=p, idle_depolarizing=p)
    dem = qt.build_temporal_detector_error_model(ext, noise=noise)
    ev = dem["fault_events"]
    groups = {}
    for e in ev:
        groups.setdefault(e["detector_signature_mask"], []).append(e)
    res = {}
    for label, ok in (("module_scoring", lambda x, z: in_gauge(x, z)), ("ideal_final_round", ideal_ok)):
        fail_mass = 0.0; fail_events = 0
        for sig, es in groups.items():
            cands = [(0, 0)] if sig == 0 else list({qt._frame_masks(e["data_pauli"]) for e in es})
            best = None
            for cx, cz in cands:
                good = sum(e["probability"] for e in es
                           if ok(qt._frame_masks(e["data_pauli"])[0] ^ cx, qt._frame_masks(e["data_pauli"])[1] ^ cz))
                nbad = sum(1 for e in es
                           if not ok(qt._frame_masks(e["data_pauli"])[0] ^ cx, qt._frame_masks(e["data_pauli"])[1] ^ cz))
                if best is None or good > best[0]:
                    best = (good, nbad)
            fail_mass += sum(e["probability"] for e in es) - best[0]
            fail_events += best[1]
        res[label] = {"single_faults_failing": fail_events, "first_order_failure_at_p": fail_mass}
    layers = sum(ext["schedule"]["cx_layers_per_round"]) + 2 * rounds
    row = {"rounds": rounds, "p": p, "single_faults": len(ev), "distinct_signatures": len(groups),
           "layers": layers, "bare_qubit_any_pauli": 1 - (1 - p) ** layers, "best_table_decoder": res}
    out.append(row)
    print(json.dumps(row), flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1)
