import pytest

from qec_x_categorical import exact_categorical_ml_decoder_table


def _dem(events, *, detectors=1, observables=None):
    return {
        "status": "BUILT",
        "detector_count": detectors,
        "observables": ["L0"] if observables is None else observables,
        "fault_events": events,
    }


def _event(group, detector, observable, probability):
    return {
        "event_group": group,
        "detector_signature_mask": detector,
        "observable_mask": observable,
        "probability": probability,
    }


def test_one_location_alternatives_are_exclusive_not_independent():
    # Two alternatives from one location produce the same detector but
    # different logical effects. The no-detection probability is 0.7,
    # unlike the independent-marginal XOR result of 0.74.
    dem = _dem([
        _event("location-0", 1, 0, 0.2),
        _event("location-0", 1, 1, 0.1),
    ])
    result = exact_categorical_ml_decoder_table(dem)
    assert result["status"] == "BUILT"
    assert result["location_groups"] == 1
    assert result["logical_failure_probability"] == pytest.approx(0.1)
    assert result["probability_of_no_detection"] == pytest.approx(0.7)
    assert result["normalization"] == pytest.approx(1.0)


def test_different_locations_are_independent_and_xor_convolved():
    dem = _dem([
        _event("location-0", 1, 0, 0.1),
        _event("location-1", 1, 1, 0.2),
    ])
    result = exact_categorical_ml_decoder_table(dem)
    assert result["location_groups"] == 2
    assert result["logical_failure_probability"] == pytest.approx(0.1)
    assert result["probability_of_no_detection"] == pytest.approx(0.74)
    assert result["normalization_error"] < 1e-12


def test_identical_outcomes_within_one_location_are_aggregated():
    dem = _dem([
        _event("location-0", 1, 1, 0.05),
        _event("location-0", 1, 1, 0.05),
    ])
    result = exact_categorical_ml_decoder_table(dem)
    assert result["logical_failure_probability"] == pytest.approx(0.0)
    assert result["group_probability_sums"]["location-0"] == pytest.approx(0.1)


def test_rejects_group_probability_sum_above_one():
    dem = _dem([
        _event("location-0", 1, 0, 0.7),
        _event("location-0", 1, 1, 0.4),
    ])
    with pytest.raises(ValueError, match="sum to"):
        exact_categorical_ml_decoder_table(dem)


def test_rejects_missing_group_and_out_of_range_masks():
    with pytest.raises(ValueError, match="event_group"):
        exact_categorical_ml_decoder_table(_dem([{
            "detector_signature_mask": 1, "observable_mask": 0, "probability": 0.1
        }]))
    with pytest.raises(ValueError, match="detector_signature_mask"):
        exact_categorical_ml_decoder_table(_dem([
            _event("location-0", 2, 0, 0.1)
        ]))


def test_unresolved_and_state_budget_abstain():
    assert exact_categorical_ml_decoder_table({"status": "UNRESOLVED"})["status"] == "UNRESOLVED"
    result = exact_categorical_ml_decoder_table(_dem([], detectors=3), max_states=4)
    assert result["status"] == "UNRESOLVED"
    assert result["required_states"] == 16


def test_zero_fault_probability_model_normalizes():
    result = exact_categorical_ml_decoder_table(_dem([]))
    assert result["logical_failure_probability"] == pytest.approx(0.0)
    assert result["normalization"] == pytest.approx(1.0)


def test_real_temporal_dem_has_valid_categorical_mass_and_exact_table():
    from qec_x_advanced import CircuitNoiseModel, bacon_shor_subsystem
    from qec_x_temporal import (
        build_subsystem_extraction_circuit,
        build_temporal_detector_error_model,
    )

    candidate = bacon_shor_subsystem(2, 2)
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=4, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction,
        noise=CircuitNoiseModel(
            two_qubit_depolarizing=1e-3,
            measurement_flip=1e-3,
            reset_error=1e-3,
            idle_depolarizing=1e-3,
        ),
    )
    assert dem["status"] == "BUILT"
    result = exact_categorical_ml_decoder_table(dem, max_states=1 << 16)
    assert result["status"] == "BUILT"
    assert result["location_groups"] > 0
    assert result["normalization_error"] < 1e-10
    assert all(total <= 1.0 + 1e-10 for total in result["group_probability_sums"].values())



def test_temporal_monte_carlo_accepts_categorical_exact_decoder():
    from qec_x_advanced import CircuitNoiseModel, bacon_shor_subsystem
    from qec_x_temporal import run_subsystem_circuit_monte_carlo

    result = run_subsystem_circuit_monte_carlo(
        bacon_shor_subsystem(2, 2),
        rounds=2,
        shots=5,
        noise=CircuitNoiseModel(
            two_qubit_depolarizing=1e-3,
            measurement_flip=1e-3,
            reset_error=1e-3,
            idle_depolarizing=1e-3,
        ),
        seed=20261207,
        decoder="ML_CATEGORICAL",
    )
    assert result["status"] == "COMPLETED"
    assert result["decoder"] == "ML_CATEGORICAL"
    assert result["categorical_exact_table"]["fault_model"].startswith("independent locations")
    assert result["categorical_exact_table"]["normalization_error"] < 1e-10
