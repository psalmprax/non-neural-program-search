from __future__ import annotations

import pytest

from constructive_qec_general import (
    puncture_css_subsystem,
    rotated_toric_4x4_reference,
)
from qec_candidate_circuit_eval import css_masks_to_gauge_generators
from qec_x_temporal import build_subsystem_extraction_circuit


def test_punctured_css_candidate_enters_common_temporal_extraction_pipeline():
    gx, gz, n = rotated_toric_4x4_reference()
    child = puncture_css_subsystem(gx, gz, n, qubit=0)
    generators, certificate = css_masks_to_gauge_generators(
        child["gx_rows"], child["gz_rows"], child["n"]
    )

    assert (certificate["n"], certificate["k"]) == (15, 3)
    assert (certificate["d_x"], certificate["d_z"]) == (3, 3)
    assert len(generators) == 12

    extraction = build_subsystem_extraction_circuit(
        generators, n_data_qubits=15, rounds=2
    )
    assert extraction["validity"]["status"] == "VALID"
    assert extraction["validity"]["measurements_checked"] == 24
    assert extraction["n_ancilla_qubits"] == 12
    assert extraction["logical_operators"]



def test_exact_hook_ordering_reduces_lcs_reference_maximum_hook_weight():
    gx, gz, n = rotated_toric_4x4_reference()
    child = puncture_css_subsystem(gx, gz, n, qubit=0)
    generators, _ = css_masks_to_gauge_generators(
        child["gx_rows"], child["gz_rows"], child["n"]
    )
    extraction = build_subsystem_extraction_circuit(
        generators, n_data_qubits=15, rounds=2
    )
    hook_weights = extraction["schedule"]["hook_weight_modulo_gauge"]
    assert len(hook_weights) == 12
    # The former greedy order left three weight-3 hook prefixes. Exact subset
    # DP finds deterministic orderings with maximum reduced hook weight two.
    assert max(hook_weights) <= 2



def test_single_fault_audit_explains_ambiguous_detector_signature_by_physical_fault():
    from qec_x_temporal import _single_fault_audit

    events = [
        {
            "event_index": 0, "location": 10, "event_group": "location-10",
            "fault_type": "two_qubit_depolarizing", "qubits": [3, 8],
            "pauli": "XI", "probability": 0.01, "placement": "after",
            "data_pauli": "XIIII",
        },
        {
            "event_index": 1, "location": 21, "event_group": "location-21",
            "fault_type": "idle_depolarizing", "qubits": [4],
            "pauli": "Z", "probability": 0.02, "placement": "after",
            "data_pauli": "IZIII",
        },
        {
            "event_index": 2, "location": 32, "event_group": "location-32",
            "fault_type": "measurement_flip", "qubits": [8],
            "pauli": None, "probability": 0.005, "placement": "before",
            "data_pauli": "IIIII",
        },
    ]
    merged = [
        {
            "variable_index": 0, "detector_signature_mask": 0b0101,
            "observable_mask": 0, "probability": 0.01, "member_events": [0],
        },
        {
            "variable_index": 1, "detector_signature_mask": 0b0101,
            "observable_mask": 1, "probability": 0.02, "member_events": [1],
        },
        {
            "variable_index": 2, "detector_signature_mask": 0,
            "observable_mask": 1, "probability": 0.005, "member_events": [2],
        },
    ]
    audit = _single_fault_audit(events, merged, ["d0", "d1", "d2"])

    assert audit["ambiguous_single_faults"] == 1
    assert audit["ambiguous_probability"] == pytest.approx(0.01)
    assert audit["undetected_logical_single_faults"] == 1
    assert audit["undetected_logical_probability"] == pytest.approx(0.005)
    assert audit["ambiguous_signature_groups"] == 1

    example = audit["ambiguous_examples"][0]
    assert example["detector_ids"] == ["d0", "d2"]
    assert example["preferred_logical_explanation"]["member_event_examples"][0]["fault_type"] == "idle_depolarizing"
    alternative = example["ambiguous_alternatives"][0]["member_event_examples"][0]
    assert alternative["fault_type"] == "two_qubit_depolarizing"
    assert alternative["location"] == 10
    assert alternative["qubits"] == [3, 8]
    assert alternative["pauli"] == "XI"


def test_single_fault_audit_examples_are_bounded_and_report_truncation():
    from qec_x_temporal import _single_fault_audit

    events = [
        {
            "event_index": i, "location": i, "event_group": f"location-{i}",
            "fault_type": "idle_depolarizing", "qubits": [i],
            "pauli": "X", "probability": 0.01, "placement": "after",
            "data_pauli": "I",
        }
        for i in range(5)
    ]
    merged = [
        {
            "variable_index": i, "detector_signature_mask": 1,
            "observable_mask": i, "probability": 0.01 * (i + 1),
            "member_events": [i],
        }
        for i in range(5)
    ]
    audit = _single_fault_audit(
        events, merged, ["d0"], max_signature_examples=1, max_events_per_variable=1
    )
    assert len(audit["ambiguous_examples"]) == 1
    assert audit["ambiguous_signature_groups"] == 1
    assert audit["ambiguous_single_faults"] == 4
    assert audit["ambiguous_examples_truncated"] is False



