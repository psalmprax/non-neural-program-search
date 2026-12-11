"""Numerical, holdout-tested sparse PDE right-hand-side discovery.

This module consumes already-estimated field jets. It does not estimate
derivatives from raw frames, solve PDEs, or prove that a fitted equation is
analytically true. Numerical coefficients remain floating-point hypotheses.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations_with_replacement
from math import comb, isfinite
from typing import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

from .pde import JetKey

RECOVERED_ON_HOLDOUT = "RECOVERED_ON_HOLDOUT"
FIT_NOT_VALIDATED = "FIT_NOT_VALIDATED"
NO_SPARSE_MODEL = "NO_SPARSE_MODEL"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"
UNRESOLVED_IDENTIFIABILITY = "UNRESOLVED_IDENTIFIABILITY"
UNRESOLVED_NUMERICAL = "UNRESOLVED_NUMERICAL"


class PDEDiscoveryInputError(ValueError):
    """Malformed sampled-jet data, split, or discovery configuration."""


@dataclass(frozen=True)
class DiscoveredPDETerm:
    """One numerical coefficient multiplying a differential monomial."""

    monomial: tuple[JetKey, ...]
    coefficient: float


@dataclass(frozen=True)
class PDEDiscoveryResult:
    """A sparse numerical hypothesis with a genuinely held-out error report.

    A RECOVERED_ON_HOLDOUT result means only that this sparse model predicts
    the supplied held-out samples within the configured error limit. It is not
    an exact symbolic identity, a proof, or evidence of global uniqueness.
    """

    status: str
    terms: tuple[DiscoveredPDETerm, ...]
    candidate_count: int
    train_sample_count: int
    test_sample_count: int
    train_rmse: float | None
    test_rmse: float | None
    test_relative_rmse: float | None
    condition_number: float | None
    scope: str
    diagnostics: tuple[str, ...] = ()

    def to_expression(self, independent_variables: Sequence[str]) -> str:
        """Render the fitted RHS as readable text, without implying proof."""
        names = tuple(independent_variables)

        def jet_name(key: JetKey) -> str:
            field, multi = key
            if len(multi) != len(names):
                raise PDEDiscoveryInputError("jet dimension does not match independent variables")
            suffix: list[str] = []
            for name, order in zip(names, multi):
                suffix.extend([name] * order)
            return field if not suffix else f"{field}_{{{''.join(suffix)}}}"

        if not self.terms:
            return "0"
        pieces: list[str] = []
        for term in self.terms:
            factors = " * ".join(jet_name(key) for key in term.monomial) or "1"
            pieces.append(f"{term.coefficient:+.8g}*({factors})")
        return " ".join(pieces).lstrip("+")


def _valid_names(values: Sequence[str], label: str) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise PDEDiscoveryInputError(f"{label} must be a sequence of names, not a string")
    names = tuple(values)
    if not names or any(not isinstance(value, str) or not value.strip() for value in names):
        raise PDEDiscoveryInputError(f"{label} must contain non-empty names")
    if len(set(names)) != len(names):
        raise PDEDiscoveryInputError(f"{label} must contain unique names")
    return names


def _validate_jet_key(key: JetKey, n_independent: int, fields: set[str], label: str) -> JetKey:
    if not isinstance(key, tuple) or len(key) != 2:
        raise PDEDiscoveryInputError(f"{label} must be a (field, derivative_multi_index) pair")
    field, multi = key
    if not isinstance(field, str) or field not in fields:
        raise PDEDiscoveryInputError(f"{label} refers to an undeclared field")
    if not isinstance(multi, tuple) or len(multi) != n_independent:
        raise PDEDiscoveryInputError(f"{label} derivative dimension does not match independent variables")
    if any(isinstance(order, bool) or not isinstance(order, int) or order < 0 for order in multi):
        raise PDEDiscoveryInputError(f"{label} derivative orders must be non-negative integers")
    return field, multi


def _indices(values: Sequence[int], n_samples: int, label: str) -> tuple[int, ...]:
    if isinstance(values, (str, bytes)):
        raise PDEDiscoveryInputError(f"{label} must be a sequence of integer row indices")
    result = tuple(values)
    if not result:
        raise PDEDiscoveryInputError(f"{label} must not be empty")
    if any(isinstance(index, bool) or not isinstance(index, (int, np.integer)) for index in result):
        raise PDEDiscoveryInputError(f"{label} must contain integer row indices")
    result = tuple(int(index) for index in result)
    if len(set(result)) != len(result):
        raise PDEDiscoveryInputError(f"{label} must not contain duplicate row indices")
    if any(index < 0 or index >= n_samples for index in result):
        raise PDEDiscoveryInputError(f"{label} contains an out-of-range row index")
    return result


def _term_count(n_features: int, max_degree: int) -> int:
    return 1 + sum(comb(n_features + degree - 1, degree) for degree in range(1, max_degree + 1))


def _build_monomials(jets: tuple[JetKey, ...], max_degree: int) -> tuple[tuple[JetKey, ...], ...]:
    terms: list[tuple[JetKey, ...]] = [()]
    for degree in range(1, max_degree + 1):
        terms.extend(combinations_with_replacement(jets, degree))
    return tuple(terms)


def _rmse(actual: NDArray[np.float64], predicted: NDArray[np.float64]) -> float:
    return float(np.sqrt(np.mean(np.square(actual - predicted))))


def discover_pde_rhs(
    samples: Mapping[JetKey, Sequence[float]],
    *,
    independent_variables: Sequence[str],
    dependent_fields: Sequence[str],
    time_variable: str,
    target: JetKey,
    candidate_jets: Sequence[JetKey],
    train_indices: Sequence[int],
    test_indices: Sequence[int],
    max_degree: int = 1,
    threshold: float = 1e-8,
    max_terms: int = 2_000,
    max_iterations: int = 20,
    max_condition_number: float = 1e10,
    max_relative_test_rmse: float = 0.15,
) -> PDEDiscoveryResult:
    """Discover a sparse PDE RHS from precomputed field-jet observations.

    The target must be the first time derivative of one declared field.
    Candidate jets are explicit and may contain spatial derivatives only;
    target/time derivatives are excluded to prevent direct target leakage.
    The library consists of a constant and all commutative candidate-jet
    monomials up to max_degree.

    STLSQ is fit only on train_indices. test_indices are never used to select
    terms or coefficients. Both splits must be non-empty, disjoint, and have
    at least two rows. A rank-deficient selected support is reported as
    UNRESOLVED_IDENTIFIABILITY rather than silently accepting arbitrary
    coefficients.
    """
    independent = _valid_names(independent_variables, "independent_variables")
    fields = _valid_names(dependent_fields, "dependent_fields")
    if time_variable not in independent:
        raise PDEDiscoveryInputError("time_variable must be a declared independent variable")
    time_index = independent.index(time_variable)
    allowed_fields = set(fields)

    checked_target = _validate_jet_key(target, len(independent), allowed_fields, "target")
    expected_time_multi = tuple(1 if i == time_index else 0 for i in range(len(independent)))
    if checked_target[1] != expected_time_multi:
        raise PDEDiscoveryInputError("target must be the first time derivative of a field")

    if isinstance(candidate_jets, (str, bytes)):
        raise PDEDiscoveryInputError("candidate_jets must be a sequence of jet keys")
    checked_jets = tuple(
        _validate_jet_key(key, len(independent), allowed_fields, "candidate jet")
        for key in candidate_jets
    )
    if not checked_jets:
        raise PDEDiscoveryInputError("candidate_jets must contain at least one jet")
    if len(set(checked_jets)) != len(checked_jets):
        raise PDEDiscoveryInputError("candidate_jets must not contain duplicates")
    if checked_target in checked_jets:
        raise PDEDiscoveryInputError("target derivative must not appear in candidate_jets")
    if any(multi[time_index] != 0 for _, multi in checked_jets):
        raise PDEDiscoveryInputError("candidate_jets must not contain time derivatives")
    checked_jets = tuple(sorted(checked_jets))

    if not isinstance(samples, Mapping) or checked_target not in samples:
        raise PDEDiscoveryInputError("samples must map the target and candidate jets to arrays")
    checked_samples: dict[JetKey, NDArray[np.float64]] = {}
    n_samples: int | None = None
    needed = set(checked_jets) | {checked_target}
    for key in needed:
        if key not in samples:
            raise PDEDiscoveryInputError(f"samples are missing required jet {key!r}")
        try:
            values = np.asarray(samples[key], dtype=np.float64)
        except (TypeError, ValueError, OverflowError) as exc:
            raise PDEDiscoveryInputError(f"sample values for {key!r} must be numeric") from exc
        if values.ndim != 1 or values.size == 0:
            raise PDEDiscoveryInputError("each sampled jet must be a non-empty one-dimensional array")
        if not np.all(np.isfinite(values)):
            raise PDEDiscoveryInputError("sampled jets must contain only finite values")
        if n_samples is None:
            n_samples = int(values.size)
        elif values.size != n_samples:
            raise PDEDiscoveryInputError("all sampled jets must have the same number of rows")
        checked_samples[key] = values
    assert n_samples is not None

    train = _indices(train_indices, n_samples, "train_indices")
    test = _indices(test_indices, n_samples, "test_indices")
    if len(train) < 2 or len(test) < 2:
        raise PDEDiscoveryInputError("train and test splits must each contain at least two rows")
    if set(train).intersection(test):
        raise PDEDiscoveryInputError("train_indices and test_indices must be disjoint")

    if isinstance(max_degree, bool) or not isinstance(max_degree, int) or max_degree < 1:
        raise PDEDiscoveryInputError("max_degree must be a positive integer")
    if isinstance(max_terms, bool) or not isinstance(max_terms, int) or max_terms < 1:
        raise PDEDiscoveryInputError("max_terms must be a positive integer")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise PDEDiscoveryInputError("max_iterations must be a positive integer")
    numeric_options = {
        "threshold": threshold,
        "max_condition_number": max_condition_number,
        "max_relative_test_rmse": max_relative_test_rmse,
    }
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value)
           for value in numeric_options.values()):
        raise PDEDiscoveryInputError("numeric thresholds must be finite real numbers")
    if threshold < 0 or max_condition_number <= 1 or max_relative_test_rmse < 0:
        raise PDEDiscoveryInputError("thresholds must be non-negative and max_condition_number must exceed one")

    estimated_terms = _term_count(len(checked_jets), max_degree)
    scope = (
        f"constant plus candidate-jet monomials through degree {max_degree}; "
        f"{len(checked_jets)} declared candidate jets; precomputed derivatives; "
        f"train={len(train)}, held-out test={len(test)}"
    )
    if estimated_terms > max_terms:
        return PDEDiscoveryResult(
            status=UNRESOLVED_BUDGET, terms=(), candidate_count=estimated_terms,
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=None, test_rmse=None, test_relative_rmse=None,
            condition_number=None, scope=scope,
            diagnostics=(f"candidate library requires {estimated_terms} terms; budget is {max_terms}",),
        )

    monomials = _build_monomials(checked_jets, max_degree)
    feature_matrix = np.empty((n_samples, len(monomials)), dtype=np.float64)
    feature_matrix[:, 0] = 1.0
    for column, monomial in enumerate(monomials[1:], start=1):
        values = np.ones(n_samples, dtype=np.float64)
        for key in monomial:
            values *= checked_samples[key]
        if not np.all(np.isfinite(values)):
            return PDEDiscoveryResult(
                status=UNRESOLVED_NUMERICAL, terms=(), candidate_count=len(monomials),
                train_sample_count=len(train), test_sample_count=len(test),
                train_rmse=None, test_rmse=None, test_relative_rmse=None,
                condition_number=None, scope=scope,
                diagnostics=("candidate feature overflowed or became non-finite",),
            )
        feature_matrix[:, column] = values

    train_rows = np.asarray(train, dtype=int)
    test_rows = np.asarray(test, dtype=int)
    x_train = feature_matrix[train_rows]
    x_test = feature_matrix[test_rows]
    y_train = checked_samples[checked_target][train_rows]
    y_test = checked_samples[checked_target][test_rows]

    scales = np.sqrt(np.mean(np.square(x_train), axis=0))
    usable = np.isfinite(scales) & (scales > np.finfo(np.float64).eps)
    if not np.any(usable):
        return PDEDiscoveryResult(
            status=NO_SPARSE_MODEL, terms=(), candidate_count=len(monomials),
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=None, test_rmse=None, test_relative_rmse=None,
            condition_number=None, scope=scope,
            diagnostics=("all candidate columns are zero on the training split",),
        )

    usable_indices = np.flatnonzero(usable)
    scaled_train = x_train[:, usable] / scales[usable]
    scaled_test = x_test[:, usable] / scales[usable]
    try:
        coefficients, *_ = np.linalg.lstsq(scaled_train, y_train, rcond=None)
    except np.linalg.LinAlgError as exc:
        return PDEDiscoveryResult(
            status=UNRESOLVED_NUMERICAL, terms=(), candidate_count=len(monomials),
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=None, test_rmse=None, test_relative_rmse=None,
            condition_number=None, scope=scope,
            diagnostics=(f"initial least-squares solve failed: {exc}",),
        )

    active = np.abs(coefficients) > threshold
    for _ in range(max_iterations):
        active_positions = np.flatnonzero(active)
        if active_positions.size == 0:
            break
        try:
            reduced_coefficients, *_ = np.linalg.lstsq(
                scaled_train[:, active_positions], y_train, rcond=None
            )
        except np.linalg.LinAlgError as exc:
            return PDEDiscoveryResult(
                status=UNRESOLVED_NUMERICAL, terms=(), candidate_count=len(monomials),
                train_sample_count=len(train), test_sample_count=len(test),
                train_rmse=None, test_rmse=None, test_relative_rmse=None,
                condition_number=None, scope=scope,
                diagnostics=(f"reduced least-squares solve failed: {exc}",),
            )
        retained = np.abs(reduced_coefficients) > threshold
        next_active = np.zeros_like(active)
        next_active[active_positions[retained]] = True
        if np.array_equal(next_active, active):
            coefficients = np.zeros_like(coefficients)
            coefficients[active_positions] = reduced_coefficients
            break
        active = next_active
    else:
        return PDEDiscoveryResult(
            status=UNRESOLVED_NUMERICAL, terms=(), candidate_count=len(monomials),
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=None, test_rmse=None, test_relative_rmse=None,
            condition_number=None, scope=scope,
            diagnostics=("STLSQ support did not stabilise within max_iterations",),
        )

    active_positions = np.flatnonzero(active)
    if active_positions.size == 0:
        return PDEDiscoveryResult(
            status=NO_SPARSE_MODEL, terms=(), candidate_count=len(monomials),
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=_rmse(y_train, np.zeros_like(y_train)),
            test_rmse=_rmse(y_test, np.zeros_like(y_test)),
            test_relative_rmse=None, condition_number=None, scope=scope,
            diagnostics=("thresholding removed every candidate term",),
        )

    active_design = scaled_train[:, active_positions]
    try:
        rank = int(np.linalg.matrix_rank(active_design))
        condition = float(np.linalg.cond(active_design))
    except np.linalg.LinAlgError as exc:
        return PDEDiscoveryResult(
            status=UNRESOLVED_NUMERICAL, terms=(), candidate_count=len(monomials),
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=None, test_rmse=None, test_relative_rmse=None,
            condition_number=None, scope=scope,
            diagnostics=(f"identifiability diagnostics failed: {exc}",),
        )
    if rank < active_positions.size or not isfinite(condition) or condition > max_condition_number:
        return PDEDiscoveryResult(
            status=UNRESOLVED_IDENTIFIABILITY, terms=(), candidate_count=len(monomials),
            train_sample_count=len(train), test_sample_count=len(test),
            train_rmse=None, test_rmse=None, test_relative_rmse=None,
            condition_number=condition, scope=scope,
            diagnostics=(
                f"selected design rank {rank} for {active_positions.size} terms",
                f"selected-design condition number {condition:.6g}",
            ),
        )

    actual_coefficients = coefficients[active_positions] / scales[usable][active_positions]
    fitted_train = active_design @ coefficients[active_positions]
    fitted_test = scaled_test[:, active_positions] @ coefficients[active_positions]
    train_error = _rmse(y_train, fitted_train)
    test_error = _rmse(y_test, fitted_test)
    target_scale = max(float(np.sqrt(np.mean(np.square(y_test)))), 1e-12)
    relative_test_error = test_error / target_scale

    discovered_terms = tuple(
        DiscoveredPDETerm(
            monomial=monomials[int(usable_indices[position])],
            coefficient=float(coefficient),
        )
        for position, coefficient in zip(active_positions, actual_coefficients)
    )
    status = (
        RECOVERED_ON_HOLDOUT
        if relative_test_error <= max_relative_test_rmse
        else FIT_NOT_VALIDATED
    )
    return PDEDiscoveryResult(
        status=status, terms=discovered_terms, candidate_count=len(monomials),
        train_sample_count=len(train), test_sample_count=len(test),
        train_rmse=train_error, test_rmse=test_error,
        test_relative_rmse=relative_test_error, condition_number=condition,
        scope=scope,
        diagnostics=(
            "coefficients are numerical estimates, not exact rational identities",
            "held-out prediction validates only the supplied sampled regime",
        ),
    )
