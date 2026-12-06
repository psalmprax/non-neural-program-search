"""Instrument-calibrated, energy-resolved CID using harmonic RRKM kinetics.

This is a calibrated physics-informed approximation, not molecular dynamics.
It combines an instrument-specific internal-energy transfer calibration,
harmonic vibrational state counting (Beyer-Swinehart/RRKM), competing
first-order channels, sequential fragmentation, and measured detector response.
All channel barriers and normal modes must come from independently sourced
transition-state calculations; missing inputs fail closed.
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np

_EV_J = 1.602176634e-19
_PLANCK_J_S = 6.62607015e-34
_CM1_PER_EV = 8065.544005
_ELECTRON_MASS_DA = 0.000548579909
_SCHEMA = "nnps.cid.rrkm-calibration.v1"


def _finite(value: Any, name: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _linear_fit(x: Sequence[float], y: Sequence[float]) -> tuple[float, float, float]:
    if len(x) != len(y) or len(x) < 3:
        raise ValueError("calibration fit requires at least three paired points")
    xm = sum(x) / len(x)
    ym = sum(y) / len(y)
    denominator = sum((value - xm) ** 2 for value in x)
    if denominator <= 1e-12:
        raise ValueError("calibration independent-variable values must span a range")
    slope = sum((a - xm) * (b - ym) for a, b in zip(x, y)) / denominator
    intercept = ym - slope * xm
    residual = [b - (intercept + slope * a) for a, b in zip(x, y)]
    rmse = math.sqrt(sum(value * value for value in residual) / len(residual))
    return slope, intercept, rmse


def fit_cid_energy_calibration(
    energy_points: Sequence[Mapping[str, Any]],
    detector_response_points: Sequence[Mapping[str, Any]],
    *,
    calibration_id: str,
    instrument: Mapping[str, Any],
    collision_gas: str,
    collision_pressure_mbar: float,
    gas_temperature_K: float,
    residence_time_ms: float,
    precursor_charge: int,
    source: str,
    validation_energy_points: Sequence[Mapping[str, Any]],
    validation_detector_response_points: Sequence[Mapping[str, Any]],
    max_energy_transfer_validation_rmse_eV: float = 0.15,
    max_detector_log_response_validation_rmse: float = 0.10,
) -> dict[str, Any]:
    """Fit an instrument-specific collision-energy-to-internal-energy mapping.

    Each energy point is a calibrant observation with collision_energy_eV,
    independently assigned internal_energy_mean_eV, internal_energy_sigma_eV,
    and calibrant_id. Detector standards provide m/z, reference_intensity and
    observed_intensity. Data must be acquired under one fixed instrument setup.
    """
    if not isinstance(instrument, Mapping):
        raise ValueError("instrument metadata is required")
    instrument_fields = ("model", "serial", "software_version")
    if any(not str(instrument.get(key, "")).strip() for key in instrument_fields):
        raise ValueError("instrument requires model, serial and software_version")
    if not str(calibration_id).strip() or not str(source).strip() or not str(collision_gas).strip():
        raise ValueError("calibration_id, collision_gas and source provenance are required")
    pressure = _finite(collision_pressure_mbar, "collision_pressure_mbar")
    gas_temperature = _finite(gas_temperature_K, "gas_temperature_K")
    residence = _finite(residence_time_ms, "residence_time_ms")
    if isinstance(precursor_charge, bool) or int(precursor_charge) != precursor_charge:
        raise ValueError("precursor_charge must be an integer")
    charge = int(precursor_charge)
    if pressure <= 0 or gas_temperature <= 0 or residence <= 0 or charge == 0:
        raise ValueError("CID pressure, gas temperature, residence time and charge must be non-zero positive physical values")

    rows = list(energy_points or [])
    if len(rows) < 3:
        raise ValueError("at least three energy-transfer calibrant observations are required")
    xs, ys, sigmas, calibrant_ids = [], [], [], set()
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError(f"energy calibration point {index} must be a mapping")
        cid = str(row.get("calibrant_id", "")).strip()
        if not cid:
            raise ValueError("every energy calibration point needs a calibrant_id")
        calibrant_ids.add(cid)
        x = _finite(row.get("collision_energy_eV"), "collision_energy_eV")
        y = _finite(row.get("internal_energy_mean_eV"), "internal_energy_mean_eV")
        sigma = _finite(row.get("internal_energy_sigma_eV"), "internal_energy_sigma_eV")
        if x < 0 or y < 0 or sigma <= 0:
            raise ValueError("collision/internal energies must be non-negative and energy sigma positive")
        xs.append(x)
        ys.append(y)
        sigmas.append(sigma)
    if len(calibrant_ids) < 3 or len(set(xs)) < 3:
        raise ValueError("energy calibration requires at least three independent calibrants and three collision-energy settings")
    slope, intercept, fit_rmse = _linear_fit(xs, ys)
    if slope <= 0:
        raise ValueError("internal energy must increase with collision energy")
    energy_sigma = math.sqrt(sum(value * value for value in sigmas) / len(sigmas) + fit_rmse * fit_rmse)
    energy_validation = list(validation_energy_points or [])
    if len(energy_validation) < 3:
        raise ValueError("at least three independent held-out energy-transfer validation observations are required")
    validation_energy_residuals = []
    validation_ids = set()
    for row in energy_validation:
        validation_id = str(row.get("calibrant_id", "")).strip()
        if not validation_id or validation_id in calibrant_ids:
            raise ValueError("held-out energy calibrants must have IDs distinct from fitting calibrants")
        validation_ids.add(validation_id)
        x = _finite(row.get("collision_energy_eV"), "validation collision_energy_eV")
        y = _finite(row.get("internal_energy_mean_eV"), "validation internal_energy_mean_eV")
        if x < min(xs) or x > max(xs) or y < 0:
            raise ValueError("held-out energy points must lie within the fitted collision-energy range")
        validation_energy_residuals.append(y - (intercept + slope * x))
    if len(validation_ids) < 3:
        raise ValueError("at least three distinct held-out calibrants are required")
    energy_validation_rmse = math.sqrt(
        sum(value * value for value in validation_energy_residuals) / len(validation_energy_residuals)
    )
    energy_validation_limit = _finite(
        max_energy_transfer_validation_rmse_eV, "max_energy_transfer_validation_rmse_eV"
    )
    if energy_validation_limit <= 0 or energy_validation_rmse > energy_validation_limit:
        raise ValueError(
            f"held-out internal-energy calibration RMSE {energy_validation_rmse:.6g} eV "
            f"exceeds limit {energy_validation_limit:.6g} eV"
        )

    response_rows = list(detector_response_points or [])
    if len(response_rows) < 3:
        raise ValueError("at least three detector-response standards spanning m/z are required")
    mz_values, log_factors = [], []
    for index, row in enumerate(response_rows):
        mz = _finite(row.get("mz"), f"detector_response_points[{index}].mz")
        reference = _finite(row.get("reference_intensity"), "reference_intensity")
        observed = _finite(row.get("observed_intensity"), "observed_intensity")
        if mz <= 0 or reference <= 0 or observed <= 0:
            raise ValueError("detector-response m/z and intensities must be positive")
        mz_values.append(mz)
        log_factors.append(math.log(observed / reference))
    if len(set(round(value, 6) for value in mz_values)) < 3:
        raise ValueError("detector-response standards must span at least three distinct m/z values")
    reference_mz = math.exp(sum(math.log(value) for value in mz_values) / len(mz_values))
    log_mz = [math.log(value / reference_mz) for value in mz_values]
    response_slope, response_intercept, response_rmse = _linear_fit(log_mz, log_factors)
    response_validation = list(validation_detector_response_points or [])
    if len(response_validation) < 3:
        raise ValueError("at least three independent held-out detector-response standards are required")
    response_validation_errors = []
    for row in response_validation:
        mz = _finite(row.get("mz"), "validation detector m/z")
        reference = _finite(row.get("reference_intensity"), "validation reference intensity")
        observed = _finite(row.get("observed_intensity"), "validation observed intensity")
        if mz <= 0 or reference <= 0 or observed <= 0:
            raise ValueError("held-out detector-response m/z and intensities must be positive")
        if mz < min(mz_values) or mz > max(mz_values):
            raise ValueError("held-out detector-response standards must lie within fitted m/z range")
        target = math.log(observed / reference)
        prediction = response_intercept + response_slope * math.log(mz / reference_mz)
        response_validation_errors.append(target - prediction)
    response_validation_rmse = math.sqrt(
        sum(value * value for value in response_validation_errors) / len(response_validation_errors)
    )
    response_validation_limit = _finite(
        max_detector_log_response_validation_rmse, "max_detector_log_response_validation_rmse"
    )
    if response_validation_limit <= 0 or response_validation_rmse > response_validation_limit:
        raise ValueError(
            f"held-out detector-response RMSE {response_validation_rmse:.6g} "
            f"exceeds limit {response_validation_limit:.6g}"
        )

    return {
        "schema": _SCHEMA,
        "calibration_id": str(calibration_id),
        "instrument": {key: str(instrument[key]) for key in instrument_fields},
        "collision_gas": str(collision_gas),
        "collision_pressure_mbar": pressure,
        "gas_temperature_K": gas_temperature,
        "residence_time_ms": residence,
        "precursor_charge": charge,
        "source": str(source),
        "energy_transfer": {
            "slope_eV_per_lab_eV": slope,
            "intercept_eV": intercept,
            "sigma_eV": energy_sigma,
            "fit_rmse_eV": fit_rmse,
            "collision_energy_min_eV": min(xs),
            "collision_energy_max_eV": max(xs),
            "calibration_point_count": len(rows),
            "calibrant_count": len(calibrant_ids),
            "validation_point_count": len(energy_validation),
            "validation_calibrant_count": len(validation_ids),
            "validation_rmse_eV": energy_validation_rmse,
            "validation_rmse_limit_eV": energy_validation_limit,
        },
        "detector_response": {
            "reference_mz": reference_mz,
            "mz_min": min(mz_values),
            "mz_max": max(mz_values),
            "log_intercept": response_intercept,
            "log_slope": response_slope,
            "fit_rmse_log": response_rmse,
            "standard_count": len(response_rows),
            "validation_standard_count": len(response_validation),
            "validation_rmse_log": response_validation_rmse,
            "validation_rmse_limit_log": response_validation_limit,
        },
        "calibration_grade": "HELD_OUT_VALIDATED_ENERGY_AND_DETECTOR_CALIBRATION",
        "status": "CALIBRATED",
    }


def validate_cid_calibration(calibration: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(calibration, Mapping) or calibration.get("schema") != _SCHEMA:
        raise ValueError("CID calibration schema is missing or unsupported")
    required = ("calibration_id", "instrument", "collision_gas", "source",
                "energy_transfer", "detector_response", "residence_time_ms",
                "precursor_charge", "collision_pressure_mbar", "gas_temperature_K")
    if any(key not in calibration for key in required):
        raise ValueError("CID calibration is missing required instrument/physics metadata")
    instrument = calibration["instrument"]
    if not isinstance(instrument, Mapping) or any(
        not str(instrument.get(key, "")).strip()
        for key in ("model", "serial", "software_version")
    ) or not str(calibration.get("source", "")).strip():
        raise ValueError("CID calibration instrument identity and provenance are required")
    energy = calibration["energy_transfer"]
    detector = calibration["detector_response"]
    for key in ("slope_eV_per_lab_eV", "intercept_eV", "sigma_eV",
                "collision_energy_min_eV", "collision_energy_max_eV"):
        if key not in energy:
            raise ValueError(f"CID calibration energy_transfer.{key} is missing")
    if float(energy["slope_eV_per_lab_eV"]) <= 0 or float(energy["sigma_eV"]) <= 0:
        raise ValueError("CID calibration energy slope and spread must be positive")
    if float(energy["collision_energy_max_eV"]) <= float(energy["collision_energy_min_eV"]):
        raise ValueError("CID calibration collision-energy range is invalid")
    if float(detector.get("reference_mz", 0.0)) <= 0:
        raise ValueError("CID detector response reference_mz must be positive")
    if float(detector.get("mz_min", 0.0)) <= 0 or float(detector.get("mz_max", 0.0)) <= float(detector.get("mz_min", 0.0)):
        raise ValueError("CID detector response m/z calibration interval is invalid")
    if int(calibration["precursor_charge"]) == 0:
        raise ValueError("CID calibration precursor charge cannot be zero")
    if calibration.get("status") != "CALIBRATED" or calibration.get("calibration_grade") != "HELD_OUT_VALIDATED_ENERGY_AND_DETECTOR_CALIBRATION":
        raise ValueError("CID calibration has not passed independent held-out validation")
    if int(energy.get("validation_point_count", 0)) < 3 or int(detector.get("validation_standard_count", 0)) < 3:
        raise ValueError("CID calibration record lacks independent energy and detector validation")
    if float(energy.get("validation_rmse_eV", math.inf)) > float(energy.get("validation_rmse_limit_eV", 0.0)):
        raise ValueError("CID energy-transfer validation RMSE exceeds its declared limit")
    if float(detector.get("validation_rmse_log", math.inf)) > float(detector.get("validation_rmse_limit_log", 0.0)):
        raise ValueError("CID detector-response validation RMSE exceeds its declared limit")
    return dict(calibration)


def _validated_frequencies(values: Sequence[float], name: str, *,
        allow_one_imaginary: bool = False,
        zero_mode_threshold_cm1: float = 10.0) -> list[float]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"{name} must be a non-empty frequency list in cm^-1")
    threshold = _finite(zero_mode_threshold_cm1, "zero_mode_threshold_cm1")
    if threshold < 0:
        raise ValueError("zero_mode_threshold_cm1 cannot be negative")
    raw = [_finite(value, name) for value in values]
    imaginary = [value for value in raw if value < -threshold]
    if allow_one_imaginary:
        if len(imaginary) != 1:
            raise ValueError(f"{name} must contain exactly one significant imaginary frequency")
    elif imaginary:
        raise ValueError(f"{name} must not contain an imaginary vibrational frequency")
    # ASE cluster Hessians include translational/rotational near-zero modes.
    # These are projected out before RRKM state counting; they are not harmonic
    # vibrational oscillators. A caller can tighten/loosen this cutoff.
    frequencies = [value for value in raw if value > threshold]
    if not frequencies:
        raise ValueError(f"{name} has no positive vibrational modes above the zero-mode threshold")
    return frequencies


def _state_counts(frequencies_cm1: Sequence[float], max_energy_eV: float, bin_width_eV: float):
    """Harmonic vibrational state counts via the Beyer-Swinehart recurrence."""
    bins = int(math.ceil(max_energy_eV / bin_width_eV)) + 1
    counts = np.zeros(bins, dtype=np.float64)
    counts[0] = 1.0
    log_scale = 0.0
    for frequency in frequencies_cm1:
        quantum_eV = float(frequency) / _CM1_PER_EV
        quantum_bin = max(1, int(round(quantum_eV / bin_width_eV)))
        for index in range(quantum_bin, bins):
            counts[index] += counts[index - quantum_bin]
        peak = float(np.max(counts))
        if peak > 1e100:
            counts /= peak
            log_scale += math.log(peak)
    return counts, log_scale


def rrkm_microcanonical_rate(
    internal_energy_eV: float,
    threshold_energy_eV: float,
    reactant_frequencies_cm1: Sequence[float],
    transition_state_frequencies_cm1: Sequence[float],
    *,
    bin_width_eV: float = 0.01,
) -> float:
    """Return a harmonic RRKM microcanonical rate in s^-1.

    threshold_energy_eV must be the 0 K threshold including zero-point-energy
    correction. The transition-state frequency list must contain one imaginary
    mode; that reaction-coordinate mode is excluded from state counting.
    """
    energy = _finite(internal_energy_eV, "internal_energy_eV")
    threshold = _finite(threshold_energy_eV, "threshold_energy_eV")
    width = _finite(bin_width_eV, "bin_width_eV")
    if energy < 0 or energy > 20 or threshold < 0 or width < 0.001 or width > 0.1:
        raise ValueError("RRKM energies must be in [0,20] eV and bin_width_eV in [0.001, 0.1]")
    reactant = _validated_frequencies(reactant_frequencies_cm1, "reactant_frequencies_cm1")
    transition_state = _validated_frequencies(
        transition_state_frequencies_cm1, "transition_state_frequencies_cm1",
        allow_one_imaginary=True,
    )
    if len(transition_state) != len(reactant) - 1:
        raise ValueError("a first-order transition state must have exactly one fewer real mode than its reactant")
    if energy <= threshold:
        return 0.0
    max_energy = min(max(energy, threshold), 20.0)
    reactant_states, reactant_scale = _state_counts(reactant, max_energy, width)
    ts_states, ts_scale = _state_counts(transition_state, max_energy, width)
    reactant_index = min(int(round(energy / width)), len(reactant_states) - 1)
    excess_index = min(int(math.floor((energy - threshold) / width)), len(ts_states) - 1)
    density_bin = float(reactant_states[reactant_index])
    sum_states = float(np.sum(ts_states[:excess_index + 1]))
    if density_bin <= 0 or sum_states <= 0:
        return 0.0
    log_rate = (
        math.log(sum_states) + ts_scale
        - math.log(density_bin) - reactant_scale
        + math.log(width * _EV_J / _PLANCK_J_S)
    )
    if log_rate < -745:
        return 0.0
    return min(math.exp(min(log_rate, 690.0)), 1e300)


def build_cid_channel_from_qm_record(
    record: Mapping[str, Any],
    *,
    channel_id: str,
    product_id: str,
    product_mz: float,
    precursor_id: str = "precursor",
) -> dict[str, Any]:
    """Create an RRKM channel from a validated external QM reactant/TS record."""
    from reaction_energy import validate_reaction_energy_evidence

    evidence = validate_reaction_energy_evidence(record)
    if evidence.get("status") != "VALID":
        raise ValueError(f"external QM record is not a validated first-order TS: {evidence.get('reason')}")
    reactant = record["reactant"].get("frequencies_cm1")
    transition_state = record["transition_state"].get("frequencies_cm1")
    reactant_modes = _validated_frequencies(reactant, "reactant.frequencies_cm1")
    ts_modes = _validated_frequencies(
        transition_state, "transition_state.frequencies_cm1", allow_one_imaginary=True
    )
    if len(ts_modes) != len(reactant_modes) - 1:
        raise ValueError("reactant and TS normal-mode counts do not differ by exactly one")
    zpe_reactant = 0.5 * sum(reactant_modes) / _CM1_PER_EV
    zpe_ts = 0.5 * sum(ts_modes) / _CM1_PER_EV
    energy_kind = str(evidence["energy_kind"]).lower()
    zpe_correction = zpe_ts - zpe_reactant if energy_kind == "electronic_energy" else 0.0
    threshold = float(evidence["activation_barrier_eV"]) + zpe_correction
    if threshold < 0:
        raise ValueError("RRKM threshold is negative; inspect the QM energies and frequency corrections")
    mz = _finite(product_mz, "product_mz")
    if mz <= 0 or not str(channel_id).strip() or not str(product_id).strip():
        raise ValueError("CID channel identifiers and product_mz must be valid")
    return {
        "channel_id": str(channel_id),
        "precursor_id": str(precursor_id),
        "product_id": str(product_id),
        "product_mz": mz,
        "threshold_energy_eV": threshold,
        "reactant_frequencies_cm1": reactant_modes,
        "transition_state_frequencies_cm1": list(transition_state),
        "barrier_source": {
            "engine": evidence["engine"], "engine_version": evidence["engine_version"],
            "method": evidence["method"], "basis_set": evidence["basis_set"],
            "energy_kind": evidence["energy_kind"], "provenance": evidence["provenance"],
            "electronic_barrier_eV": evidence["activation_barrier_eV"],
            "zero_point_correction_eV": zpe_correction,
            "threshold_correction_method": (
                "harmonic-ZPE-corrected-electronic-barrier" if energy_kind == "electronic_energy"
                else f"used-reported-{energy_kind}-barrier-without-double-counting-ZPE"
            ),
            "rrkm_threshold_eV": threshold,
        },
    }


def _channel_rate_curve(channel: Mapping[str, Any], max_energy: float, bin_width: float):
    threshold = _finite(channel.get("threshold_energy_eV"), "channel.threshold_energy_eV")
    if threshold < 0:
        raise ValueError("channel.threshold_energy_eV cannot be negative")
    reactant = _validated_frequencies(channel.get("reactant_frequencies_cm1"), "channel.reactant_frequencies_cm1")
    ts = _validated_frequencies(
        channel.get("transition_state_frequencies_cm1"), "channel.transition_state_frequencies_cm1",
        allow_one_imaginary=True,
    )
    if len(ts) != len(reactant) - 1:
        raise ValueError("CID channel transition-state mode count must be one less than reactant mode count")
    r_states, r_scale = _state_counts(reactant, max_energy, bin_width)
    ts_states, ts_scale = _state_counts(ts, max_energy, bin_width)
    cumulative_ts = np.cumsum(ts_states)
    rates = np.zeros_like(r_states)
    for index, density_bin in enumerate(r_states):
        energy = index * bin_width
        if energy <= threshold or density_bin <= 0:
            continue
        excess_index = min(int(math.floor((energy - threshold) / bin_width)), len(cumulative_ts) - 1)
        sum_states = float(cumulative_ts[excess_index])
        if sum_states <= 0:
            continue
        log_rate = (
            math.log(sum_states) + ts_scale - math.log(float(density_bin)) - r_scale
            + math.log(bin_width * _EV_J / _PLANCK_J_S)
        )
        rates[index] = min(math.exp(min(log_rate, 690.0)), 1e300) if log_rate > -745 else 0.0
    return rates


def simulate_cid_spectrum(
    calibration: Mapping[str, Any],
    channels: Sequence[Mapping[str, Any]],
    *,
    collision_energy_eV: float,
    precursor_mz: float,
    precursor_charge: int,
    quadrature_points: int = 25,
    bin_width_eV: float = 0.01,
    max_depth: int = 8,
    max_kinetic_states: int = 32,
) -> dict[str, Any]:
    """Predict normalized, energy-resolved CID fragment abundances.

    Channels form an explicit acyclic fragmentation network. Competing channels
    are integrated as a continuous-time first-order kinetic system using a
    scaling-and-squaring matrix exponential, so sequential products only receive
    the remaining collision-cell residence time. Intensities are corrected by a
    held-out measured m/z-dependent detector curve.
    """
    calibration = validate_cid_calibration(calibration)
    lab_energy = _finite(collision_energy_eV, "collision_energy_eV")
    precursor_mz = _finite(precursor_mz, "precursor_mz")
    if isinstance(precursor_charge, bool) or int(precursor_charge) != precursor_charge or int(precursor_charge) == 0:
        raise ValueError("precursor_charge must be a non-zero integer")
    charge = int(precursor_charge)
    if lab_energy < float(calibration["energy_transfer"]["collision_energy_min_eV"]) - 1e-9:
        raise ValueError("collision energy is below the calibrated range")
    if lab_energy > float(calibration["energy_transfer"]["collision_energy_max_eV"]) + 1e-9:
        raise ValueError("collision energy is above the calibrated range")
    if charge != int(calibration["precursor_charge"]):
        raise ValueError("precursor charge differs from the CID calibration")
    if precursor_mz <= 0 or charge == 0:
        raise ValueError("precursor m/z must be positive and charge non-zero")
    detector_range = calibration["detector_response"]
    if not float(detector_range["mz_min"]) <= precursor_mz <= float(detector_range["mz_max"]):
        raise ValueError("precursor m/z is outside the detector-response calibration interval")
    if isinstance(quadrature_points, bool) or int(quadrature_points) != quadrature_points or int(quadrature_points) < 9 or int(quadrature_points) > 51 or int(quadrature_points) % 2 == 0:
        raise ValueError("quadrature_points must be an odd integer in [9,51]")
    if isinstance(max_depth, bool) or int(max_depth) != max_depth or int(max_depth) < 1:
        raise ValueError("max_depth must be a positive integer")
    if isinstance(max_kinetic_states, bool) or int(max_kinetic_states) != max_kinetic_states or not 2 <= int(max_kinetic_states) <= 64:
        raise ValueError("max_kinetic_states must be an integer in [2,64]")
    rows = list(channels or [])
    if not rows:
        raise ValueError("at least one QM-derived fragmentation channel is required")
    energy_map = calibration["energy_transfer"]
    mean_energy = float(energy_map["intercept_eV"]) + float(energy_map["slope_eV_per_lab_eV"]) * lab_energy
    sigma = float(energy_map["sigma_eV"])
    if mean_energy <= 0:
        raise ValueError("calibrated internal energy is non-positive at this collision energy")
    max_internal_energy = mean_energy + 3.5 * sigma
    if max_internal_energy <= 0:
        raise ValueError("calibrated internal-energy distribution is invalid")
    if max_internal_energy > 20.0:
        raise ValueError("calibrated CID internal-energy distribution exceeds the RRKM model's 20 eV validated computational range")
    width = _finite(bin_width_eV, "bin_width_eV")
    if width < 0.001 or width > 0.1:
        raise ValueError("bin_width_eV must be in [0.001, 0.1]")

    groups: dict[str, list[dict[str, Any]]] = {}
    known_nodes = {"precursor"}
    product_mz: dict[str, float] = {"precursor": precursor_mz}
    ion_transmission: dict[str, float] = {"precursor": 1.0}
    ids = set()
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("each CID channel must be a mapping")
        channel = dict(row)
        channel_id = str(channel.get("channel_id", "")).strip()
        parent = str(channel.get("precursor_id", "precursor"))
        product = str(channel.get("product_id", "")).strip()
        if not channel_id or channel_id in ids or not product or product in known_nodes:
            raise ValueError("CID channel and product node identifiers must be unique and non-empty")
        ids.add(channel_id)
        if parent not in known_nodes:
            raise ValueError("CID channel network must be topologically ordered and acyclic")
        mz = _finite(channel.get("product_mz"), "channel.product_mz")
        if mz <= 0:
            raise ValueError("channel product_mz must be positive")
        if not float(detector_range["mz_min"]) <= mz <= float(detector_range["mz_max"]):
            raise ValueError(f"fragment m/z {mz:g} is outside the detector-response calibration interval")
        transmission = _finite(channel.get("transmission_factor", 1.0), "transmission_factor")
        if transmission <= 0 or transmission > 100:
            raise ValueError("transmission_factor must be in (0, 100]")
        channel["transmission_factor"] = transmission
        ion_transmission[product] = transmission
        product_mz[product] = mz
        known_nodes.add(product)
        groups.setdefault(parent, []).append(channel)
    if len(groups) > int(max_depth):
        raise ValueError("CID network exceeds max_depth")

    rates: dict[str, np.ndarray] = {}
    for channel in rows:
        channel = dict(channel)
        max_bins = int(math.ceil(max_internal_energy / width)) + 1
        curve = _channel_rate_curve(channel, max_bins * width, width)
        rates[str(channel["channel_id"])] = curve
    z = np.linspace(-3.5, 3.5, int(quadrature_points))
    weights = np.exp(-0.5 * z * z)
    weights /= float(np.sum(weights))
    residence_seconds = float(calibration["residence_time_ms"]) / 1000.0
    response = calibration["detector_response"]
    reference_mz = float(response["reference_mz"])
    response_intercept = float(response["log_intercept"])
    response_slope = float(response["log_slope"])
    # Build a continuous-time first-order fragmentation network. Its
    # generator is column-conservative: A[product,parent] is a transition rate
    # and A[parent,parent] is minus the total parent exit rate.
    nodes = ["precursor"] + [str(row["product_id"]) for row in rows]
    if len(nodes) > int(max_kinetic_states):
        raise ValueError("CID channel network exceeds max_kinetic_states")
    node_index = {node: index for index, node in enumerate(nodes)}
    channel_edges = [
        (node_index[str(row.get("precursor_id", "precursor"))],
         node_index[str(row["product_id"])], str(row["channel_id"]))
        for row in rows
    ]
    accumulated = np.zeros(len(nodes), dtype=float)

    def matrix_exponential_action(generator, duration, initial):
        scaled = np.asarray(generator, dtype=float) * float(duration)
        norm_one = float(np.max(np.sum(np.abs(scaled), axis=0)))
        if not math.isfinite(norm_one) or norm_one > 1e12:
            raise ValueError("CID kinetic generator is too stiff for bounded matrix-exponential evaluation")
        squarings = max(0, int(math.ceil(math.log2(norm_one / 0.5)))) if norm_one > 0.5 else 0
        scaled /= float(2 ** squarings)
        identity = np.eye(len(initial), dtype=float)
        exponential = identity.copy()
        term = identity.copy()
        for order in range(1, 100):
            term = (term @ scaled) / float(order)
            exponential += term
            if float(np.max(np.abs(term))) < 1e-15:
                break
        else:
            raise RuntimeError("CID matrix exponential Taylor series did not converge")
        for _ in range(squarings):
            exponential = exponential @ exponential
        state = exponential @ initial
        if not np.isfinite(state).all() or float(np.min(state)) < -1e-8:
            raise RuntimeError("CID kinetic matrix exponential produced invalid populations")
        state = np.maximum(state, 0.0)
        total_population = float(np.sum(state))
        if total_population <= 0:
            raise RuntimeError("CID kinetic integration lost all ion population")
        if abs(total_population - float(np.sum(initial))) > 1e-7:
            raise RuntimeError("CID kinetic generator failed probability conservation")
        return state

    for z_value, weight in zip(z, weights):
        internal_energy = max(0.0, mean_energy + float(z_value) * sigma)
        generator = np.zeros((len(nodes), len(nodes)), dtype=float)
        for parent_index, product_index, channel_id in channel_edges:
            curve = rates[channel_id]
            position = min(max(internal_energy / width, 0.0), len(curve) - 1)
            lo = int(math.floor(position))
            hi = min(lo + 1, len(curve) - 1)
            fraction = position - lo
            rate = max(0.0, (1.0 - fraction) * float(curve[lo]) + fraction * float(curve[hi]))
            if rate > 0:
                generator[product_index, parent_index] += rate
                generator[parent_index, parent_index] -= rate
        initial = np.asarray([1.0] + [0.0] * (len(nodes) - 1), dtype=float)
        populations = matrix_exponential_action(generator, residence_seconds, initial)
        accumulated += float(weight) * populations
    peaks = []
    for node, abundance in zip(nodes, accumulated):
        if abundance <= 0:
            continue
        mz = product_mz[node]
        detector_factor = math.exp(
            response_intercept + response_slope * math.log(mz / reference_mz)
        )
        peaks.append({"node_id": node, "mz": mz,
                      "intensity": abundance * detector_factor * ion_transmission[node]})
    if not peaks:
        raise ValueError("CID master-equation model produced no detectable ion population")
    peaks.sort(key=lambda row: row["mz"])
    total = sum(row["intensity"] for row in peaks)
    for row in peaks:
        row["intensity"] = 100.0 * row["intensity"] / total
    return {
        "status": "CALIBRATED_RRKM_ESTIMATE",
        "model": "harmonic-RRKM-continuous-time-fragmentation-network",
        "calibration_id": calibration["calibration_id"],
        "collision_energy_eV": lab_energy,
        "internal_energy_mean_eV": mean_energy,
        "internal_energy_sigma_eV": sigma,
        "residence_time_ms": calibration["residence_time_ms"],
        "precursor_charge": charge,
        "peaks": peaks,
        "assumptions": [
            "harmonic vibrational state densities",
            "Gaussian calibrated internal-energy distribution",
            "first-order competing unimolecular channels",
            "single collision-cell residence-time exposure",
            "sequential fragmentation only along the supplied acyclic channel network",
            "no explicit collisional dynamics, non-adiabatic transitions or conformer interconversion",
        ],
    }
