import random

import pytest

from qec_x_advanced import (
    CircuitNoiseModel,
    QECXAdvancedScientificAdapter,
    analyze_finite_size_crossings,
    bacon_shor_3x3,
    decode_css_bp_osd,
    decode_graphlike_mwpm,
    estimate_hardware_resources,
    make_subsystem_candidate,
    run_finite_size_sweep,
    simulate_circuit_level_noise,
    verify_subsystem_code,
    wilson_interval,
)
from scientific_search import ScientificBudget


def test_bacon_shor_subsystem_referee_recovers_reference_parameters():
    candidate = bacon_shor_3x3()
    result = verify_subsystem_code(candidate["gauge_generators"], n_qubits=9,
                                   max_states=100_000, time_limit_seconds=10)
    assert result["status"] == "VALID"
    assert result["code"] == {"n": 9, "k": 1, "gauge_qubits": 4, "stabilizer_rank": 4,
                              "dressed_distance": 3, "bare_distance": 3}


def test_subsystem_parameters_are_invariant_to_gauge_row_order_and_redundancy():
    rows = bacon_shor_3x3()["gauge_generators"]
    original = verify_subsystem_code(rows, n_qubits=9, max_states=100_000, time_limit_seconds=10)
    changed = verify_subsystem_code(list(reversed(rows)) + [rows[0]], n_qubits=9,
                                    max_states=100_000, time_limit_seconds=10)
    assert original["status"] == changed["status"] == "VALID"
    assert original["code"] == changed["code"]


def test_subsystem_zero_logical_qubit_case_is_valid_without_distance_search():
    result = verify_subsystem_code(["X", "Z"], n_qubits=1, max_states=1, time_limit_seconds=1)
    assert result["status"] == "VALID" and result["code"]["k"] == 0
    assert result["distance"]["status"] == "NOT_APPLICABLE"


def test_subsystem_exact_distance_budget_abstains():
    result = verify_subsystem_code(bacon_shor_3x3()["gauge_generators"], n_qubits=9,
                                  max_states=1, time_limit_seconds=10)
    assert result["status"] == "UNRESOLVED"
    assert result["distance"]["status"] == "UNRESOLVED"


def test_subsystem_candidate_rejects_bad_pauli_strings():
    with pytest.raises(ValueError):
        make_subsystem_candidate(["XQ"], n_qubits=2)
    with pytest.raises(ValueError):
        make_subsystem_candidate(["XI"], n_qubits=3)


def test_clifford_pauli_frame_propagates_control_x_through_cnot():
    result = simulate_circuit_level_noise(
        [{"op": "CX", "qubits": [0, 1]}, {"op": "MZ", "qubits": [0], "measurement_id": "m0"},
         {"op": "MZ", "qubits": [1], "measurement_id": "m1"}],
        n_qubits=2, initial_paulis={0: "X"}, seed=4, detectors={"d0": ["m0", "m1"]})
    assert result["measurements"] == {"m0": 1, "m1": 1}
    assert result["detector_events"] == {"d0": 0}
    assert result["final_pauli_frame"] == "II"


def test_circuit_level_measurement_fault_and_seed_reproducibility():
    circuit = [{"op": "R0", "qubits": [0]}, {"op": "MZ", "qubits": [0], "measurement_id": "m"}]
    noise = CircuitNoiseModel(measurement_flip=1.0)
    first = simulate_circuit_level_noise(circuit, n_qubits=1, noise=noise, seed=77)
    assert first == simulate_circuit_level_noise(circuit, n_qubits=1, noise=noise, seed=77)
    assert first["measurements"]["m"] == 1
    assert first["faults"][0]["type"] == "measurement_flip"


def test_circuit_level_correlated_pauli_fault_is_explicit_and_sampled():
    result = simulate_circuit_level_noise(
        [{"op": "CORRELATED_PAULI", "qubits": [0, 1], "pauli": "XZ", "probability": 1.0},
         {"op": "MZ", "qubits": [0]}, {"op": "MX", "qubits": [1]}], n_qubits=2, seed=3)
    assert result["measurements"] == {"1": 1, "2": 1}
    assert any(fault["type"] == "correlated_pauli" for fault in result["faults"])


