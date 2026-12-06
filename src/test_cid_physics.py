"""Synthetic checks for instrument-calibrated harmonic-RRKM CID physics."""
import pytest

from cid_physics import (
    build_cid_channel_from_qm_record,
    fit_cid_energy_calibration,
    rrkm_microcanonical_rate,
    simulate_cid_spectrum,
)


def _calibration():
    energy = [
        {"calibrant_id": "std-a", "collision_energy_eV": 10.0,
         "internal_energy_mean_eV": 0.8, "internal_energy_sigma_eV": 0.08},
        {"calibrant_id": "std-b", "collision_energy_eV": 20.0,
         "internal_energy_mean_eV": 1.6, "internal_energy_sigma_eV": 0.08},
        {"calibrant_id": "std-c", "collision_energy_eV": 30.0,
         "internal_energy_mean_eV": 2.4, "internal_energy_sigma_eV": 0.08},
        {"calibrant_id": "std-d", "collision_energy_eV": 40.0,
         "internal_energy_mean_eV": 3.2, "internal_energy_sigma_eV": 0.08},
    ]
    detector = [
        {"mz": 20.0, "reference_intensity": 100.0, "observed_intensity": 92.0},
        {"mz": 50.0, "reference_intensity": 100.0, "observed_intensity": 100.0},
        {"mz": 100.0, "reference_intensity": 100.0, "observed_intensity": 108.0},
        {"mz": 200.0, "reference_intensity": 100.0, "observed_intensity": 115.0},
    ]
    return fit_cid_energy_calibration(
        energy, detector, calibration_id="synthetic-cid-cal-01",
        instrument={"model": "test-instrument", "serial": "SYN-01", "software_version": "1.0"},
        collision_gas="nitrogen", collision_pressure_mbar=0.25,
        gas_temperature_K=300.0, residence_time_ms=5.0, precursor_charge=1,
        source="synthetic unit-test fixture; not a laboratory calibration",
        validation_energy_points=[
            {"calibrant_id": "holdout-a", "collision_energy_eV": 15.0,
             "internal_energy_mean_eV": 1.2, "internal_energy_sigma_eV": 0.08},
            {"calibrant_id": "holdout-b", "collision_energy_eV": 25.0,
             "internal_energy_mean_eV": 2.0, "internal_energy_sigma_eV": 0.08},
            {"calibrant_id": "holdout-c", "collision_energy_eV": 35.0,
             "internal_energy_mean_eV": 2.8, "internal_energy_sigma_eV": 0.08},
        ],
        validation_detector_response_points=[
            {"mz": 30.0, "reference_intensity": 100.0, "observed_intensity": 95.5739913286},
            {"mz": 75.0, "reference_intensity": 100.0, "observed_intensity": 104.5589049053},
            {"mz": 150.0, "reference_intensity": 100.0, "observed_intensity": 111.9127330926},
        ],
    )


def _channel(channel_id, product_id, mz, threshold):
    return {
        "channel_id": channel_id, "product_id": product_id, "product_mz": mz,
        "threshold_energy_eV": threshold,
        "reactant_frequencies_cm1": [150, 220, 310, 420, 560, 710],
        "transition_state_frequencies_cm1": [-850, 180, 260, 350, 470, 600],
    }


def test_rrkm_rate_is_zero_below_threshold_and_positive_above():
    reactant = [150, 220, 310, 420, 560, 710]
    transition_state = [-850, 180, 260, 350, 470, 600]
    assert rrkm_microcanonical_rate(0.4, 0.5, reactant, transition_state) == 0.0
    assert rrkm_microcanonical_rate(2.0, 0.5, reactant, transition_state) > 0.0


def test_energy_transfer_and_detector_response_are_fitted_and_provenanced():
    calibration = _calibration()
    assert calibration["calibration_grade"] == "HELD_OUT_VALIDATED_ENERGY_AND_DETECTOR_CALIBRATION"
    assert calibration["status"] == "CALIBRATED"
    assert calibration["energy_transfer"]["validation_point_count"] == 3
    assert calibration["energy_transfer"]["slope_eV_per_lab_eV"] == pytest.approx(0.08)
    assert calibration["detector_response"]["standard_count"] == 4
    assert calibration["source"].startswith("synthetic unit-test")


def test_calibration_rejects_unspanned_or_missing_detector_standards():
    energy = [
        {"calibrant_id": "a", "collision_energy_eV": 10, "internal_energy_mean_eV": 1, "internal_energy_sigma_eV": 0.1},
        {"calibrant_id": "b", "collision_energy_eV": 10, "internal_energy_mean_eV": 1, "internal_energy_sigma_eV": 0.1},
        {"calibrant_id": "c", "collision_energy_eV": 10, "internal_energy_mean_eV": 1, "internal_energy_sigma_eV": 0.1},
    ]
    with pytest.raises(ValueError, match="three independent calibrants"):
        fit_cid_energy_calibration(
            energy, [], calibration_id="bad",
            instrument={"model": "x", "serial": "y", "software_version": "z"},
            collision_gas="nitrogen", collision_pressure_mbar=0.2,
            gas_temperature_K=300, residence_time_ms=2, precursor_charge=1, source="fixture",
            validation_energy_points=[], validation_detector_response_points=[],
        )