def test_staggered_flag_extraction_is_operator_verified_and_noiseless_flags_are_zero():
    from qec_x_advanced import CircuitNoiseModel, simulate_circuit_level_noise
    from qec_x_temporal import build_subsystem_extraction_circuit

    gx, gz, n = rotated_toric_4x4_reference()
    child = puncture_css_subsystem(gx, gz, n, qubit=0)
    generators, _ = css_masks_to_gauge_generators(
        child["gx_rows"], child["gz_rows"], child["n"]
    )
    extraction = build_subsystem_extraction_circuit(
        generators, n_data_qubits=15, rounds=2, flag_mode="staggered"
    )
    assert extraction["validity"]["status"] == "VALID"
    assert extraction["schedule"]["flag_mode"] == "staggered"
    assert extraction["n_flag_ancilla_qubits"] == max(
        extraction["schedule"]["check_weights"]
    ) + 1

    zero_noise = CircuitNoiseModel(
        one_qubit_depolarizing=0.0,
        two_qubit_depolarizing=0.0,
        idle_depolarizing=0.0,
        measurement_flip=0.0,
        reset_error=0.0,
    )
    sample = simulate_circuit_level_noise(
        extraction["circuit"],
        n_qubits=extraction["n_total_qubits"],
        noise=zero_noise,
        seed=20261208,
        detectors=extraction["detectors"],
    )
    flag_ids = [
        measurement_id
        for measurement_id, metadata in extraction["measurements"].items()
        if metadata["kind"] == "flag"
    ]
    assert flag_ids
    assert all(sample["measurements"][measurement_id] == 0 for measurement_id in flag_ids)
    assert all(
        sample["detector_events"][detector_id] == 0
        for detector_id in extraction["detectors"]
        if detector_id.startswith("d.flag.")
    )


def test_candidate_evaluator_runs_staggered_flag_mode_without_false_zero_noise_tolerance_claim():
    from constructive_qec_general import bacon_shor_grid
    from qec_candidate_circuit_eval import evaluate_css_candidate_circuit
    from qec_x_advanced import CircuitNoiseModel

    gx, gz, n = bacon_shor_grid(3, 3)
    result = evaluate_css_candidate_circuit(
        gx, gz, n,
        noise=CircuitNoiseModel(),
        rounds=2,
        shots=2,
        seed=19,
        decoder="BP_OSD",
        flag_mode="staggered",
    )
    assert result["status"] == "CIRCUIT_EVALUATED"
    assert result["simulation"]["flag_mode"] == "staggered"
    assert result["single_fault_status"] == "NOT_ASSESSED_NO_NONZERO_FAULT_EVENTS"
    resources = result["simulation"]["circuit_resources"]
    assert resources["data_qubits"] + resources["syndrome_ancilla_qubits"] + resources["flag_ancilla_qubits"] == resources["total_register_qubits"]


def test_candidate_evaluator_reports_fault_event_budget_as_unresolved():
    from constructive_qec_general import bacon_shor_grid
    from qec_candidate_circuit_eval import evaluate_css_candidate_circuit
    from qec_x_advanced import CircuitNoiseModel

    gx, gz, n = bacon_shor_grid(3, 3)
    result = evaluate_css_candidate_circuit(
        gx, gz, n,
        noise=CircuitNoiseModel(
            one_qubit_depolarizing=1e-3,
            two_qubit_depolarizing=1e-3,
            idle_depolarizing=1e-3,
            measurement_flip=1e-3,
            reset_error=1e-3,
        ),
        rounds=2,
        shots=2,
        seed=23,
        decoder="BP_OSD",
        max_fault_events=1,
    )
    assert result["status"] == "UNRESOLVED"
    dem = result["simulation"]["detector_error_model"]
    assert dem["status"] == "UNRESOLVED"
    assert dem["fault_event_count"] > 1
    assert "exceeds cap" in result["reason"]



def test_candidate_evaluator_supports_noisy_terminal_stabilizer_round():
    from constructive_qec_general import bacon_shor_grid
    from qec_candidate_circuit_eval import evaluate_css_candidate_circuit
    from qec_x_advanced import CircuitNoiseModel

    gx, gz, n = bacon_shor_grid(3, 3)
    result = evaluate_css_candidate_circuit(
        gx, gz, n,
        noise=CircuitNoiseModel(measurement_flip=1e-4),
        rounds=2,
        shots=3,
        seed=29,
        decoder="BP_OSD",
        final_readout_mode="noisy_stabilizer_round",
    )
    assert result["status"] == "CIRCUIT_EVALUATED"
    assert result["simulation"]["final_readout_mode"] == "noisy_stabilizer_round"
    assert result["simulation"]["code"]["syndrome_rounds_total"] == 3
    assert "no ideal final check is used" in result["simulation"]["scoring"]

