"""Sparse polynomial vector-field discovery with trajectory-level validation.

This adapter targets deterministic, autonomous first-order systems x' = f(x).
Training derivative observations generate hypotheses; separate derivative and
trajectory splits adjudicate, test stability, evaluate frozen rollouts, and
replicate. It is a bounded model class, not a universal dynamics solver.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import chain, combinations, combinations_with_replacement, islice
import math
import time
from typing import Any, Mapping

import numpy as np

from scientific_search import (Adjudication, ScientificBudget, ScientificCandidate, StageEvidence,
                               normalised_rmse, term_support_on_splits)


def _dataset(problem: Mapping[str, Any], prefix: str):
    x_key, dx_key = f"x_{prefix}", f"dx_{prefix}"
    if x_key not in problem or dx_key not in problem:
        raise KeyError(f"dynamics problem requires {x_key} and {dx_key}")
    x = np.asarray(problem[x_key], dtype=float)
    dx = np.asarray(problem[dx_key], dtype=float)
    if x.ndim != 2 or dx.shape != x.shape or len(x) == 0:
        raise ValueError(f"{prefix} states and derivatives must be matching non-empty 2-D arrays")
    if not np.isfinite(x).all() or not np.isfinite(dx).all():
        raise ValueError(f"{prefix} data must be finite")
    return x, dx


def _terms(n_states: int, degree: int, limit: int):
    terms = chain.from_iterable(
        combinations_with_replacement(range(n_states), order)
        for order in range(1, degree + 1)
    )
    return tuple(islice(terms, limit))


def _term_count(n_states: int, degree: int):
    return sum(math.comb(n_states + order - 1, order) for order in range(1, degree + 1))


def _design(x: np.ndarray, selected):
    columns = [np.prod(x[:, term], axis=1) for term in selected]
    return np.column_stack([np.ones(len(x)), *columns])


def _fit(x, dx, selected):
    matrix = _design(x, selected)
    if matrix.shape[1] > len(x):
        return None
    coefficients, _, rank, _ = np.linalg.lstsq(matrix, dx, rcond=None)
    if rank < matrix.shape[1] or not np.isfinite(coefficients).all():
        return None
    return coefficients


def _predict_independently(x, payload):
    """Evaluate symbolic terms without calling the proposer's design builder."""
    coefficients = np.asarray(payload["coefficients"], dtype=float)
    output = np.repeat(coefficients[0:1, :], len(x), axis=0)
    for row, term in enumerate(payload["terms"], start=1):
        monomial = np.ones(len(x), dtype=float)
        for variable in term:
            monomial *= x[:, int(variable)]
        output += monomial[:, None] * coefficients[row][None, :]
    return output


def _normalised_rmse(actual, predicted):
    # Error relative to the spread of the observations, not to their magnitude.
    return normalised_rmse(actual, predicted)


def _rk4(rhs, initial, times):
    state = np.asarray(initial, dtype=float).copy()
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
        if not np.isfinite(state).all():
            raise FloatingPointError("trajectory integration became non-finite")
        states.append(state.copy())
    return np.asarray(states)


