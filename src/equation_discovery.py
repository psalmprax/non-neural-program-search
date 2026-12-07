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
    Adjudication, ScientificBudget, ScientificCandidate, StageEvidence, normalised_rmse, term_support_on_splits,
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
    # Error relative to the spread of the observations, not to their magnitude.
    return normalised_rmse(actual, predicted)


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
      min_term_rmse_gain (optional; how much every term must help)
      min_forward_extrapolation_fraction (optional; share of the forward
      split that must lie outside the training range)

    Three rules were added on 7 December 2026 after the adapter was found to
    validate equations that explain nothing (docs/check_6bbdc0d.md, section 7):

    * Errors are measured against the spread of the observations, so a
      constant or irrelevant model scores about one instead of near zero.
    * A term must earn its place: refitted on the training split without it,
      the support must do worse by more than ``min_term_rmse_gain`` on the
      adjudication split and, since the noise measurement of the same day, on
      every stability split too. Supports with a term that does not help are
      rejected, so a true law is no longer validated alongside every superset.
    * The forward test must extrapolate: at least
      ``min_forward_extrapolation_fraction`` of the forward split must have a
      variable outside the range seen in training, and the error on that part
      must pass on its own. Otherwise the stage is unresolved, because
      agreement inside the training range cannot tell a polynomial from the
      law it approximates there.
    """

    domain_id = "quantitative-equation-discovery"
    # A bounded polynomial basis cannot establish uniqueness among all possible laws.
    uniqueness_supported = False

    def __init__(self, *, max_degree=2, max_terms=3, max_basis_terms=128,
                 max_normalized_rmse=0.03,
                 max_coefficient_relative_drift=0.50,
                 min_term_rmse_gain=0.05,
                 min_forward_extrapolation_fraction=0.20):
        if isinstance(max_degree, bool) or int(max_degree) != max_degree or max_degree < 1:
            raise ValueError("max_degree must be a positive integer")
        if isinstance(max_terms, bool) or int(max_terms) != max_terms or max_terms < 0:
            raise ValueError("max_terms must be a non-negative integer")
        if (isinstance(max_basis_terms, bool) or int(max_basis_terms) != max_basis_terms
                or max_basis_terms < 1):
            raise ValueError("max_basis_terms must be a positive integer")
        if not (math.isfinite(max_normalized_rmse) and max_normalized_rmse > 0
                and math.isfinite(max_coefficient_relative_drift) and max_coefficient_relative_drift >= 0):
            raise ValueError("validation thresholds must be finite and non-negative, and the RMSE tolerance positive")
        if not (math.isfinite(min_term_rmse_gain) and min_term_rmse_gain >= 0):
            raise ValueError("min_term_rmse_gain must be a finite non-negative number")
        if not (math.isfinite(min_forward_extrapolation_fraction)
                and 0 <= min_forward_extrapolation_fraction <= 1):
            raise ValueError("min_forward_extrapolation_fraction must lie in [0, 1]")
        self.min_term_rmse_gain = float(min_term_rmse_gain)
        self.min_forward_extrapolation_fraction = float(min_forward_extrapolation_fraction)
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
        details = {
            "rmse": rmse, "normalised_rmse": normalised,
            "threshold": threshold, "sample_count": len(y),
        }
        if not normalised <= threshold:          # written this way so that NaN on either side is refused
            return Adjudication(
                "INVALID", "independent-scalar-equation-evaluation",
                "independent adjudication residual exceeds configured tolerance", details,
            )
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            redundant, records = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_term(problem, candidate),
                [(x, y)], gain=gain)
            details["term_support"] = records[0]
        except (KeyError, ValueError, TypeError) as exc:
            return Adjudication(
                "UNRESOLVED", "independent-scalar-equation-evaluation",
                f"the term-support check could not be run: {exc}", details,
            )
        if redundant:
            return Adjudication(
                "INVALID", "independent-scalar-equation-evaluation",
                "a term can be removed without losing held-out accuracy: " + ", ".join(redundant),
                details,
            )
        return Adjudication(
            "VALID", "independent-scalar-equation-evaluation",
            "independent adjudication residual within configured tolerance and every term helps",
            details,
        )

    def _term_gain(self, problem):
        return float(problem.get("min_term_rmse_gain", self.min_term_rmse_gain))

    def _without_each_term(self, problem, candidate):
        """The equation refitted on the training split without each term in turn: (name, model or None).

        The rule that uses these is ``scientific_search.term_support``, shared
        with the other adapters: a term is kept only if the model without it
        does worse on held-out data by more than ``min_term_rmse_gain``.
        Raises KeyError or ValueError when the training split is unusable; the
        caller reports that as unresolved.
        """
        terms = [tuple(int(v) for v in term) for term in candidate.payload["terms"]]
        x_train, y_train = _dataset(problem, "train")
        names = tuple(problem.get("feature_names", [f"x{i}" for i in range(x_train.shape[1])]))
        models = []
        for position, term in enumerate(terms):
            reduced_terms = terms[:position] + terms[position + 1:]
            fitted = _fit(x_train, y_train, reduced_terms)
            models.append((_term_name(term, names), None if fitted is None else {
                "bias": float(fitted[0]), "terms": reduced_terms,
                "coefficients": [float(value) for value in fitted[1:]]}))
        return models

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
        drifts, held_out = [], []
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
                held_out.append((x, y))
            except (KeyError, ValueError, TypeError):
                return StageEvidence(
                    "stability", "unresolved", "coefficient-refit-stability",
                    "one or more stability splits are missing or malformed",
                )
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get(
            "max_coefficient_relative_drift", self.max_coefficient_relative_drift
        ))
        method = "refit fixed symbolic support across independent data splits"
        details = {"max_relative_drift": maximum, "threshold": threshold,
                   "split_count": len(drifts), "split_drifts": drifts}
        if not maximum <= threshold:             # NaN on either side is refused
            return StageEvidence("stability", "failed", method, "coefficient drift exceeded threshold", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            unsupported, details["term_support_by_split"] = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_term(problem, candidate),
                held_out, gain=gain)
        except (KeyError, ValueError, TypeError) as exc:
            return StageEvidence("stability", "unresolved", method,
                                 f"the term-support check could not be run: {exc}", details)
        if unsupported:
            return StageEvidence("stability", "failed", method,
                                 "a term does not help on an independent split: " + ", ".join(unsupported), details)
        return StageEvidence("stability", "passed", method,
                             "coefficients remained stable and every term helps on every split", details)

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
        details = {"rmse": rmse, "normalised_rmse": normalised,
                   "threshold": threshold, "sample_count": len(y)}
        if not normalised <= threshold:          # NaN on either side is refused
            return StageEvidence(stage, "failed", "frozen-equation-evaluation",
                                 f"{prefix} residual exceeds configured tolerance", details)
        if stage == "forward_test":
            required = float(problem.get("min_forward_extrapolation_fraction",
                                         self.min_forward_extrapolation_fraction))
            details["min_forward_extrapolation_fraction"] = required
            try:
                x_train, _ = _dataset(problem, "train")
                if x_train.shape[1] != x.shape[1]:
                    raise ValueError("feature dimensions differ")
            except (KeyError, ValueError):
                return StageEvidence(stage, "unresolved", "frozen-equation-evaluation",
                                     "training split unavailable for the extrapolation check", details)
            outside = np.any((x < x_train.min(axis=0)) | (x > x_train.max(axis=0)), axis=1)
            fraction = float(np.mean(outside))
            details["extrapolation_fraction"] = fraction
            if not fraction >= required:
                return StageEvidence(
                    stage, "unresolved", "frozen-equation-evaluation",
                    "forward split stays inside the training range; agreement there "
                    "cannot separate an equation from the law it approximates", details)
            if outside.any():
                outside_rmse, outside_normalised = _normalised_rmse(y[outside], predicted[outside])
                details["extrapolation_rmse"] = outside_rmse
                details["extrapolation_normalised_rmse"] = outside_normalised
                if not outside_normalised <= threshold:
                    return StageEvidence(
                        stage, "failed", "frozen-equation-evaluation",
                        "forward residual outside the training range exceeds configured tolerance",
                        details)
        return StageEvidence(stage, "passed", "frozen-equation-evaluation",
                             f"{prefix} residual within configured tolerance", details)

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