def test_leakage_erasure_flag_spreads_and_reset_clears_it():
    noise = CircuitNoiseModel(leakage_rate=1.0, leakage_spread_probability=1.0)
    result = simulate_circuit_level_noise(
        [{"op": "IDLE", "qubits": [0]}, {"op": "CX", "qubits": [0, 1]},
         {"op": "R0", "qubits": [0]}, {"op": "R0", "qubits": [1]}],
        n_qubits=2, noise=noise, seed=1)
    assert result["final_leaked_qubits"] == []
    assert any(fault["type"] == "leakage_spread_flag" for fault in result["faults"])


def test_circuit_noise_validates_operations_and_probability_bounds():
    with pytest.raises(ValueError):
        CircuitNoiseModel(measurement_flip=1.1)
    with pytest.raises(ValueError):
        simulate_circuit_level_noise([{"op": "T", "qubits": [0]}], n_qubits=1)


def test_bp_osd_returns_a_valid_css_component_correction():
    checks = [0b011, 0b110]
    result = decode_css_bp_osd(checks, [1, 0], n_qubits=3, p=0.1, osd_order=2)
    assert result["status"] == "DECODED"
    correction = result["correction_mask"]
    assert [((correction & row).bit_count() & 1) for row in checks] == [1, 0]


def test_bp_osd_detects_inconsistent_syndrome():
    result = decode_css_bp_osd([0b01, 0b01], [0, 1], n_qubits=1, p=0.1)
    assert result["status"] == "NO_SOLUTION"


def _row_space(rows):
    space = {0}
    for row in rows:
        space |= {value ^ row for value in space}
    return space


def _distance_three_css_codes():
    from qec_x import propose_css_candidates, steane_7_1_3
    toric = next(c for c in propose_css_candidates(18) if c["n_qubits"] == 18)
    return [("steane", steane_7_1_3()), ("toric-18", toric)]


def test_bp_osd_corrects_every_single_qubit_error_on_distance_three_codes():
    # Regression: an X error on qubit 6 of the Steane code used to be answered
    # with the weight-4 pattern {2, 4, 5, 6}, a logical error, because
    # candidates were ranked by belief-propagation beliefs alone.
    for _name, code in _distance_three_css_codes():
        n = code["n_qubits"]
        for checks, stabilizers in ((code["hz"], code["hx"]), (code["hx"], code["hz"])):
            trivial = _row_space(stabilizers)
            for qubit in range(n):
                error = 1 << qubit
                syndrome = [((error & row).bit_count() & 1) for row in checks]
                result = decode_css_bp_osd(checks, syndrome, n_qubits=n, p=0.01)
                assert result["status"] == "DECODED"
                assert result["correction_weight"] == 1
                assert (error ^ result["correction_mask"]) in trivial


def test_bp_osd_steane_qubit_six_regression():
    from qec_x import steane_7_1_3
    code = steane_7_1_3()
    result = decode_css_bp_osd(code["hz"], [1, 1, 1], n_qubits=7, p=0.01)
    assert result["correction_qubits"] == [6]
    assert result["candidate_ranking"].startswith("fewest flips")


def test_bp_osd_never_returns_more_flips_than_a_two_qubit_error_needs():
    from itertools import combinations
    for _name, code in _distance_three_css_codes():
        n, checks = code["n_qubits"], code["hz"]
        for pair in combinations(range(n), 2):
            error = (1 << pair[0]) | (1 << pair[1])
            syndrome = [((error & row).bit_count() & 1) for row in checks]
            result = decode_css_bp_osd(checks, syndrome, n_qubits=n, p=0.01)
            assert result["status"] == "DECODED"
            assert result["correction_weight"] <= 2
            mask = result["correction_mask"]
            assert [((mask & row).bit_count() & 1) for row in checks] == syndrome


def test_bp_osd_zero_syndrome_returns_no_correction():
    from qec_x import steane_7_1_3
    code = steane_7_1_3()
    result = decode_css_bp_osd(code["hz"], [0, 0, 0], n_qubits=7, p=0.01)
    assert result["status"] == "DECODED"
    assert result["correction_mask"] == 0 and result["correction_weight"] == 0