class PolynomialDynamicsAdapter:
    """Discover autonomous polynomial vector fields from state/derivative data.

    Required data keys are x_train/dx_train, x_adjudication/dx_adjudication,
    stability_splits=[{x, dx}, ...], trajectories_forward, and
    trajectories_replication. Each trajectory is {t, x0, states}; states are
    frozen reference trajectories and are never used for coefficient fitting.

    Every term must earn its place (added 7 December 2026). With the term left
    out and the rest refitted on the training split, the predicted derivatives
    must get worse by more than ``min_term_rmse_gain`` for at least one state,
    and must not get better for all states together; this is required on the
    adjudication split and on every stability split
    (``scientific_search.term_support``). Without the rule a true vector field
    was validated together with every candidate that adds a term to it, on
    exact and on noisy data alike (docs/check_6bbdc0d.md, second round).
    """

    domain_id = "dynamical-systems-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_degree=2, max_terms=4, max_basis_terms=128,
                 max_normalized_rmse=0.03, max_coefficient_relative_drift=0.5,
                 min_term_rmse_gain=0.05):
        if isinstance(max_degree, bool) or int(max_degree) != max_degree or max_degree < 1:
            raise ValueError("max_degree must be a positive integer")
        if isinstance(max_terms, bool) or int(max_terms) != max_terms or max_terms < 0:
            raise ValueError("max_terms must be a non-negative integer")
        if isinstance(max_basis_terms, bool) or int(max_basis_terms) != max_basis_terms or max_basis_terms < 1:
            raise ValueError("max_basis_terms must be a positive integer")
        if max_normalized_rmse <= 0 or max_coefficient_relative_drift < 0:
            raise ValueError("validation thresholds must be positive/non-negative")
        if not (math.isfinite(min_term_rmse_gain) and min_term_rmse_gain >= 0):
            raise ValueError("min_term_rmse_gain must be a finite non-negative number")
        self.min_term_rmse_gain = float(min_term_rmse_gain)
        self.max_degree = int(max_degree)
        self.max_terms = int(max_terms)
        self.max_basis_terms = int(max_basis_terms)
        self.max_normalized_rmse = float(max_normalized_rmse)
        self.max_coefficient_relative_drift = float(max_coefficient_relative_drift)
        self.last_search_summary = {"complete": False, "evaluated_subsets": 0}

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        x, dx = _dataset(problem, "train")
        dimension = x.shape[1]
        if dimension < 1:
            raise ValueError("at least one state variable is required")
        names = tuple(problem.get("state_names", [f"x{i}" for i in range(dimension)]))
        if len(names) != dimension or any(not str(name).strip() for name in names):
            raise ValueError("state_names must contain one non-empty name per state")
        total_basis = _term_count(dimension, self.max_degree)
        basis = _terms(dimension, self.max_degree, self.max_basis_terms)
        truncated = total_basis > len(basis)
        max_selected = min(self.max_terms, len(basis), max(0, len(x) - 1))
        total_subsets = sum(math.comb(len(basis), k) for k in range(max_selected + 1))
        self.last_search_summary = {
            "complete": False, "total_subsets": total_subsets,
            "evaluated_subsets": 0, "basis_terms": len(basis),
            "total_basis_terms": total_basis, "basis_truncated": truncated,
        }
        started = time.monotonic()
        emitted = 0
        for size in range(max_selected + 1):
            for selected in combinations(basis, size):
                if emitted >= budget.max_candidates or time.monotonic() - started >= budget.time_limit_seconds:
                    return
                self.last_search_summary["evaluated_subsets"] += 1
                fitted = _fit(x, dx, selected)
                if fitted is None:
                    continue
                payload = {
                    "terms": [list(term) for term in selected],
                    "coefficients": fitted.tolist(),
                    "state_names": list(names),
                }
                identity = sha256(repr((payload["terms"], np.round(fitted, 10).tolist())).encode()).hexdigest()[:16]
                matrix_bytes = _design(x, selected).nbytes
                yield ScientificCandidate(
                    candidate_id=f"vector-field-{identity}", payload=payload,
                    proposer="bounded-polynomial-vector-field-search",
                    resource_usage={"equation_terms": len(selected), "basis_terms": len(basis),
                                    "memory_bytes": int(x.nbytes + dx.nbytes + matrix_bytes)},
                    metadata={"state_dimension": dimension, "degree": max((len(t) for t in selected), default=0)},
                )
                emitted += 1
        self.last_search_summary["complete"] = (
            not truncated and self.last_search_summary["evaluated_subsets"] == total_subsets
        )

    def adjudicate(self, problem, candidate, budget):
        try:
            x, dx = _dataset(problem, "adjudication")
        except (KeyError, ValueError):
            return Adjudication("UNRESOLVED", "independent-vector-field-evaluation", "adjudication derivative split unavailable")
        if x.shape[1] != len(candidate.payload["state_names"]):
            return Adjudication("INVALID", "state-dimension-check", "state dimension changed between discovery and adjudication")
        predicted = _predict_independently(x, candidate.payload)
        rmse, normalised = _normalised_rmse(dx, predicted)
        threshold = float(problem.get("max_normalized_rmse", self.max_normalized_rmse))
        method = "independent-termwise-vector-field-referee"
        details = {"rmse": rmse, "normalised_rmse": normalised, "threshold": threshold, "samples": len(x)}
        if not normalised <= threshold:          # NaN on either side is refused
            return Adjudication("INVALID", method, "held-out derivative residual exceeds tolerance", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            redundant, records = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_term(problem, candidate),
                [(x, dx)], gain=gain)
            details["term_support"] = records[0]
        except (KeyError, ValueError, TypeError) as exc:
            return Adjudication("UNRESOLVED", method, f"the term-support check could not be run: {exc}", details)
        if redundant:
            return Adjudication("INVALID", method,
                                "a term can be removed without losing held-out accuracy: " + ", ".join(redundant), details)
        return Adjudication("VALID", method, "held-out derivative residual within tolerance and every term helps", details)

    def _term_gain(self, problem):
        return float(problem.get("min_term_rmse_gain", self.min_term_rmse_gain))

    def _without_each_term(self, problem, candidate):
        """The vector field refitted on the training split without each term in turn: (name, model or None)."""
        terms = [tuple(int(v) for v in term) for term in candidate.payload["terms"]]
        names = [str(name) for name in candidate.payload["state_names"]]
        x_train, dx_train = _dataset(problem, "train")
        models = []
        for position, term in enumerate(terms):
            rest = terms[:position] + terms[position + 1:]
            fitted = _fit(x_train, dx_train, rest)
            models.append(("*".join(names[v] for v in term),
                           None if fitted is None else {"terms": rest, "coefficients": fitted}))
        return models

    def stability(self, problem, candidate, budget):
        splits = problem.get("stability_splits") or []
        if not splits:
            return StageEvidence("stability", "unresolved", "fixed-support-refit", "no independent stability splits supplied")
        terms = tuple(tuple(int(v) for v in term) for term in candidate.payload["terms"])
        original = np.asarray(candidate.payload["coefficients"], dtype=float)
        denominator = max(1.0, float(np.max(np.abs(original))))
        drifts, held_out = [], []
        for split in splits:
            try:
                x, dx = np.asarray(split["x"], dtype=float), np.asarray(split["dx"], dtype=float)
                if x.ndim != 2 or dx.shape != x.shape or x.shape[1] != original.shape[1] or not np.isfinite(x).all() or not np.isfinite(dx).all():
                    raise ValueError("malformed stability arrays")
                fitted = _fit(x, dx, terms)
                if fitted is None:
                    return StageEvidence("stability", "failed", "fixed-support-refit", "candidate support is rank-deficient on a stability split")
                drifts.append(float(np.max(np.abs(fitted - original)) / denominator))
                held_out.append((x, dx))
            except (KeyError, ValueError, TypeError):
                return StageEvidence("stability", "unresolved", "fixed-support-refit", "one or more stability splits are missing or malformed")
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get("max_coefficient_relative_drift", self.max_coefficient_relative_drift))
        method = "refit fixed vector-field support on independent samples"
        details = {"max_relative_drift": maximum, "threshold": threshold, "split_drifts": drifts}
        if not maximum <= threshold:
            return StageEvidence("stability", "failed", method, "coefficient drift exceeds tolerance", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            unsupported, details["term_support_by_split"] = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_term(problem, candidate),
                held_out, gain=gain)
        except (KeyError, ValueError, TypeError) as exc:
            return StageEvidence("stability", "unresolved", method, f"the term-support check could not be run: {exc}", details)
        if unsupported:
            return StageEvidence("stability", "failed", method,
                                 "a term does not help on an independent split: " + ", ".join(unsupported), details)
        return StageEvidence("stability", "passed", method,
                             "coefficient drift within tolerance and every term helps on every split", details)

    def _trajectory_stage(self, problem, candidate, stage, key, threshold_key):
        trajectories = problem.get(key) or []
        if not trajectories:
            return StageEvidence(stage, "unresolved", "frozen-rk4-trajectory-validation", f"{key} is missing")
        payload = candidate.payload
        dimension = len(payload["state_names"])
        total_actual, total_predicted = [], []
        try:
            for item in trajectories:
                times = np.asarray(item["t"], dtype=float)
                initial = np.asarray(item["x0"], dtype=float)
                actual = np.asarray(item["states"], dtype=float)
                if times.ndim != 1 or len(times) < 2 or initial.shape != (dimension,) or actual.shape != (len(times), dimension):
                    raise ValueError("trajectory dimensions are invalid")
                if not np.isfinite(times).all() or not np.isfinite(initial).all() or not np.isfinite(actual).all():
                    raise ValueError("trajectory contains non-finite values")
                predicted = _rk4(lambda state: _predict_independently(state[None, :], payload)[0], initial, times)
                total_actual.append(actual)
                total_predicted.append(predicted)
            actual_all = np.vstack(total_actual)
            predicted_all = np.vstack(total_predicted)
            rmse, normalised = _normalised_rmse(actual_all, predicted_all)
        except (KeyError, ValueError, TypeError, FloatingPointError) as exc:
            return StageEvidence(stage, "failed", "frozen-rk4-trajectory-validation", f"trajectory validation failed: {exc}")
        threshold = float(problem.get(threshold_key, self.max_normalized_rmse))
        passed = normalised <= threshold
        return StageEvidence(stage, "passed" if passed else "failed", "frozen-rk4-trajectory-validation",
                             "unseen trajectory rollout within tolerance" if passed else "unseen trajectory rollout exceeds tolerance",
                             {"rmse": rmse, "normalised_rmse": normalised, "threshold": threshold,
                              "trajectory_count": len(trajectories), "state_count": len(actual_all)})

    def forward_test(self, problem, candidate, budget):
        return self._trajectory_stage(problem, candidate, "forward_test", "trajectories_forward", "forward_max_normalized_rmse")

    def replicate(self, problem, candidate, budget):
        return self._trajectory_stage(problem, candidate, "replication", "trajectories_replication", "replication_max_normalized_rmse")
