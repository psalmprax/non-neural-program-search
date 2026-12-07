"""Cross-check of the repaired loop's scoring rule on sampled shots.

Usage: after_scoring_crosscheck.py SRC OUT.json

The module scores a shot by comparing predicted and actual logical observables. Here the same
shots are scored the long way: the data Paulis of the decoded fault variables are multiplied
onto the final data error, and the shot fails when the product is not in the gauge group.
The two must agree on every shot, and the product must commute with every stabilizer.
"""
import sys, json
sys.path.insert(0, sys.argv[1])
import qec_x_advanced as qa
import qec_x_temporal as qt

code = qa.bacon_shor_3x3(); n = 9; G = code["gauge_generators"]
out = []
for p, shots in ((2e-3, 3000), (5e-3, 3000)):
    noise = qa.CircuitNoiseModel(two_qubit_depolarizing=p, measurement_flip=p, reset_error=p, idle_depolarizing=p)
    ext = qt.build_subsystem_extraction_circuit(G, n_data_qubits=n, rounds=2)
    dem = qt.build_temporal_detector_error_model(ext, noise=noise)
    merged, events = dem["merged_faults"], dem["fault_events"]
    logical_masks = [qt._parse_pauli_string(row, n) for row in ext["logical_operators"]]
    checks = [qt._parse_pauli_string(row, n) for row in ext["stabilizer_generators"]]
    cache = {}
    agree = fail_obs = fail_gauge = commute_violations = multi = 0
    for shot in range(shots):
        seed = (20261207 + 0x9E3779B9 * (shot + 1)) & 0xFFFFFFFF
        sampled = qa.simulate_circuit_level_noise(ext["circuit"], n_qubits=ext["n_total_qubits"], noise=noise,
                                                  seed=seed, detectors=ext["detectors"])
        multi += len(sampled["faults"]) >= 2
        bits = qt._all_detector_bits(ext, sampled)
        key = tuple(bits)
        if key not in cache:
            cache[key] = qt.decode_temporal_detector_bp_osd(dem["merged_detector_matrix"], bits, dem["merged_fault_probabilities"])
        decoded = cache[key]
        assert decoded["status"] == "DECODED"
        frame = sampled["final_pauli_frame"][:n]
        actual = qt._observable_mask(frame, logical_masks)
        predicted = 0
        x, z = qt._frame_masks(frame)
        for v in decoded["correction_event_indices"]:
            predicted ^= merged[v]["observable_mask"]
            ex, ez = qt._frame_masks(events[merged[v]["member_events"][0]]["data_pauli"])
            x ^= ex; z ^= ez
        residual = qa._operator_string(x, z, n)
        by_observables = predicted != actual
        by_gauge = not qt._is_gauge_equivalent(residual, G)
        commute_violations += any(qt._symplectic_product((x, z), c) for c in checks)
        agree += by_observables == by_gauge
        fail_obs += by_observables; fail_gauge += by_gauge
    row = {"p": p, "shots": shots, "shots_with_two_or_more_faults": multi, "failures_by_observables": fail_obs,
           "failures_by_gauge_membership": fail_gauge, "shots_where_the_two_rules_agree": agree,
           "residuals_not_commuting_with_a_stabilizer": commute_violations}
    out.append(row); print(json.dumps(row), flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1)
