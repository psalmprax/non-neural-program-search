"""The repeated-round loop after the repair (qec_x_temporal 0.2.0), 3x3 Bacon-Shor.

Usage: after_temporal.py SRC OUT.json

1. Single-fault audit and exact maximum-likelihood failure probability over a grid of
   fault rates, against one bare qubit idling for the same number of layers.
2. The fault rate at which the encoded qubit and the bare qubit fail equally often.
3. Monte Carlo with the module's sampler: exact-table decoder and BP+OSD on the same shots.
4. BP+OSD against the exact table on every single merged fault and every pair.
"""
import sys, json, time, itertools
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qec_x_advanced as qa
import qec_x_temporal as qt

code = qa.bacon_shor_3x3()
n = 9
G = code["gauge_generators"]
out = {"validator": qt.TEMPORAL_VALIDATOR_VERSION, "grid": [], "break_even": [], "monte_carlo": [], "bp_osd_vs_table": {}}


def noise_at(p):
    return qa.CircuitNoiseModel(two_qubit_depolarizing=p, measurement_flip=p, reset_error=p, idle_depolarizing=p)


def exact(ext, p):
    dem = qt.build_temporal_detector_error_model(ext, noise=noise_at(p))
    table = qt.exact_ml_decoder_table(dem)
    return dem, table


for rounds in (2, 3):
    ext = qt.build_subsystem_extraction_circuit(G, n_data_qubits=n, rounds=rounds)
    layers = ext["schedule"]["layers_total"]
    previous = None
    for p in (2e-3, 1e-3, 5e-4, 2.5e-4, 1.25e-4):
        dem, table = exact(ext, p)
        audit = dem["single_fault_audit"]
        row = {"rounds": rounds, "p": p, "single_faults": dem["fault_event_count"], "merged_variables": dem["merged_fault_count"],
               "detectors": dem["detector_count"], "layers": layers,
               "undetected_logical_single_faults": audit["undetected_logical_single_faults"],
               "ambiguous_single_faults": audit["ambiguous_single_faults"],
               "exact_ml_failure": table["logical_failure_probability"],
               "bare_qubit": 1 - (1 - p) ** layers,
               "ratio_to_previous_rate": None if previous is None else previous / table["logical_failure_probability"]}
        previous = table["logical_failure_probability"]
        out["grid"].append(row)
        print(json.dumps(row), flush=True)
    # break-even by bisection on the exact table
    lo, hi = 1e-3, 5e-2
    for _ in range(18):
        mid = (lo * hi) ** 0.5
        _dem, table = exact(ext, mid)
        if table["logical_failure_probability"] < 1 - (1 - mid) ** layers:
            lo = mid
        else:
            hi = mid
    out["break_even"].append({"rounds": rounds, "fault_rate_between": [lo, hi]})
    print(json.dumps(out["break_even"][-1]), flush=True)

for p in (1e-3, 5e-4):
    for decoder in ("ML", "BP_OSD"):
        t = time.time()
        r = qt.run_subsystem_circuit_monte_carlo(code, rounds=2, shots=20000, noise=noise_at(p), seed=20261207, decoder=decoder)
        row = {"p": p, "rounds": 2, "decoder": decoder, "shots": r["shots"], "failures": r["logical_failures"],
               "rate": r["logical_failure_rate"], "wilson_95": r["wilson_95_interval"],
               "exact_table": (r.get("exact_table") or {}).get("logical_failure_probability"),
               "bare_qubit": r["unencoded_idle_reference"]["failure_probability"],
               "decoder_no_solution": r["decoder_no_solution"], "distinct_syndromes_decoded": r["decoder_cache_entries"],
               "seconds": round(time.time() - t, 1)}
        out["monte_carlo"].append(row)
        print(json.dumps(row), flush=True)

# BP+OSD against the exact table, rounds 2, p = 1e-3
ext = qt.build_subsystem_extraction_circuit(G, n_data_qubits=n, rounds=2)
dem, table = exact(ext, 1e-3)
best = table["observable_for_detector_record"]
M, rows, probs, D = dem["merged_faults"], dem["merged_detector_matrix"], dem["merged_fault_probabilities"], dem["detector_count"]
cache = {}


def bp(sig):
    if sig not in cache:
        d = qt.decode_temporal_detector_bp_osd(rows, [(sig >> i) & 1 for i in range(D)], probs)
        o = 0
        for v in d.get("correction_event_indices", []):
            o ^= M[v]["observable_mask"]
        cache[sig] = o if d["status"] == "DECODED" else None
    return cache[sig]


single = [v for v in M if v["detector_signature_mask"]]
res = {"single_variables": len(single),
       "bp_osd_right": sum(bp(v["detector_signature_mask"]) == v["observable_mask"] for v in single),
       "table_right": sum(int(best[v["detector_signature_mask"]]) == v["observable_mask"] for v in single)}
pairs = same = bp_right = ml_right = 0
w_all = w_bp = w_ml = 0.0
for a, b in itertools.combinations(range(len(M)), 2):
    sig = M[a]["detector_signature_mask"] ^ M[b]["detector_signature_mask"]
    obs = M[a]["observable_mask"] ^ M[b]["observable_mask"]
    w = probs[a] * probs[b]
    pairs += 1; w_all += w
    ob, om = bp(sig), int(best[sig])
    same += ob == om
    if ob == obs:
        bp_right += 1; w_bp += w
    if om == obs:
        ml_right += 1; w_ml += w
res.update({"pairs": pairs, "same_decision": same, "pairs_right_bp_osd": bp_right, "pairs_right_table": ml_right,
            "probability_weighted_share_right_bp_osd": w_bp / w_all, "probability_weighted_share_right_table": w_ml / w_all})
out["bp_osd_vs_table"] = res
print(json.dumps(res), flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1)
