"""Generalized Lotka-Volterra population model discovery.

This adapter uses the ecological structure dN_i/dt = N_i(r_i + A_i N),
not an unrestricted polynomial vector field. Its independent referee checks
per-capita residuals, extinction invariance, optional ecological sign priors,
non-negative abundance rollouts, and replication.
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


def _dataset(problem: Mapping[str, Any], prefix: str):
    x_key, dx_key = f"n_{prefix}", f"dn_{prefix}"
    if x_key not in problem or dx_key not in problem:
        raise KeyError(f"population problem requires {x_key} and {dx_key}")
    abundance = np.asarray(problem[x_key], dtype=float)
    derivative = np.asarray(problem[dx_key], dtype=float)
    if abundance.ndim != 2 or derivative.shape != abundance.shape or len(abundance) == 0:
        raise ValueError(f"{prefix} abundances and derivatives must be matching non-empty 2-D arrays")
    if not np.isfinite(abundance).all() or not np.isfinite(derivative).all() or np.min(abundance) < 0:
        raise ValueError(f"{prefix} data must be finite with non-negative abundances")
    return abundance, derivative


def _interaction_library(problem, dimension):
    raw = problem.get("interaction_candidates")
    if raw is None:
        if dimension > 4:
            raise ValueError("provide interaction_candidates when there are more than four populations")
        raw = [(i, j) for i in range(dimension) for j in range(dimension)]
    edges = []
    for item in raw:
        if len(item) != 2:
            raise ValueError("each interaction candidate must be a (target, source) pair")
        target, source = item
        if (isinstance(target, bool) or isinstance(source, bool) or int(target) != target
                or int(source) != source or not 0 <= target < dimension or not 0 <= source < dimension):
            raise ValueError("interaction indices are outside the population dimensions")
        edge = (int(target), int(source))
        if edge not in edges:
            edges.append(edge)
    return tuple(edges)


def _fit_glv(abundance, derivative, edges, epsilon):
    dimension = abundance.shape[1]
    rows, targets = [], []
    for target in range(dimension):
        if np.any((abundance[:, target] <= epsilon) & (np.abs(derivative[:, target]) > epsilon)):
            return None
        mask = abundance[:, target] > epsilon
        for row_index in np.flatnonzero(mask):
            row = np.zeros(dimension + len(edges), dtype=float)
            row[target] = 1.0
            for edge_index, (edge_target, source) in enumerate(edges):
                if edge_target == target:
                    row[dimension + edge_index] = abundance[row_index, source]
            rows.append(row)
            targets.append(derivative[row_index, target] / abundance[row_index, target])
    if not rows:
        return None
    design = np.asarray(rows, dtype=float)
    target = np.asarray(targets, dtype=float)
    if len(target) < design.shape[1]:
        return None
    coefficients, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank < design.shape[1] or not np.isfinite(coefficients).all():
        return None
    return coefficients


def _predict_independently(abundance, payload):
    growth = np.asarray(payload["growth_rates"], dtype=float)
    result = np.empty_like(abundance, dtype=float)
    for sample, state in enumerate(abundance):
        for target in range(len(growth)):
            per_capita = float(growth[target])
            for edge, coefficient in zip(payload["interactions"], payload["interaction_coefficients"]):
                if int(edge[0]) == target:
                    per_capita += float(coefficient) * float(state[int(edge[1])])
            result[sample, target] = float(state[target]) * per_capita
    return result


def _normalised_rmse(actual, predicted):
    # Error relative to the spread of the observations, not to their magnitude.
    return normalised_rmse(actual, predicted)


def _rk4(rhs, initial, times, epsilon):
    state = np.asarray(initial, dtype=float).copy()
    if np.min(state) < -epsilon:
        raise ValueError("initial abundance is negative")
    states = [state.copy()]
    for left, right in zip(times[:-1], times[1:]):
        step = float(right - left)
        if step <= 0:
            raise ValueError("trajectory times must be strictly increasing")
        k1 = rhs(state)
        k2 = rhs(state + 0.5 * step * k1)
        k3 = rhs(state + 0.5 * step * k2)
        k4 = rhs(state + step * k3)
        state = state + (step / 6.0) * (k1 + 2*k2 + 2*k3 + k4)
        if not np.isfinite(state).all() or np.min(state) < -epsilon:
            raise ValueError("predicted population left the non-negative state domain")
        states.append(state.copy())
    return np.asarray(states)


class GeneralizedLotkaVolterraAdapter:
    """Infer sparse per-capita interaction equations for population abundances.

    Training uses n_train/dn_train. Independent checks use n_adjudication/
    dn_adjudication, stability_splits=[{n, dn}, ...], and frozen trajectory
    lists trajectories_forward / trajectories_replication. A trajectory is
    {t, n0, abundances}. Optional interaction_signs maps "i,j" to positive,
    nonnegative, negative, or nonpositive when justified by domain knowledge.

    Every interaction must earn its place (added 7 December 2026). With the
    interaction left out and the rest refitted on the training split, the
    predicted rates of change must get worse by more than
    ``min_term_rmse_gain`` for at least one population, and must not get
    better for all populations together; this is required on the adjudication
    split and on every stability split (``scientific_search.term_support``).
    Without the rule noisy data validated the true interaction graph together
    with the same graph plus an interaction that is not there
    (docs/check_6bbdc0d.md, second round).
    """

    domain_id = "ecological-population-dynamics"
    uniqueness_supported = False

    def __init__(self, *, max_interactions=4, max_normalized_rmse=0.03,
                 max_coefficient_relative_drift=0.5, boundary_tolerance=1e-9,
                 min_term_rmse_gain=0.05):
        if isinstance(max_interactions, bool) or int(max_interactions) != max_interactions or max_interactions < 0:
            raise ValueError("max_interactions must be a non-negative integer")
        if max_normalized_rmse <= 0 or max_coefficient_relative_drift < 0 or boundary_tolerance <= 0:
            raise ValueError("validation thresholds must be positive/non-negative")
        if not (math.isfinite(min_term_rmse_gain) and min_term_rmse_gain >= 0):
            raise ValueError("min_term_rmse_gain must be a finite non-negative number")
        self.min_term_rmse_gain = float(min_term_rmse_gain)
        self.max_interactions = int(max_interactions)
        self.max_normalized_rmse = float(max_normalized_rmse)
        self.max_coefficient_relative_drift = float(max_coefficient_relative_drift)
        self.boundary_tolerance = float(boundary_tolerance)
        self.last_search_summary = {"complete": False, "evaluated_subsets": 0}

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        abundance, derivative = _dataset(problem, "train")
        dimension = abundance.shape[1]
        if dimension < 1:
            raise ValueError("at least one population is required")
        names = tuple(problem.get("population_names", [f"N{i}" for i in range(dimension)]))
        if len(names) != dimension or len(set(names)) != dimension or any(not str(x).strip() for x in names):
            raise ValueError("population_names must be distinct and non-empty")
        library = _interaction_library(problem, dimension)
        if len(library) > 20:
            raise ValueError("interaction library exceeds the bounded 20-edge limit")
        max_size = min(self.max_interactions, len(library))
        total = sum(math.comb(len(library), size) for size in range(max_size + 1))
        epsilon = float(problem.get("boundary_tolerance", self.boundary_tolerance))
        self.last_search_summary = {"complete": False, "interaction_candidates": len(library),
                                    "total_subsets": total, "evaluated_subsets": 0}
        started = time.monotonic()
        emitted = 0
        for size in range(max_size + 1):
            for selected in combinations(library, size):
                if emitted >= budget.max_candidates or time.monotonic() - started >= budget.time_limit_seconds:
                    return
                self.last_search_summary["evaluated_subsets"] += 1
                fitted = _fit_glv(abundance, derivative, selected, epsilon)
                if fitted is None:
                    continue
                if size and np.any(np.abs(fitted[dimension:]) <= 1e-10):
                    continue
                payload = {
                    "population_names": list(names),
                    "growth_rates": fitted[:dimension].tolist(),
                    "interactions": [list(edge) for edge in selected],
                    "interaction_coefficients": fitted[dimension:].tolist(),
                }
                identity = sha256(repr((payload["interactions"], np.round(fitted, 10).tolist())).encode()).hexdigest()[:16]
                yield ScientificCandidate(
                    candidate_id=f"glv-{identity}", payload=payload,
                    proposer="bounded-generalized-lotka-volterra-support-search",
                    resource_usage={"interaction_count": size, "population_count": dimension,
                                    "memory_bytes": int(abundance.nbytes + derivative.nbytes + (len(abundance)*dimension*(dimension+size)*8))},
                    metadata={"model_family": "generalized-lotka-volterra", "population_count": dimension},
                )
                emitted += 1
        self.last_search_summary["complete"] = self.last_search_summary["evaluated_subsets"] == total

    def _boundary_violation(self, abundance, derivative, epsilon):
        mask = abundance <= epsilon
        return float(np.max(np.abs(derivative[mask]))) if np.any(mask) else 0.0

    def _sign_violation(self, problem, payload):
        signs = problem.get("interaction_signs", {})
        for edge, coefficient in zip(payload["interactions"], payload["interaction_coefficients"]):
            key = f"{edge[0]},{edge[1]}"
            rule = signs.get(key)
            value = float(coefficient)
            if rule == "positive" and value <= 0 or rule == "nonnegative" and value < 0:
                return key
            if rule == "negative" and value >= 0 or rule == "nonpositive" and value > 0:
                return key
            if rule not in (None, "positive", "nonnegative", "negative", "nonpositive"):
                raise ValueError(f"unknown interaction sign rule for {key}")
        return None

    def adjudicate(self, problem, candidate, budget):
        try:
            abundance, derivative = _dataset(problem, "adjudication")
            epsilon = float(problem.get("boundary_tolerance", self.boundary_tolerance))
            sign_failure = self._sign_violation(problem, candidate.payload)
        except (KeyError, ValueError, TypeError):
            return Adjudication("UNRESOLVED", "ecological-per-capita-referee", "adjudication data or sign constraints unavailable/invalid")
        if abundance.shape[1] != len(candidate.payload["population_names"]):
            return Adjudication("INVALID", "population-dimension-check", "population dimension changed")
        predicted = _predict_independently(abundance, candidate.payload)
        rmse, normalised = _normalised_rmse(derivative, predicted)
        boundary_error = self._boundary_violation(abundance, derivative, epsilon)
        threshold = float(problem.get("max_normalized_rmse", self.max_normalized_rmse))
        method = "independent-per-capita-equation-plus-extinction-invariant"
        details = {"rmse": rmse, "normalised_rmse": normalised, "threshold": threshold,
                   "max_extinction_boundary_derivative": boundary_error,
                   "boundary_tolerance": epsilon, "sign_constraint_failure": sign_failure}
        if not (normalised <= threshold and boundary_error <= epsilon and sign_failure is None):
            return Adjudication("INVALID", method, "ecological residual or invariant failed", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            redundant, records = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_interaction(problem, candidate, epsilon),
                [(abundance, derivative)], gain=gain)
            details["term_support"] = records[0]
        except (KeyError, ValueError, TypeError) as exc:
            return Adjudication("UNRESOLVED", method, f"the term-support check could not be run: {exc}", details)
        if redundant:
            return Adjudication("INVALID", method,
                                "an interaction can be removed without losing held-out accuracy: " + ", ".join(redundant),
                                details)
        return Adjudication("VALID", method,
                            "derivative fit, extinction boundary, and sign constraints pass and every interaction helps",
                            details)

    def _term_gain(self, problem):
        return float(problem.get("min_term_rmse_gain", self.min_term_rmse_gain))

    def _without_each_interaction(self, problem, candidate, epsilon):
        """The model refitted on the training split without each interaction in turn: (name, model or None)."""
        payload = candidate.payload
        edges = [tuple(int(v) for v in edge) for edge in payload["interactions"]]
        names = [str(name) for name in payload["population_names"]]
        dimension = len(names)
        n_train, dn_train = _dataset(problem, "train")
        models = []
        for position, (target, source) in enumerate(edges):
            rest = edges[:position] + edges[position + 1:]
            fitted = _fit_glv(n_train, dn_train, tuple(rest), epsilon)
            models.append((f"{names[source]} on {names[target]}", None if fitted is None else {
                "growth_rates": fitted[:dimension], "interactions": rest,
                "interaction_coefficients": fitted[dimension:]}))
        return models

    def stability(self, problem, candidate, budget):
        splits = problem.get("stability_splits") or []
        if not splits:
            return StageEvidence("stability", "unresolved", "fixed-interaction-refit", "no independent stability splits supplied")
        edges = tuple(tuple(int(v) for v in edge) for edge in candidate.payload["interactions"])
        original = np.asarray([*candidate.payload["growth_rates"], *candidate.payload["interaction_coefficients"]], dtype=float)
        denominator = max(1.0, float(np.max(np.abs(original))))
        drifts, held_out = [], []
        epsilon = float(problem.get("boundary_tolerance", self.boundary_tolerance))
        for split in splits:
            try:
                abundance, derivative = np.asarray(split["n"], dtype=float), np.asarray(split["dn"], dtype=float)
                if abundance.ndim != 2 or derivative.shape != abundance.shape or not np.isfinite(abundance).all() or not np.isfinite(derivative).all() or np.min(abundance) < 0:
                    raise ValueError("malformed stability arrays")
                fitted = _fit_glv(abundance, derivative, edges, epsilon)
                if fitted is None:
                    return StageEvidence("stability", "failed", "fixed-interaction-refit", "interaction support is unidentifiable or violates extinction invariance")
                drifts.append(float(np.max(np.abs(fitted - original)) / denominator))
                held_out.append((abundance, derivative))
            except (KeyError, ValueError, TypeError):
                return StageEvidence("stability", "unresolved", "fixed-interaction-refit", "one or more stability splits are malformed")
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get("max_coefficient_relative_drift", self.max_coefficient_relative_drift))
        method = "refit fixed ecological interaction graph on independent observations"
        details = {"max_relative_drift": maximum, "threshold": threshold, "split_drifts": drifts}
        if not maximum <= threshold:
            return StageEvidence("stability", "failed", method, "ecological coefficient drift exceeds tolerance", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            unsupported, details["term_support_by_split"] = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_interaction(problem, candidate, epsilon),
                held_out, gain=gain)
        except (KeyError, ValueError, TypeError) as exc:
            return StageEvidence("stability", "unresolved", method, f"the term-support check could not be run: {exc}", details)
        if unsupported:
            return StageEvidence("stability", "failed", method,
                                 "an interaction does not help on an independent split: " + ", ".join(unsupported), details)
        return StageEvidence("stability", "passed", method,
                             "growth and interaction coefficients stable and every interaction helps on every split", details)

    def _trajectory_stage(self, problem, candidate, stage, key, threshold_key):
        trajectories = problem.get(key) or []
        if not trajectories:
            return StageEvidence(stage, "unresolved", "frozen-positive-abundance-rk4", f"{key} is missing")
        epsilon = float(problem.get("boundary_tolerance", self.boundary_tolerance))
        actual_all, predicted_all = [], []
        try:
            for item in trajectories:
                times = np.asarray(item["t"], dtype=float)
                initial = np.asarray(item["n0"], dtype=float)
                actual = np.asarray(item["abundances"], dtype=float)
                dimension = len(candidate.payload["population_names"])
                if times.ndim != 1 or len(times) < 2 or initial.shape != (dimension,) or actual.shape != (len(times), dimension):
                    raise ValueError("trajectory dimensions are invalid")
                if not np.isfinite(times).all() or not np.isfinite(initial).all() or not np.isfinite(actual).all() or np.min(actual) < -epsilon:
                    raise ValueError("trajectory has non-finite or negative abundances")
                predicted = _rk4(lambda state: _predict_independently(state[None, :], candidate.payload)[0], initial, times, epsilon)
                actual_all.append(actual)
                predicted_all.append(predicted)
            actual_matrix, predicted_matrix = np.vstack(actual_all), np.vstack(predicted_all)
            rmse, normalised = _normalised_rmse(actual_matrix, predicted_matrix)
        except (KeyError, ValueError, TypeError, FloatingPointError) as exc:
            return StageEvidence(stage, "failed", "frozen-positive-abundance-rk4", f"population rollout failed: {exc}")
        threshold = float(problem.get(threshold_key, self.max_normalized_rmse))
        passed = normalised <= threshold
        return StageEvidence(stage, "passed" if passed else "failed", "frozen-positive-abundance-rk4-plus-extinction-invariance",
                             "non-negative population rollout within tolerance" if passed else "population rollout error exceeds tolerance",
                             {"rmse": rmse, "normalised_rmse": normalised, "threshold": threshold,
                              "trajectory_count": len(trajectories), "minimum_predicted_abundance": float(np.min(predicted_matrix))})

    def forward_test(self, problem, candidate, budget):
        return self._trajectory_stage(problem, candidate, "forward_test", "trajectories_forward", "forward_max_normalized_rmse")

    def replicate(self, problem, candidate, budget):
        return self._trajectory_stage(problem, candidate, "replication", "trajectories_replication", "replication_max_normalized_rmse")