def test_graphlike_mwpm_finds_least_weight_detector_chain():
    pytest.importorskip("networkx")
    result = decode_graphlike_mwpm(
        [1, 0, 1],
        [{"u": 0, "v": 1, "weight": 1.0, "qubit_id": "q0"},
         {"u": 1, "v": 2, "weight": 1.0, "qubit_id": "q1"},
         {"u": 0, "v": None, "weight": 3.0, "qubit_id": "q2"},
         {"u": 1, "v": None, "weight": 3.0, "qubit_id": "q3"},
         {"u": 2, "v": None, "weight": 3.0, "qubit_id": "q4"}], detector_count=3)
    assert result["status"] == "DECODED"
    assert result["correction_qubits"] == ["q0", "q1"]
    assert result["matching_cost"] == 2.0


def test_wilson_interval_is_bounded_and_contains_observed_rate():
    lower, upper = wilson_interval(20, 100)
    assert 0 <= lower <= 0.2 <= upper <= 1


def test_finite_size_sweep_is_seeded_and_reports_uncertainty():
    def trial(distance, p, shot_seed):
        rng = random.Random(shot_seed)
        rate = min(0.9, p * (2.0 if distance == 3 else 1.0))
        return rng.random() < rate
    a = run_finite_size_sweep([3, 5], [0.01, 0.03], shots_per_point=80, trial=trial, seed=12)
    b = run_finite_size_sweep([3, 5], [0.01, 0.03], shots_per_point=80, trial=trial, seed=12)
    assert a == b
    assert all("wilson_95_interval" in row for row in a["rows"])


def test_finite_size_crossing_analysis_reports_monte_carlo_uncertainty():
    rows = []
    for distance, rates in ((3, [0.05, 0.20, 0.40]), (5, [0.02, 0.22, 0.50])):
        for p, rate in zip((0.01, 0.1, 0.2), rates):
            rows.append({"distance": distance, "physical_error_rate": p,
                         "failures": round(rate * 1000), "shots": 1000,
                         "logical_failure_rate": rate})
    result = analyze_finite_size_crossings({"rows": rows}, posterior_samples=200, seed=7)
    assert result["status"] == "ESTIMATED"
    pair = result["adjacent_distance_crossings"][0]
    assert pair["crossing_estimate"] is not None
    assert pair["posterior_95_interval"][0] < pair["posterior_95_interval"][1]
    assert "not proof" in result["scope"]


def test_hardware_resource_estimator_accounts_for_checks_and_connectivity():
    result = estimate_hardware_resources(2, [[0], [1]], ancilla_count=2,
                                         connectivity_edges=[[0, 2], [1, 3]],
                                         data_placement=[0, 1], ancilla_placement=[2, 3])
    assert result["status"] == "ROUTING_ESTIMATED"
    assert result["total_qubits"] == 4
    assert result["two_qubit_gate_interactions"] == 2
    assert result["routing"]["conservative_swap_estimate"] == 0


def test_hardware_resource_estimator_flags_unreachable_required_interactions():
    result = estimate_hardware_resources(2, [[0]], ancilla_count=1,
                                         connectivity_edges=[[0, 1]],
                                         data_placement=[0, 1], ancilla_placement=[2])
    assert result["status"] == "INFEASIBLE_LAYOUT"
    assert result["connectivity"]["unreachable_interactions"] == 1


def test_advanced_adapter_emits_subsystem_reference_and_keeps_replication_gate():
    adapter = QECXAdvancedScientificAdapter(max_qubits=9, max_distance_states=100_000,
                                            candidate_time_limit_seconds=5)
    budget = ScientificBudget(time_limit_seconds=30, max_candidates=100)
    proposed = list(adapter.propose({"max_qubits": 9}, budget))
    subsystem = next(candidate for candidate in proposed if candidate.payload["code_type"] == "SUBSYSTEM")
    evidence = adapter.adjudicate({"max_qubits": 9}, subsystem, budget)
    assert evidence.verdict == "VALID"
    assert adapter.stability({"max_qubits": 9}, subsystem, budget).status == "passed"
    assert adapter.forward_test({}, subsystem, budget).status == "unresolved"
