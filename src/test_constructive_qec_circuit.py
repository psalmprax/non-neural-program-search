from __future__ import annotations

import math

import pytest

from constructive_qec_circuit import (
    audit_single_fault_tolerance,
    compile_gauge_schedule,
    verify_gauge_schedule,
)


B1 = (
    (1, 0, 1, 1, 0, 1),
    (1, 1, 0, 1, 1, 0),
    (0, 0, 0, 1, 1, 1),
    (0, 0, 0, 1, 1, 1),
    (1, 0, 1, 0, 1, 0),
    (1, 0, 1, 0, 1, 0),
    (0, 1, 1, 1, 0, 0),
    (0, 1, 1, 1, 0, 0),
    (1, 1, 0, 0, 0, 1),
    (1, 1, 0, 0, 0, 1),
)


def test_weight_two_gauge_circuit_heisenberg_and_layer_verification():
    schedule = compile_gauge_schedule(B1, rounds=2)
    assert schedule["n_data"] == 32
    assert schedule["n_ancillas"] == 26
    assert schedule["center_bits_per_round"] == 10
    assert len(schedule["x_gauge_pairs"]) == 22
    assert len(schedule["z_gauge_pairs"]) == 26
    assert schedule["gate_counts"]["cx"] == 192
    assert schedule["gate_counts"]["idle_ancilla_locations"] > 0
    assert schedule["gate_counts"]["idle_locations"] == (
        schedule["gate_counts"]["idle_data_locations"]
        + schedule["gate_counts"]["idle_ancilla_locations"]
    )
    report = verify_gauge_schedule(schedule)
    assert report["status"] == "VALID"
    assert report["measurements_checked"] == 96
    assert report["invalid_measurements"] == []
    assert report["layer_conflicts"] == []


def test_x_gauge_ancilla_target_orientation_measures_same_center():
    schedule = compile_gauge_schedule(B1, rounds=1, x_direction="data_control")
    report = verify_gauge_schedule(schedule)
    assert report["status"] == "VALID"
    assert report["measurements_checked"] == 48


def test_every_single_fault_is_accounted_and_decoder_coefficient_is_finite():
    schedule = compile_gauge_schedule(B1, rounds=2)
    report = audit_single_fault_tolerance(schedule)
    assert report["status"] == "SINGLE_FAULT_AUDITED"
    assert report["fault_event_count"] > 1000
    assert report["fault_events_by_category"]["two_qubit"] == schedule["gate_counts"]["cx"] * 15
    assert report["fault_events_by_category"]["measurement"] == schedule["gate_counts"]["measurement"]
    assert math.isfinite(report["single_fault_logical_failure_coefficient"])
    assert report["single_fault_logical_failure_coefficient"] >= 0.0
    assert report["single_fault_logical_failure_coefficient"] == pytest.approx(0.0, abs=1e-12), report
    idle_locations = schedule["gate_counts"]["idle_data_locations"] + schedule["gate_counts"]["idle_ancilla_locations"]
    assert report["fault_events_by_category"]["idle"] == 3 * idle_locations
    assert "data and ancilla idles" in report["scope"]

def test_ancilla_budget_trades_hardware_qubits_for_gauge_extraction_depth():
    schedule = compile_gauge_schedule(B1, rounds=2, ancilla_budget=4)
    assert (schedule["n_data"], schedule["n_ancillas"], schedule["n_total_qubits"]) == (32, 4, 36)
    assert schedule["cnot_layers_per_round"] == 26
    assert schedule["gate_counts"]["cx"] == 192
    assert schedule["gate_counts"]["measurement"] == 96
    assert schedule["gate_counts"]["idle_ancilla_locations"] > 0
    assert verify_gauge_schedule(schedule)["status"] == "VALID"


def test_ancilla_budget_is_validated():
    with pytest.raises(ValueError):
        compile_gauge_schedule(B1, ancilla_budget=0)
    with pytest.raises(ValueError):
        compile_gauge_schedule(B1, ancilla_budget=27)
