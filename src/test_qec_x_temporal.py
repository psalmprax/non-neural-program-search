import pytest

from qec_x_advanced import CircuitNoiseModel, bacon_shor_3x3, bacon_shor_subsystem
from qec_x_temporal import (
    QECXTemporalScientificAdapter,
    build_subsystem_extraction_circuit,
    build_temporal_detector_error_model,
    decode_temporal_detector_bp_osd,
    run_frozen_subsystem_comparison,
    run_subsystem_circuit_monte_carlo,
    subsystem_case_manifest_digest,
    subsystem_center_generators,
)
from scientific_search import ScientificBudget, ScientificCandidate


def test_bacon_shor_centre_compiles_to_four_css_checks():
    candidate = bacon_shor_3x3()
    checks = subsystem_center_generators(candidate["gauge_generators"], n_qubits=9)
    assert len(checks) == 4
    assert all(len(check) == 9 and len(set(check) - {"I"}) in (1,) for check in checks)
    assert all(sum(symbol != "I" for symbol in check) == 6 for check in checks)


def test_repeated_extraction_circuit_has_time_resolved_detectors_and_explicit_locations():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=3
    )
    assert extraction["n_ancilla_qubits"] == 4
    assert len(extraction["measurements"]) == 12
    assert len(extraction["detectors"]) == 12
    assert sum(operation["op"] in ("MZ", "MX") for operation in extraction["circuit"]) == 12
    assert any(operation["op"] == "IDLE" for operation in extraction["circuit"])
    assert all(operation["op"] in {"H", "S", "CX", "IDLE", "R0", "R+", "MZ", "MX", "CORRELATED_PAULI"}
               for operation in extraction["circuit"])


def test_repeated_extraction_detects_a_data_x_error_in_z_checks():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    from qec_x_advanced import simulate_circuit_level_noise
    sampled = simulate_circuit_level_noise(
        extraction["circuit"], n_qubits=extraction["n_total_qubits"],
        noise=CircuitNoiseModel(), seed=10, initial_paulis={0: "X"},
        detectors=extraction["detectors"],
    )
    assert any(sampled["detector_events"].values())


def test_temporal_dem_fault_injection_builds_spacetime_signatures():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction, noise=CircuitNoiseModel(measurement_flip=0.01)
    )
    assert dem["status"] == "BUILT"
    assert dem["detector_count"] == 8
    assert dem["fault_event_count"] == 8
    assert all(len(event["detector_signature"]) == 8 for event in dem["fault_events"])
    assert any(sum(event["detector_signature"]) == 2 for event in dem["fault_events"])


def test_temporal_dem_abstains_when_leakage_requires_a_decoder_not_yet_supported():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction, noise=CircuitNoiseModel(leakage_rate=0.01)
    )
    assert dem["status"] == "UNRESOLVED"
    assert "leakage" in dem["reason"]


def test_temporal_bp_osd_decodes_heterogeneous_fault_priors():
    # The first variable flips both detectors; the second explains detector 0 only.
    matrix = [0b11, 0b01]
    decoded = decode_temporal_detector_bp_osd(
        matrix, [1, 1], [0.01, 0.2], osd_order=2
    )
    assert decoded["status"] == "DECODED"
    mask = decoded["correction_mask"]
    assert [((mask & row).bit_count() & 1) for row in matrix] == [1, 1]


def test_temporal_bp_osd_abstains_on_inconsistent_detector_record():
    decoded = decode_temporal_detector_bp_osd([0b01, 0b01], [0, 1], [0.1])
    assert decoded["status"] == "NO_SOLUTION"


def test_repeated_round_circuit_monte_carlo_runs_and_reports_uncertainty():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=5,
        noise=CircuitNoiseModel(measurement_flip=0.01),
        seed=123, decoder="BP_OSD", osd_order=1, osd_window=8,
    )
    assert result["status"] == "COMPLETED"
    assert result["shots"] == 5
    assert 0 <= result["logical_failure_rate"] <= 1
    assert result["wilson_95_interval"][0] <= result["logical_failure_rate"]
    assert result["wilson_95_interval"][1] >= result["logical_failure_rate"]


def test_subsystem_circuit_loop_refuses_to_score_undecoded_leakage():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=2,
        noise=CircuitNoiseModel(leakage_rate=0.001), seed=3,
    )
    assert result["status"] == "UNRESOLVED"
    assert "leakage" in result["reason"]


def test_frozen_subsystem_manifest_detects_configuration_change():
    candidate = bacon_shor_3x3()
    noise = CircuitNoiseModel(measurement_flip=0.01)
    digest = subsystem_case_manifest_digest(
        candidate, candidate, case_id="bacon-shor-control",
        baseline_reference="frozen-reference-v1", rounds=2, shots=3,
        noise=noise, decoder="BP_OSD", seed=9,
    )
    assert len(digest) == 64
    result = run_frozen_subsystem_comparison(
        candidate, candidate, case_id="bacon-shor-control",
        baseline_reference="frozen-reference-v1", rounds=2, shots=3,
        noise=noise, decoder="BP_OSD", seed=9,
        frozen_manifest_sha256="0" * 64,
    )
    assert result["status"] == "UNRESOLVED"
    assert result["computed_manifest_sha256"] == digest


def test_frozen_subsystem_comparison_refuses_false_size_match():
    candidate = bacon_shor_3x3()
    other = bacon_shor_subsystem(2, 3)
    noise = CircuitNoiseModel()
    digest = subsystem_case_manifest_digest(
        candidate, other, case_id="size-mismatch",
        baseline_reference="frozen-ref", rounds=2, shots=2,
        noise=noise, decoder="BP_OSD", seed=4,
    )
    result = run_frozen_subsystem_comparison(
        candidate, other, case_id="size-mismatch",
        baseline_reference="frozen-ref", rounds=2, shots=2,
        noise=noise, decoder="BP_OSD", seed=4,
        frozen_manifest_sha256=digest,
    )
    assert result["status"] == "UNRESOLVED"


def test_temporal_adapter_keeps_forward_gate_unresolved_without_frozen_case():
    candidate = bacon_shor_3x3()
    adapter = QECXTemporalScientificAdapter(max_qubits=9)
    scientific_candidate = ScientificCandidate(
        candidate_id=f"subsystem-{candidate['candidate_id']}",
        payload={"code_type": "SUBSYSTEM", "candidate": candidate},
        proposer="test",
    )
    evidence = adapter.forward_test(
        {}, scientific_candidate, ScientificBudget(time_limit_seconds=10, max_candidates=5)
    )
    assert evidence.stage == "forward_test"
    assert evidence.status == "unresolved"



def test_temporal_dem_expands_two_qubit_depolarizing_faults_at_every_cnot():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction, noise=CircuitNoiseModel(two_qubit_depolarizing=0.001)
    )
    cnot_count = sum(operation["op"] == "CX" for operation in extraction["circuit"])
    assert dem["status"] == "BUILT"
    assert dem["fault_event_count"] == cnot_count * 15
    assert all(event["event_group"].startswith("location-") for event in dem["fault_events"])
    assert any(event["data_pauli"] != "I" * 9 for event in dem["fault_events"])


def test_temporal_loop_maps_and_decodes_deterministic_measurement_faults():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=2,
        noise=CircuitNoiseModel(measurement_flip=1.0),
        seed=17, decoder="BP_OSD", osd_order=1, osd_window=8,
    )
    assert result["status"] == "COMPLETED"
    assert result["sampled_fault_events"] == 16
    assert result["logical_failures"] == 0
