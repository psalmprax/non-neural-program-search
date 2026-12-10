"""Exact verification of polynomial-vector-field conjugacy under a supplied map.

The initial supported map is an invertible rational linear coordinate change
x = A y. The verifier checks F(A y) = A G(y) as a polynomial identity over Q.
It does not search for A and does not infer physical/unit equivalence.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from typing import Mapping, Sequence

from .invariants import PolynomialVectorField

SYSTEM_EQUIVALENT = "EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP"
SYSTEM_NOT_EQUIVALENT = "NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"

Monomial = tuple[int, ...]
Polynomial = dict[Monomial, Fraction]
Rational = int | Fraction


class SystemEquivalenceInputError(ValueError):
    """Malformed inputs for exact dynamical-system equivalence checking."""


class _ExpansionBudgetExceeded(Exception):
    """Internal sentinel: exact expansion exceeded the declared term budget."""


@dataclass(frozen=True)
class LinearSystemEquivalenceResult:
    """Exact result for a supplied rational linear coordinate transformation.

    residuals[i] is the exact polynomial F_i(A y) - (A G(y))_i.
    A successful result has one empty residual for every output component.
    """

    status: str
    transformation_matrix: tuple[tuple[Fraction, ...], ...]
    source_variables: tuple[str, ...]
    target_variables: tuple[str, ...]
    residuals: tuple[tuple[tuple[Monomial, Fraction], ...], ...]
    complete: bool
    scope: str
    reason: str


def _normalize_matrix(
    matrix: Sequence[Sequence[Rational]],
    dimension: int,
) -> tuple[tuple[Fraction, ...], ...]:
    if isinstance(matrix, (str, bytes)):
        raise SystemEquivalenceInputError("matrix must be a square sequence of rows")
    try:
        rows = tuple(matrix)
    except TypeError as exc:
        raise SystemEquivalenceInputError("matrix must be a square sequence of rows") from exc
    if len(rows) != dimension:
        raise SystemEquivalenceInputError("matrix row count must equal the system dimension")
    normalized: list[tuple[Fraction, ...]] = []
    for row in rows:
        if isinstance(row, (str, bytes)):
            raise SystemEquivalenceInputError("matrix rows must be sequences of exact rationals")
        try:
            values = tuple(row)
        except TypeError as exc:
            raise SystemEquivalenceInputError("matrix rows must be sequences") from exc
        if len(values) != dimension:
            raise SystemEquivalenceInputError("matrix must be square")
        clean: list[Fraction] = []
        for value in values:
            if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
                raise SystemEquivalenceInputError(
                    "transformation matrix entries must be exact integers or fractions"
                )
            clean.append(Fraction(value))
        normalized.append(tuple(clean))
    return tuple(normalized)


def _matrix_rank(matrix: Sequence[Sequence[Fraction]]) -> int:
    if not matrix:
        return 0
    rows = [list(row) for row in matrix]
    n_rows = len(rows)
    n_cols = len(rows[0])
    pivot_row = 0
    for column in range(n_cols):
        selected = next((r for r in range(pivot_row, n_rows) if rows[r][column]), None)
        if selected is None:
            continue
        rows[pivot_row], rows[selected] = rows[selected], rows[pivot_row]
        pivot = rows[pivot_row][column]
        rows[pivot_row] = [value / pivot for value in rows[pivot_row]]
        for r in range(n_rows):
            if r == pivot_row:
                continue
            factor = rows[r][column]
            if factor:
                rows[r] = [
                    value - factor * pivot_value
                    for value, pivot_value in zip(rows[r], rows[pivot_row])
                ]
        pivot_row += 1
        if pivot_row == n_rows:
            break
    return pivot_row


def _add_term(
    polynomial: Polynomial,
    monomial: Monomial,
    coefficient: Fraction,
    max_terms: int,
) -> None:
    if not coefficient:
        return
    updated = polynomial.get(monomial, Fraction(0)) + coefficient
    if updated:
        polynomial[monomial] = updated
        if len(polynomial) > max_terms:
            raise _ExpansionBudgetExceeded
    else:
        polynomial.pop(monomial, None)


def _multiply(
    left: Mapping[Monomial, Fraction],
    right: Mapping[Monomial, Fraction],
    max_terms: int,
) -> Polynomial:
    output: Polynomial = {}
    if not left or not right:
        return output
    for (left_monomial, left_coefficient), (right_monomial, right_coefficient) in product(
        left.items(), right.items()
    ):
        monomial = tuple(a + b for a, b in zip(left_monomial, right_monomial))
        _add_term(output, monomial, left_coefficient * right_coefficient, max_terms)
    return output


def _add_scaled(
    target: Polynomial,
    source: Mapping[Monomial, Fraction],
    scale: Fraction,
    max_terms: int,
) -> None:
    if not scale:
        return
    for monomial, coefficient in source.items():
        _add_term(target, monomial, scale * coefficient, max_terms)


def _substitute_linear(
    polynomial: Mapping[Monomial, Fraction],
    matrix: tuple[tuple[Fraction, ...], ...],
    dimension: int,
    max_terms: int,
) -> Polynomial:
    """Return p(A y), expanding exactly in the target variables y."""
    zero = (0,) * dimension
    result: Polynomial = {}
    linear_forms = tuple(
        {
            tuple(int(index == column) for index in range(dimension)): coefficient
            for column, coefficient in enumerate(row)
            if coefficient
        }
        for row in matrix
    )
    for monomial, coefficient in polynomial.items():
        term: Polynomial = {zero: coefficient}
        for variable_index, exponent in enumerate(monomial):
            linear_form = linear_forms[variable_index]
            for _ in range(exponent):
                term = _multiply(term, linear_form, max_terms)
        _add_scaled(result, term, Fraction(1), max_terms)
    return result


def _canonical_residual(polynomial: Mapping[Monomial, Fraction]):
    return tuple((monomial, coefficient) for monomial, coefficient in sorted(polynomial.items()) if coefficient)


def verify_linear_conjugacy(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    *,
    max_intermediate_terms: int = 100_000,
) -> LinearSystemEquivalenceResult:
    """Verify source xdot=F(x) and target ydot=G(y) under x=A y.

    The exact condition is F(A y) = A G(y). A must be an invertible square
    rational matrix. The function verifies the supplied witness; it does not
    search for a transformation. If expansion exceeds max_intermediate_terms,
    it returns UNRESOLVED_BUDGET rather than a negative verdict.
    """
    if not isinstance(source, PolynomialVectorField) or not isinstance(
        target, PolynomialVectorField
    ):
        raise SystemEquivalenceInputError(
            "source and target must be PolynomialVectorField instances"
        )
    if source.dimension != target.dimension:
        raise SystemEquivalenceInputError(
            "source and target dimensions must match for a linear coordinate isomorphism"
        )
    if (
        isinstance(max_intermediate_terms, bool)
        or not isinstance(max_intermediate_terms, int)
        or max_intermediate_terms < 1
    ):
        raise SystemEquivalenceInputError("max_intermediate_terms must be a positive integer")

    dimension = source.dimension
    matrix = _normalize_matrix(transformation_matrix, dimension)
    if _matrix_rank(matrix) != dimension:
        raise SystemEquivalenceInputError(
            "transformation matrix must be invertible over the rational numbers"
        )

    scope = (
        "exact polynomial vector-field conjugacy under one supplied invertible "
        "rational linear coordinate map x=A*y; no time rescaling"
    )
    try:
        residuals = []
        for output_index in range(dimension):
            transformed_source = _substitute_linear(
                source.components[output_index], matrix, dimension,
                max_intermediate_terms,
            )
            transformed_target: Polynomial = {}
            for target_index in range(dimension):
                _add_scaled(
                    transformed_target,
                    target.components[target_index],
                    matrix[output_index][target_index],
                    max_intermediate_terms,
                )
            residual: Polynomial = dict(transformed_source)
            _add_scaled(
                residual, transformed_target, Fraction(-1), max_intermediate_terms
            )
            residuals.append(_canonical_residual(residual))
    except _ExpansionBudgetExceeded:
        return LinearSystemEquivalenceResult(
            status=UNRESOLVED_BUDGET,
            transformation_matrix=matrix,
            source_variables=source.variables,
            target_variables=target.variables,
            residuals=(),
            complete=False,
            scope=scope,
            reason=(
                "exact polynomial expansion exceeded max_intermediate_terms; "
                "no equivalence or non-equivalence verdict was produced"
            ),
        )

    residual_tuple = tuple(residuals)
    equivalent = all(not residual for residual in residual_tuple)
    return LinearSystemEquivalenceResult(
        status=SYSTEM_EQUIVALENT if equivalent else SYSTEM_NOT_EQUIVALENT,
        transformation_matrix=matrix,
        source_variables=source.variables,
        target_variables=target.variables,
        residuals=residual_tuple,
        complete=True,
        scope=scope,
        reason=(
            "all coordinate residuals are exactly zero over Q"
            if equivalent
            else "at least one exact coordinate residual is nonzero"
        ),
    )
