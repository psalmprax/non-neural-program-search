"""Structure-derived materials property hypothesis discovery.

The adapter converts small periodic crystal graphs (species, fractional
coordinates, lattice) into transparent composition/geometry descriptors and
searches sparse symbolic response equations. It reports uncertainty and unit
metadata and uses separate stability, frozen-forward and replication splits.
It is an interpretable baseline, not a DFT replacement or a universal
materials model.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import combinations
import math
import time
from typing import Any, Mapping

import numpy as np

from scientific_search import Adjudication, ScientificBudget, ScientificCandidate, StageEvidence


# Compact descriptor table. Values are standard approximate elemental
# descriptors; unsupported elements are rejected rather than guessed.
# tuple: atomic mass (u), atomic number, Pauling electronegativity, covalent
# radius (angstrom), nominal valence-electron count.
_ELEMENT = {
    "H": (1.008, 1, 2.20, 0.31, 1), "Li": (6.94, 3, 0.98, 1.28, 1),
    "B": (10.81, 5, 2.04, 0.84, 3), "C": (12.011, 6, 2.55, 0.76, 4),
    "N": (14.007, 7, 3.04, 0.71, 5), "O": (15.999, 8, 3.44, 0.66, 6),
    "F": (18.998, 9, 3.98, 0.57, 7), "Na": (22.990, 11, 0.93, 1.66, 1),
    "Mg": (24.305, 12, 1.31, 1.41, 2), "Al": (26.982, 13, 1.61, 1.21, 3),
    "Si": (28.085, 14, 1.90, 1.11, 4), "P": (30.974, 15, 2.19, 1.07, 5),
    "S": (32.06, 16, 2.58, 1.05, 6), "Cl": (35.45, 17, 3.16, 1.02, 7),
    "K": (39.098, 19, 0.82, 2.03, 1), "Ca": (40.078, 20, 1.00, 1.76, 2),
    "Ti": (47.867, 22, 1.54, 1.60, 4), "V": (50.942, 23, 1.63, 1.53, 5),
    "Cr": (51.996, 24, 1.66, 1.39, 6), "Mn": (54.938, 25, 1.55, 1.39, 7),
    "Fe": (55.845, 26, 1.83, 1.32, 8), "Co": (58.933, 27, 1.88, 1.26, 9),
    "Ni": (58.693, 28, 1.91, 1.24, 10), "Cu": (63.546, 29, 1.90, 1.32, 11),
    "Zn": (65.38, 30, 1.65, 1.22, 12), "Ga": (69.723, 31, 1.81, 1.22, 3),
    "Ge": (72.630, 32, 2.01, 1.20, 4), "As": (74.922, 33, 2.18, 1.19, 5),
    "Se": (78.971, 34, 2.55, 1.20, 6), "Br": (79.904, 35, 2.96, 1.20, 7),
    "Sr": (87.62, 38, 0.95, 1.95, 2), "Zr": (91.224, 40, 1.33, 1.75, 4),
    "Mo": (95.95, 42, 2.16, 1.54, 6), "Ag": (107.868, 47, 1.93, 1.45, 11),
    "Sn": (118.710, 50, 1.96, 1.39, 4), "I": (126.904, 53, 2.66, 1.39, 7),
    "Ba": (137.327, 56, 0.89, 2.15, 2), "W": (183.84, 74, 2.36, 1.62, 6),
    "Pt": (195.084, 78, 2.28, 1.36, 10), "Au": (196.967, 79, 2.54, 1.36, 11),
}

_FEATURES = (
    "n_atoms", "volume_per_atom", "density_g_cm3", "mean_atomic_number",
    "std_atomic_number", "mean_electronegativity", "std_electronegativity",
    "mean_covalent_radius", "mean_atomic_mass", "mean_valence_electrons",
    "mean_nearest_neighbor", "std_nearest_neighbor", "mean_coordination",
)
_FEATURE_UNITS = {
    "n_atoms": "1", "volume_per_atom": "angstrom^3/atom",
    "density_g_cm3": "g/cm^3", "mean_atomic_number": "1",
    "std_atomic_number": "1", "mean_electronegativity": "1",
    "std_electronegativity": "1", "mean_covalent_radius": "angstrom",
    "mean_atomic_mass": "u", "mean_valence_electrons": "electron/atom",
    "mean_nearest_neighbor": "angstrom", "std_nearest_neighbor": "angstrom",
    "mean_coordination": "1",
}
_AMU_ANGSTROM3_TO_G_CM3 = 1.66053906660


def _structure_features(structure: Mapping[str, Any]):
    if not isinstance(structure, Mapping):
        raise ValueError("each structure must be a mapping")
    species = list(structure.get("species", []))
    if not species or any(str(element) not in _ELEMENT for element in species):
        raise ValueError("structure species must be non-empty and in the supported element table")
    lattice = np.asarray(structure.get("lattice"), dtype=float)
    fractional = np.asarray(structure.get("fractional_positions"), dtype=float)
    if lattice.shape != (3, 3) or fractional.shape != (len(species), 3):
        raise ValueError("lattice must be 3x3 and fractional_positions must be N x 3")
    if not np.isfinite(lattice).all() or not np.isfinite(fractional).all():
        raise ValueError("lattice and fractional coordinates must be finite")
    volume = float(abs(np.linalg.det(lattice)))
    if volume <= 1e-8:
        raise ValueError("crystal lattice must have positive non-zero volume")
    properties = np.asarray([_ELEMENT[element] for element in species], dtype=float)
    masses, atomic_numbers, electronegativities, radii, valence = properties.T
    n_atoms = len(species)
    density = _AMU_ANGSTROM3_TO_G_CM3 * float(np.sum(masses)) / volume
    if not math.isfinite(density) or density <= 0:
        raise ValueError("computed crystal density is invalid")

    nearest = np.full(n_atoms, np.inf, dtype=float)
    coordination = np.zeros(n_atoms, dtype=float)
    cutoff = float(structure.get("neighbor_cutoff_angstrom", 3.5))
    if not math.isfinite(cutoff) or cutoff <= 0:
        raise ValueError("neighbor cutoff must be positive and finite")
    for left in range(n_atoms):
        for right in range(left + 1, n_atoms):
            delta = fractional[left] - fractional[right]
            delta -= np.round(delta)
            distance = float(np.linalg.norm(delta @ lattice))
            if not math.isfinite(distance) or distance <= 1e-8:
                raise ValueError("distinct atoms must not occupy the same periodic position")
            nearest[left] = min(nearest[left], distance)
            nearest[right] = min(nearest[right], distance)
            if distance <= cutoff:
                coordination[left] += 1
                coordination[right] += 1
    nearest[~np.isfinite(nearest)] = 0.0

    values = np.asarray([
        float(n_atoms),
        volume / n_atoms,
        density,
        float(np.mean(atomic_numbers)),
        float(np.std(atomic_numbers)),
        float(np.mean(electronegativities)),
        float(np.std(electronegativities)),
        float(np.mean(radii)),
        float(np.mean(masses)),
        float(np.mean(valence)),
        float(np.mean(nearest)),
        float(np.std(nearest)),
        float(np.mean(coordination)),
    ], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("structure descriptors are not finite")
    return values


def _samples(problem, prefix):
    key, target_key = f"samples_{prefix}", f"properties_{prefix}"
    if key not in problem or target_key not in problem:
        raise KeyError(f"materials problem requires {key} and {target_key}")
    structures = list(problem[key])
    target = np.asarray(problem[target_key], dtype=float).reshape(-1)
    if not structures or len(structures) != len(target) or not np.isfinite(target).all():
        raise ValueError(f"{prefix} structures and properties must be matching, finite, non-empty data")
    features = np.vstack([_structure_features(item) for item in structures])
    return features, target


def _design(features, indices, centers, scales):
    selected = (features[:, indices] - centers[None, :]) / scales[None, :]
    return np.column_stack([np.ones(len(features)), selected])


def _fit_fixed(features, target, indices, centers, scales):
    design = _design(features, indices, centers, scales)
    if design.shape[1] > len(target):
        return None
    coefficients, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank < design.shape[1] or not np.isfinite(coefficients).all():
        return None
    residual = target - design @ coefficients
    degrees = max(1, len(target) - design.shape[1])
    residual_std = float(np.sqrt(np.sum(residual ** 2) / degrees))
    try:
        covariance = (residual_std ** 2) * np.linalg.inv(design.T @ design)
    except np.linalg.LinAlgError:
        return None
    if not np.isfinite(covariance).all():
        return None
    return coefficients, residual_std, covariance


def _predict(features, payload):
    indices = np.asarray(payload["feature_indices"], dtype=int)
    centers = np.asarray(payload["centers"], dtype=float)
    scales = np.asarray(payload["scales"], dtype=float)
    design = _design(features, indices, centers, scales)
    coefficients = np.asarray(payload["coefficients"], dtype=float)
    prediction = design @ coefficients
    covariance = np.asarray(payload["coefficient_covariance"], dtype=float)
    residual_std = float(payload["residual_std"])
    variance = residual_std ** 2 + np.einsum("ij,jk,ik->i", design, covariance, design)
    return prediction, np.sqrt(np.maximum(variance, 1e-24))


def _normalised_rmse(actual, predicted):
    rmse = float(np.sqrt(np.mean(np.square(actual - predicted))))
    scale = max(float(np.std(actual)), float(np.mean(np.abs(actual))), 1e-12)
    return rmse, rmse / scale


class MaterialsStructurePropertyAdapter:
    """Discover sparse property relationships from periodic structure graphs.

    Problem keys use samples_{train,adjudication,forward,replication} and
    properties_{train,adjudication,forward,replication}. Each sample is a
    structure with species, fractional_positions, and a 3x3 lattice. The
    required target_unit is metadata for the measured property. All explanatory
    variables are normalized to dimensionless z-scores before fitting, so each
    fitted coefficient has the declared target unit.
    """

    domain_id = "materials-structure-property-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_terms=3, max_candidates=2000,
                 max_normalized_rmse=0.05, max_coefficient_relative_drift=0.5,
                 min_uncertainty_coverage=0.80):
        if isinstance(max_terms, bool) or int(max_terms) != max_terms or max_terms < 1:
            raise ValueError("max_terms must be a positive integer")
        if isinstance(max_candidates, bool) or int(max_candidates) != max_candidates or max_candidates < 1:
            raise ValueError("max_candidates must be a positive integer")
        if max_normalized_rmse <= 0 or max_coefficient_relative_drift < 0:
            raise ValueError("validation tolerances must be positive/non-negative")
        if not 0 < min_uncertainty_coverage <= 1:
            raise ValueError("min_uncertainty_coverage must be in (0, 1]")
        self.max_terms = int(max_terms)
        self.max_candidates = int(max_candidates)
        self.max_normalized_rmse = float(max_normalized_rmse)
        self.max_coefficient_relative_drift = float(max_coefficient_relative_drift)
        self.min_uncertainty_coverage = float(min_uncertainty_coverage)
        self.last_search_summary = {"complete": False, "evaluated_supports": 0}

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        if not isinstance(problem.get("target_unit"), str) or not problem["target_unit"].strip():
            raise ValueError("target_unit must state the measured property unit")
        features, target = _samples(problem, "train")
        max_terms = min(self.max_terms, len(_FEATURES))
        total = sum(math.comb(len(_FEATURES), size) for size in range(1, max_terms + 1))
        cap = min(self.max_candidates, budget.max_candidates)
        self.last_search_summary = {
            "complete": False, "feature_count": len(_FEATURES), "total_supports": total,
            "evaluated_supports": 0, "max_terms": max_terms,
        }
        started = time.monotonic()
        emitted = 0
        for size in range(1, max_terms + 1):
            for indices_tuple in combinations(range(len(_FEATURES)), size):
                if emitted >= cap or time.monotonic() - started >= budget.time_limit_seconds:
                    return
                self.last_search_summary["evaluated_supports"] += 1
                indices = np.asarray(indices_tuple, dtype=int)
                centers = np.mean(features[:, indices], axis=0)
                scales = np.std(features[:, indices], axis=0)
                scales[scales <= 1e-12] = 1.0
                fit = _fit_fixed(features, target, indices, centers, scales)
                if fit is None:
                    continue
                coefficients, residual_std, covariance = fit
                payload = {
                    "feature_indices": list(indices_tuple),
                    "features": [_FEATURES[index] for index in indices_tuple],
                    "feature_units": {name: _FEATURE_UNITS[name] for name in _FEATURES},
                    "target_unit": problem["target_unit"],
                    "normalization": {
                        "centers": centers.tolist(), "scales": scales.tolist(),
                        "explanatory_variables_after_normalization": "dimensionless z-scores",
                    },
                    "centers": centers.tolist(), "scales": scales.tolist(),
                    "coefficients": coefficients.tolist(),
                    "coefficient_units": [problem["target_unit"]] * len(coefficients),
                    "coefficient_covariance": covariance.tolist(),
                    "residual_std": residual_std,
                    "equation": (
                        f"property[{problem['target_unit']}] = {coefficients[0]:.10g} "
                        + " ".join(
                            f"+ ({coefficients[i+1]:.10g})*zscore({name})"
                            for i, name in enumerate(_FEATURES[index] for index in indices_tuple)
                        )
                    ),
                }
                identity = sha256(repr((indices_tuple, np.round(coefficients, 10).tolist())).encode()).hexdigest()[:16]
                yield ScientificCandidate(
                    candidate_id=f"materials-sparse-{identity}", payload=payload,
                    proposer="periodic-structure-descriptor-sparse-support-enumeration",
                    resource_usage={
                        "selected_descriptors": size, "structure_count": len(target),
                        "memory_bytes": int(features.nbytes + target.nbytes + covariance.nbytes),
                    },
                    metadata={"features": payload["features"], "target_unit": problem["target_unit"]},
                )
                emitted += 1
        self.last_search_summary["complete"] = (
            self.last_search_summary["evaluated_supports"] == total
        )

    def _physical_check(self, problem, observed, predicted):
        bounds = problem.get("property_bounds")
        if bounds is None:
            return True, None
        if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
            raise ValueError("property_bounds must be [minimum, maximum]")
        lower, upper = float(bounds[0]), float(bounds[1])
        if lower > upper:
            raise ValueError("property_bounds minimum exceeds maximum")
        valid = bool(np.all(observed >= lower) and np.all(observed <= upper)
                     and np.all(predicted >= lower) and np.all(predicted <= upper))
        return valid, [lower, upper]

    def _evaluate(self, problem, prefix, payload, threshold_key):
        features, actual = _samples(problem, prefix)
        predicted, uncertainty = _predict(features, payload)
        rmse, normalised = _normalised_rmse(actual, predicted)
        coverage = float(np.mean(np.abs(actual - predicted) <= 1.96 * uncertainty))
        physical, bounds = self._physical_check(problem, actual, predicted)
        threshold = float(problem.get(threshold_key, self.max_normalized_rmse))
        coverage_min = float(problem.get("min_uncertainty_coverage", self.min_uncertainty_coverage))
        passed = normalised <= threshold and coverage >= coverage_min and physical
        return passed, {
            "rmse": rmse, "normalised_rmse": normalised, "threshold": threshold,
            "interval_coverage_95": coverage, "minimum_interval_coverage": coverage_min,
            "mean_prediction_std": float(np.mean(uncertainty)),
            "property_bounds": bounds, "physical_bounds_pass": physical,
            "sample_count": len(actual),
        }

    def adjudicate(self, problem, candidate, budget):
        try:
            passed, details = self._evaluate(problem, "adjudication", candidate.payload,
                                             "max_normalized_rmse")
        except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
            return Adjudication("UNRESOLVED", "independent-materials-property-referee",
                                f"independent property data or uncertainty check unavailable: {exc}")
        return Adjudication(
            "VALID" if passed else "INVALID",
            "independent-structure-descriptor-evaluation-with-uncertainty-and-physical-bounds",
            "property residual, predictive interval coverage, and declared physical bounds pass"
            if passed else "property residual, uncertainty coverage, or physical bounds failed",
            details,
        )

    def stability(self, problem, candidate, budget):
        splits = problem.get("stability_splits") or []
        if not splits:
            return StageEvidence("stability", "unresolved", "fixed-support-materials-refit",
                                 "independent stability splits are missing")
        payload = candidate.payload
        indices = np.asarray(payload["feature_indices"], dtype=int)
        centers = np.asarray(payload["centers"], dtype=float)
        scales = np.asarray(payload["scales"], dtype=float)
        original = np.asarray(payload["coefficients"], dtype=float)
        drifts = []
        for split in splits:
            try:
                features = np.vstack([_structure_features(row) for row in split["structures"]])
                target = np.asarray(split["properties"], dtype=float).reshape(-1)
                if len(target) != len(features) or not len(target) or not np.isfinite(target).all():
                    raise ValueError("stability properties do not match structures")
                fit = _fit_fixed(features, target, indices, centers, scales)
                if fit is None:
                    return StageEvidence("stability", "failed", "fixed-support-materials-refit",
                                         "candidate support is not identifiable on an independent split")
                fitted = fit[0]
                drifts.append(float(np.max(np.abs(fitted - original)) /
                                    max(1.0, float(np.max(np.abs(original))))))
            except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
                return StageEvidence("stability", "unresolved", "fixed-support-materials-refit",
                                     f"stability split unavailable: {exc}")
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get("max_coefficient_relative_drift",
                                      self.max_coefficient_relative_drift))
        passed = maximum <= threshold
        return StageEvidence(
            "stability", "passed" if passed else "failed",
            "refit fixed symbolic support on independent crystal structures",
            "coefficients are stable" if passed else "coefficient drift exceeds tolerance",
            {"max_relative_drift": maximum, "threshold": threshold, "split_drifts": drifts},
        )

    def _holdout_stage(self, problem, candidate, stage, prefix, threshold_key):
        try:
            passed, details = self._evaluate(problem, prefix, candidate.payload, threshold_key)
        except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
            return StageEvidence(stage, "unresolved", "frozen-materials-structure-property-referee",
                                 f"independent {prefix} data unavailable: {exc}")
        return StageEvidence(
            stage, "passed" if passed else "failed",
            "frozen sparse property equation with predictive intervals and physical-bound checks",
            "frozen structure/property predictions pass" if passed
            else "frozen property residual, interval coverage, or physical bounds failed",
            details,
        )

    def forward_test(self, problem, candidate, budget):
        return self._holdout_stage(problem, candidate, "forward_test", "forward",
                                   "forward_max_normalized_rmse")

    def replicate(self, problem, candidate, budget):
        return self._holdout_stage(problem, candidate, "replication", "replication",
                                   "replication_max_normalized_rmse")
