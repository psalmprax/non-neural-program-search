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

from scientific_search import (Adjudication, ScientificBudget, ScientificCandidate, StageEvidence,
                               normalised_rmse, term_support_on_splits)


from materials_features import (
    _ELEMENT, _FEATURES, _FEATURE_UNITS, _AMU_ANGSTROM3_TO_G_CM3,
    structure_features as _structure_features,
    referee_structure_features as _referee_structure_features,
)


def _samples(problem, prefix, *, independent=False):
    key, target_key = f"samples_{prefix}", f"properties_{prefix}"
    if key not in problem or target_key not in problem:
        raise KeyError(f"materials problem requires {key} and {target_key}")
    structures = list(problem[key])
    target = np.asarray(problem[target_key], dtype=float).reshape(-1)
    if not structures or len(structures) != len(target) or not np.isfinite(target).all():
        raise ValueError(f"{prefix} structures and properties must be matching, finite, non-empty data")
    descriptor = _referee_structure_features if independent else _structure_features
    features = np.vstack([descriptor(item) for item in structures])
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
    # Error relative to the spread of the observations, not to their magnitude.
    return normalised_rmse(actual, predicted)


def _predict_linear(features, model):
    """Prediction of a fitted sparse equation given as (feature indices, centers, scales, coefficients)."""
    indices, centers, scales, coefficients = model
    return _design(features, indices, centers, scales) @ coefficients


