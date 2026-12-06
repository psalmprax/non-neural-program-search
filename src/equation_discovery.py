"""Sparse polynomial equation-discovery adapter for quantitative science.

The adapter proposes compact symbolic response equations from a bounded
monomial library. Training data are proposal-only. Independent adjudication,
coefficient stability, frozen forward testing, and replication use separate
problem splits. This is a research baseline, not a universal law-discovery
system or a causal inference engine.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import chain, combinations, combinations_with_replacement, islice
import math
import time
from typing import Any, Mapping

import numpy as np

from scientific_search import (
    Adjudication, ScientificBudget, ScientificCandidate, StageEvidence,
)


def _dataset(problem: Mapping[str, Any], prefix: str):
    x_key, y_key = f"x_{prefix}", f"y_{prefix}"
    if x_key not in problem or y_key not in problem:
        raise KeyError(f"equation-discovery problem requires {x_key} and {y_key}")
    x = np.asarray(problem[x_key], dtype=float)
    y = np.asarray(problem[y_key], dtype=float).reshape(-1)
    if x.ndim != 2 or len(x) != len(y) or len(y) == 0:
        raise ValueError(f"{prefix} inputs must be a non-empty 2-D X and matching y")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError(f"{prefix} data must contain only finite values")
    return x, y


def _basis_terms(n_features: int, max_degree: int, limit: int):
    terms = chain.from_iterable(
        combinations_with_replacement(range(n_features), degree)
        for degree in range(1, max_degree + 1)
    )
    return tuple(islice(terms, limit))


def _basis_term_count(n_features: int, max_degree: int):
    return sum(math.comb(n_features + degree - 1, degree)
               for degree in range(1, max_degree + 1))


def _term_name(term, feature_names):
    counts = {}
    for index in term:
        counts[index] = counts.get(index, 0) + 1
    return "*".join(
        feature_names[index] if power == 1
        else f"{feature_names[index]}^{power}"
        for index, power in sorted(counts.items())
    )


def _design_matrix(x, terms):
    columns = [np.prod(x[:, term], axis=1) for term in terms]
    if not columns:
        return np.ones((len(x), 1), dtype=float)
    return np.column_stack([np.ones(len(x), dtype=float), *columns])


def _fit(x, y, terms):
    matrix = _design_matrix(x, terms)
    if matrix.shape[1] > len(y):
        return None
    coefficients, _, rank, _ = np.linalg.lstsq(matrix, y, rcond=None)
    if rank < matrix.shape[1] or not np.isfinite(coefficients).all():
        return None
    return coefficients


def _predict_independently(x, payload):
    """Scalar evaluator deliberately separate from the proposer design matrix."""
    y_hat = np.full(len(x), float(payload["bias"]), dtype=float)
    for coefficient, term in zip(payload["coefficients"], payload["terms"]):
        column = np.ones(len(x), dtype=float)
        for variable in term:
            column *= x[:, int(variable)]
        y_hat += float(coefficient) * column
    return y_hat


def _normalised_rmse(actual, predicted):
    rmse = float(np.sqrt(np.mean(np.square(actual - predicted))))
    scale = max(float(np.std(actual)), float(np.mean(np.abs(actual))), 1e-12)
    return rmse, rmse / scale


def _equation_text(payload, feature_names):
    pieces = [f"{float(payload['bias']):.10g}"]
    for coefficient, term in zip(payload["coefficients"], payload["terms"]):
        pieces.append(f"({float(coefficient):.10g})*{_term_name(term, feature_names)}")
    return "y = " + " + ".join(pieces)


class SparsePolynomialEquationAdapter:
    """Bounded sparse symbolic equation proposer with held-out scientific gates.

    Problem keys:
      x_train, y_train: fit data
      x_adjudication, y_adjudication: independent adjudication set
      stability_splits: list of {x, y} data splits for coefficient stability
      x_forward, y_forward: frozen forward data
      x_replication, y_replication: separate replication data
      feature_names (optional): variable names
      max_normalized_rmse, forward_max_normalized_rmse,
      replication_max_normalized_rmse (optional thresholds)
      max_coefficient_relative_drift (optional stability threshold)
    """

    domain_id = "quantitative-equation-discovery"
    # A bounded polynomial basis cannot establish uniqueness among all possible laws.
    uniqueness_supported = False

    def __init__(self, *, max_degree=2, max_terms=3, max_basis_terms=128,
                 max_normalized_rmse=0.03,
                 max_coefficient_relative_drift=0.50):
        if isinstance(max_degree, bool) or int(max_degree) != max_degree or max_degree < 1:
            raise ValueError("max_degree must be a positive integer")
        if isinstance(max_terms, bool) or int(max_terms) != max_terms or max_terms < 0:
            raise ValueError("max_terms must be a non-negative integer")
        if (isinstance(max_basis_terms, bool) or int(max_basis_terms) != max_basis_terms
                or max_basis_terms < 1):
            raise ValueError("max_basis_terms must be a positive integer")
        if max_normalized_rmse <= 0 or max_coefficient_relative_drift < 0:
            raise ValueError("validation thresholds must be non-negative and RMSE tolerance positive")
        self.max_degree = int(max_degree)
        self.max_terms = int(max_terms)
        self.max_basis_terms = int(max_basis_terms)
        self.max_normalized_rmse = float(max_normalized_rmse)
        self.max_coefficient_relative_drift = float(max_coefficient_relative_drift)
        self.last_search_summary = {
            "complete": False, "total_subsets": 0, "evaluated_subsets": 0,
        }

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        x, y = _dataset(problem, "train")
        n_features = x.shape[1]
        if n_features == 0:
            raise ValueError("at least one explanatory variable is required")
        names = tuple(problem.get("feature_names", [f"x{i}" for i in range(n_features)]))
        if len(names) != n_features or any(not str(name).strip() for name in names):
            raise ValueError("feature_names must contain one non-empty name per input column")

        total_basis_terms = _basis_term_count(n_features, self.max_degree)
        basis = _basis_terms(n_features, self.max_degree, self.max_basis_terms)
        basis_truncated = total_basis_terms > len(basis)
        max_selected = min(self.max_terms, len(basis), max(0, len(y) - 1))
        total = sum(math.comb(len(basis), size) for size in range(max_selected + 1))
        self.last_search_summary = {
            "complete": False, "total_subsets": total, "evaluated_subsets": 0,
            "basis_terms": len(basis), "total_basis_terms": total_basis_terms,
            "basis_truncated": basis_truncated,
            "max_selected_terms": max_selected,
        }
        started = time.monotonic()
        emitted = 0

        for size in range(max_selected + 1):
            for selected in combinations(basis, size):
                if emitted >= budget.max_candidates or time.monotonic() - started >= budget.time_limit_seconds:
                    return
                self.last_search_summary["evaluated_subsets"] += 1
                fitted = _fit(x, y, selected)
                if fitted is None:
                    continue
                payload = {
                    "bias": float(fitted[0]),
                    "terms": [list(term) for term in selected],
                    "coefficients": [float(value) for value in fitted[1:]],
                    "equation": "",
                    "degree": max((len(term) for term in selected), default=0),
                    "training_rmse": float(np.sqrt(np.mean(np.square(
                        y - _design_matrix(x, selected) @ fitted
                    )))),
                }
                payload["equation"] = _equation_text(payload, names)
                identity = sha256(
                    repr((tuple(selected), tuple(round(float(v), 10) for v in fitted))).encode()
                ).hexdigest()[:16]
                memory = int(x.nbytes + y.nbytes + _design_matrix(x, selected).nbytes)
                yield ScientificCandidate(
                    candidate_id=f"poly-{identity}",
                    payload=payload,
                    proposer="sparse-polynomial-subset-search",
                    resource_usage={
                        "equation_terms": len(selected),
                        "basis_terms": len(basis),
                        "memory_bytes": memory,
                    },
                    metadata={
                        "equation": payload["equation"],
                        "training_rmse": payload["training_rmse"],
                        "degree": payload["degree"],
                    },
                )
                emitted += 1

        self.last_search_summary["complete"] = (
            not basis_truncated
            and self.last_search_summary["evaluated_subsets"] == total
        )

    def adjudicate(self, problem, candidate, budget):
        try:
            x, y = _dataset(problem, "adjudication")
        except (KeyError, ValueError):
            return Adjudication(
                "UNRESOLVED", "independent-numerical-residual",
                "adjudication split unavailable or invalid",
            )
        predicted = _predict_independently(x, candidate.payload)
        rmse, normalised = _normalised_rmse(y, predicted)
        threshold = float(problem.get("max_normalized_rmse", self.max_normalized_rmse))
        valid = normalised <= threshold
        return Adjudication(
            "VALID" if valid else "INVALID",
            "independent-scalar-equation-evaluation",
            "independent adjudication residual within configured tolerance"
            if valid else "independent adjudication residual exceeds configured tolerance",
            {
                "rmse": rmse, "normalised_rmse": normalised,
                "threshold": threshold, "sample_count": len(y),
            },
        )

    def stability(self, problem, candidate, budget):
        splits = problem.get("stability_splits") or []
        if not splits:
            return StageEvidence(
                "stability", "unresolved", "coefficient-refit-stability",
                "no independent stability splits supplied",
            )
        terms = tuple(tuple(int(v) for v in term) for term in candidate.payload["terms"])
        original = np.asarray(
            [candidate.payload["bias"], *candidate.payload["coefficients"]], dtype=float
        )
        denominator = max(1.0, float(np.max(np.abs(original))))
        drifts = []
        for split in splits:
            try:
                x, y = np.asarray(split["x"], dtype=float), np.asarray(split["y"], dtype=float).reshape(-1)
                if x.ndim != 2 or x.shape[1] <= max((max(t, default=-1) for t in terms), default=-1):
                    raise ValueError("stability split has invalid feature dimensions")
                if len(x) != len(y) or len(y) <= len(terms) or not np.isfinite(x).all() or not np.isfinite(y).all():
                    raise ValueError("stability split is too small or non-finite")
                fitted = _fit(x, y, terms)
                if fitted is None:
                    return StageEvidence(
                        "stability", "failed", "coefficient-refit-stability",
                        "candidate support became rank-deficient on a stability split",
                    )
                drifts.append(float(np.max(np.abs(fitted - original)) / denominator))
            except (KeyError, ValueError, TypeError):
                return StageEvidence(
                    "stability", "unresolved", "coefficient-refit-stability",
                    "one or more stability splits are missing or malformed",
                )
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get(
            "max_coefficient_relative_drift", self.max_coefficient_relative_drift
        ))
        return StageEvidence(
            "stability", "passed" if maximum <= threshold else "failed",
            "refit fixed symbolic support across independent data splits",
            "coefficients remained stable" if maximum <= threshold else "coefficient drift exceeded threshold",
            {"max_relative_drift": maximum, "threshold": threshold,
             "split_count": len(drifts), "split_drifts": drifts},
        )

    def _held_out_stage(self, problem, candidate, stage, prefix, threshold_key):
        try:
            x, y = _dataset(problem, prefix)
        except (KeyError, ValueError):
            return StageEvidence(
                stage, "unresolved", "frozen-equation-evaluation",
                f"{prefix} split unavailable or invalid",
            )
        predicted = _predict_independently(x, candidate.payload)
        rmse, normalised = _normalised_rmse(y, predicted)
        threshold = float(problem.get(threshold_key, self.max_normalized_rmse))
        return StageEvidence(
            stage, "passed" if normalised <= threshold else "failed",
            "frozen-equation-evaluation",
            f"{prefix} residual within configured tolerance"
            if normalised <= threshold else f"{prefix} residual exceeds configured tolerance",
            {"rmse": rmse, "normalised_rmse": normalised,
             "threshold": threshold, "sample_count": len(y)},
        )

    def forward_test(self, problem, candidate, budget):
        return self._held_out_stage(
            problem, candidate, "forward_test", "forward",
            "forward_max_normalized_rmse",
        )

    def replicate(self, problem, candidate, budget):
        return self._held_out_stage(
            problem, candidate, "replication", "replication",
            "replication_max_normalized_rmse",
        )