def test_cid_master_equation_predicts_competing_sequential_channels():
    calibration = _calibration()
    channels = [
        _channel("primary-low", "fragment-a", 30.0, 0.35),
        _channel("primary-high", "fragment-b", 45.0, 1.25),
        {
            **_channel("secondary", "fragment-c", 25.0, 0.2),
            "precursor_id": "fragment-a",
        },
    ]
    low = simulate_cid_spectrum(
        calibration, channels, collision_energy_eV=10.0,
        precursor_mz=100.0, precursor_charge=1,
    )
    high = simulate_cid_spectrum(
        calibration, channels, collision_energy_eV=40.0,
        precursor_mz=100.0, precursor_charge=1,
    )
    assert low["status"] == "CALIBRATED_RRKM_ESTIMATE"
    assert high["internal_energy_mean_eV"] > low["internal_energy_mean_eV"]
    assert {row["node_id"] for row in high["peaks"]} >= {
        "fragment-b", "fragment-c"
    }
    assert sum(row["intensity"] for row in high["peaks"]) == pytest.approx(100.0)


def test_rrkm_requires_one_imaginary_mode_and_correct_mode_count():
    with pytest.raises(ValueError, match="exactly one significant imaginary"):
        rrkm_microcanonical_rate(
            2.0, 0.5, [150, 220, 310],
            [-850, -200, 260],
        )
    with pytest.raises(ValueError, match="one fewer"):
        rrkm_microcanonical_rate(
            2.0, 0.5, [150, 220, 310],
            [-850, 180],
        )


def test_qm_channel_builder_requires_reactant_and_ts_frequencies():
    record = {
        "engine": "ORCA", "engine_version": "6", "method": "PBE0", "basis_set": "def2-TZVP",
        "dispersion": "D4", "solvent_model": "CPCM", "solvent": "gas",
        "temperature_K": 298.15, "charge": 0, "multiplicity": 1,
        "energy_kind": "electronic_energy", "provenance": "synthetic software test record",
        "reactant": {"converged": True, "energy_eV": 0.0,
            "geometry": {"symbols": ["C", "C", "H"], "positions_angstrom": [[0,0,0],[1,0,0],[0,1,0]], "atom_map_ids": [1,2,3]},
            "frequencies_cm1": [150, 220, 310, 420, 560, 710]},
        "transition_state": {"converged": True, "energy_eV": 0.8,
            "geometry": {"symbols": ["C", "C", "H"], "positions_angstrom": [[0,0,0],[1,0,0],[0,1,0]], "atom_map_ids": [1,2,3]},
            "max_force_eV_per_angstrom": 0.01,
            "frequencies_cm1": [-850, 180, 260, 350, 470, 600]},
        "product": {"converged": True, "energy_eV": -0.1,
            "geometry": {"symbols": ["C", "C", "H"], "positions_angstrom": [[0,0,0],[1,0,0],[0,1,0]], "atom_map_ids": [1,2,3]}},
    }
    channel = build_cid_channel_from_qm_record(
        record, channel_id="c-c-cleavage", product_id="ion-a", product_mz=15.0,
    )
    assert channel["threshold_energy_eV"] > 0
    assert channel["barrier_source"]["energy_kind"] == "electronic_energy"



def test_cid_calibration_cannot_be_promoted_without_independent_holdout():
    energy = [
        {"calibrant_id": "a", "collision_energy_eV": 10, "internal_energy_mean_eV": 0.8, "internal_energy_sigma_eV": 0.1},
        {"calibrant_id": "b", "collision_energy_eV": 20, "internal_energy_mean_eV": 1.6, "internal_energy_sigma_eV": 0.1},
        {"calibrant_id": "c", "collision_energy_eV": 30, "internal_energy_mean_eV": 2.4, "internal_energy_sigma_eV": 0.1},
    ]
    kwargs = dict(
        calibration_id="bad-no-holdout",
        instrument={"model": "x", "serial": "y", "software_version": "z"},
        collision_gas="nitrogen", collision_pressure_mbar=0.2,
        gas_temperature_K=300, residence_time_ms=2, precursor_charge=1,
        source="synthetic fixture",
        validation_energy_points=[], validation_detector_response_points=[],
    )
    with pytest.raises(ValueError, match="held-out energy-transfer"):
        fit_cid_energy_calibration(
            energy,
            [{"mz": 20, "reference_intensity": 100, "observed_intensity": 90},
             {"mz": 50, "reference_intensity": 100, "observed_intensity": 100},
             {"mz": 100, "reference_intensity": 100, "observed_intensity": 110}],
            **kwargs,
        )



def test_cid_spectrum_rejects_mz_extrapolation_outside_detector_standards():
    calibration = _calibration()
    with pytest.raises(ValueError, match="outside the detector-response calibration interval"):
        simulate_cid_spectrum(
            calibration, [_channel("channel", "out-of-range", 250.0, 0.2)],
            collision_energy_eV=20.0, precursor_mz=100.0, precursor_charge=1,
        )