class MaterialsStructurePropertyAdapter:
    """Discover sparse property relationships from periodic structure graphs.

    Problem keys use samples_{train,adjudication,forward,replication} and
    properties_{train,adjudication,forward,replication}. Each sample is a
    structure with species, fractional_positions, and a 3x3 lattice. The
    required target_unit is metadata for the measured property. All explanatory
    variables are normalized to dimensionless z-scores before fitting, so each
    fitted coefficient has the declared target unit.

    Every descriptor must earn its place (added 7 December 2026). With the
    descriptor left out and the rest refitted on the training split, the
    predicted property must get worse by more than ``min_term_rmse_gain``, on
    the adjudication split and on every stability split
    (``scientific_search.term_support``). Without the rule a true
    one-descriptor relation was validated together with every pair that adds
    a second descriptor to it, ten of them per run (docs/check_6bbdc0d.md,
    second round).
    """

    domain_id = "materials-structure-property-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_terms=3, max_candidates=2000,
                 max_normalized_rmse=0.05, max_coefficient_relative_drift=0.5,
                 min_uncertainty_coverage=0.80, min_term_rmse_gain=0.05):
        if isinstance(max_terms, bool) or int(max_terms) != max_terms or max_terms < 1:
            raise ValueError("max_terms must be a positive integer")
        if isinstance(max_candidates, bool) or int(max_candidates) != max_candidates or max_candidates < 1:
            raise ValueError("max_candidates must be a positive integer")
        if max_normalized_rmse <= 0 or max_coefficient_relative_drift < 0:
            raise ValueError("validation tolerances must be positive/non-negative")
        if not 0 < min_uncertainty_coverage <= 1:
            raise ValueError("min_uncertainty_coverage must be in (0, 1]")
        if not (math.isfinite(min_term_rmse_gain) and min_term_rmse_gain >= 0):
            raise ValueError("min_term_rmse_gain must be a finite non-negative number")
        self.min_term_rmse_gain = float(min_term_rmse_gain)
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
        kind = str(problem.get("property_kind", "generic")).strip().lower()
        strict_positive = {"density", "bulk_modulus", "shear_modulus",
                           "youngs_modulus", "elastic_modulus"}
        non_negative = {"band_gap", "formation_energy_above_hull",
                        "phonon_frequency", "heat_capacity"}
        if bounds is None:
            lower = 0.0 if kind in strict_positive | non_negative else None
            upper = None
        else:
            if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
                raise ValueError("property_bounds must be [minimum, maximum]")
            lower = None if bounds[0] is None else float(bounds[0])
            upper = None if bounds[1] is None else float(bounds[1])
        if lower is not None and upper is not None and lower > upper:
            raise ValueError("property_bounds minimum exceeds maximum")
        valid = np.isfinite(observed).all() and np.isfinite(predicted).all()
        if lower is not None:
            if kind in strict_positive:
                valid = valid and bool(np.all(observed > lower) and np.all(predicted > lower))
            else:
                valid = valid and bool(np.all(observed >= lower) and np.all(predicted >= lower))
        if upper is not None:
            valid = valid and bool(np.all(observed <= upper) and np.all(predicted <= upper))
        return bool(valid), {"minimum": lower, "maximum": upper, "property_kind": kind}

    def _evaluate(self, problem, prefix, payload, threshold_key):
        features, actual = _samples(problem, prefix, independent=True)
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
        method = "independent-structure-descriptor-evaluation-with-uncertainty-and-physical-bounds"
        if not passed:
            return Adjudication("INVALID", method,
                                "property residual, uncertainty coverage, or physical bounds failed", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            model, reduced_models = self._without_each_descriptor(problem, candidate.payload)
            redundant, records = term_support_on_splits(
                _predict_linear, model, reduced_models,
                [_samples(problem, "adjudication", independent=True)], gain=gain)
            details["term_support"] = records[0]
        except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
            return Adjudication("UNRESOLVED", method, f"the term-support check could not be run: {exc}", details)
        if redundant:
            return Adjudication("INVALID", method,
                                "a descriptor can be removed without losing held-out accuracy: " + ", ".join(redundant),
                                details)
        return Adjudication(
            "VALID", method,
            "property residual, predictive interval coverage, and declared physical bounds pass "
            "and every descriptor helps", details)

    def _term_gain(self, problem):
        return float(problem.get("min_term_rmse_gain", self.min_term_rmse_gain))

    def _without_each_descriptor(self, problem, payload):
        """The candidate, and the equation refitted on the training split without each descriptor in turn.

        Models are (feature indices, centers, scales, coefficients) for ``_predict_linear``. The training
        structures are described with the referee's descriptor code, as every other held-out check is.
        """
        indices = np.asarray(payload["feature_indices"], dtype=int)
        centers = np.asarray(payload["centers"], dtype=float)
        scales = np.asarray(payload["scales"], dtype=float)
        model = (indices, centers, scales, np.asarray(payload["coefficients"], dtype=float))
        train_features, train_target = _samples(problem, "train", independent=True)
        reduced_models = []
        for position, name in enumerate(payload["features"]):
            keep = np.arange(len(indices)) != position
            fit = _fit_fixed(train_features, train_target, indices[keep], centers[keep], scales[keep])
            reduced_models.append((str(name), None if fit is None else
                                   (indices[keep], centers[keep], scales[keep], fit[0])))
        return model, reduced_models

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
        drifts, held_out = [], []
        for split in splits:
            try:
                features = np.vstack([_referee_structure_features(row) for row in split["structures"]])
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
                held_out.append((features, target))
            except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
                return StageEvidence("stability", "unresolved", "fixed-support-materials-refit",
                                     f"stability split unavailable: {exc}")
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get("max_coefficient_relative_drift",
                                      self.max_coefficient_relative_drift))
        method = "refit fixed symbolic support on independent crystal structures"
        details = {"max_relative_drift": maximum, "threshold": threshold, "split_drifts": drifts}
        if not maximum <= threshold:
            return StageEvidence("stability", "failed", method, "coefficient drift exceeds tolerance", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            model, reduced_models = self._without_each_descriptor(problem, payload)
            unsupported, details["term_support_by_split"] = term_support_on_splits(
                _predict_linear, model, reduced_models, held_out, gain=gain)
        except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
            return StageEvidence("stability", "unresolved", method,
                                 f"the term-support check could not be run: {exc}", details)
        if unsupported:
            return StageEvidence("stability", "failed", method,
                                 "a descriptor does not help on an independent split: " + ", ".join(unsupported),
                                 details)
        return StageEvidence("stability", "passed", method,
                             "coefficients are stable and every descriptor helps on every split", details)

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
