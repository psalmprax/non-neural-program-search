"""Exact verification of polynomial-vector-field conjugacy under a supplied map.

The initial supported map is an invertible rational linear coordinate change
x = A y. The verifier checks F(A y) = A G(y) as a polynomial identity over Q.
It does not search for A and does not infer physical/unit equivalence.

Both polynomial-term count and exact rational numerator/denominator bit growth
are bounded. Exhaustion of either resource produces an explicit unresolved
result, never a positive or negative conjugacy verdict.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from typing import Mapping, Sequence

from .invariants import PolynomialVectorField
from .rational_budget import (
    ArithmeticOperationBudgetExceeded,
    CoefficientBitBudgetExceeded,
    ExactRationalBudget,
)

SYSTEM_EQUIVALENT = "EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP"
SYSTEM_NOT_EQUIVALENT = "NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"
SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET = "UNRESOLVED_COEFFICIENT_BUDGET"
SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET = "UNRESOLVED_ARITHMETIC_BUDGET"
DEFAULT_MAX_ARITHMETIC_OPERATIONS = 1_000_000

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
    max_coefficient_bits: int = 16_384
    largest_coefficient_bits: int = 0
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS
    arithmetic_operations: int = 0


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


def _matrix_rank(
    matrix: Sequence[Sequence[Fraction]],
    coefficient_budget: ExactRationalBudget | None = None,
) -> int:
    """Compute exact rank while checking every rational Gaussian-elimination step."""
    if not matrix:
        return 0
    rows = [list(row) for row in matrix]
    n_rows = len(rows)
    n_cols = len(rows[0])
    if coefficient_budget is not None:
        for row in rows:
            for value in row:
                coefficient_budget.check(value)

    pivot_row = 0
    for column in range(n_cols):
        selected = next((r for r in range(pivot_row, n_rows) if rows[r][column]), None)
        if selected is None:
            continue
        rows[pivot_row], rows[selected] = rows[selected], rows[pivot_row]
        pivot = rows[pivot_row][column]
        for index, value in enumerate(rows[pivot_row]):
            divided = (
                coefficient_budget.divide(value, pivot)
                if coefficient_budget is not None else value / pivot
            )
            rows[pivot_row][index] = divided

        for r in range(n_rows):
            if r == pivot_row:
                continue
            factor = rows[r][column]
            if factor:
                updated = []
                for value, pivot_value in zip(rows[r], rows[pivot_row]):
                    product_value = (
                        coefficient_budget.multiply(factor, pivot_value)
                        if coefficient_budget is not None else factor * pivot_value
                    )
                    difference = (
                        coefficient_budget.subtract(value, product_value)
                        if coefficient_budget is not None else value - product_value
                    )
                    updated.append(difference)
                rows[r] = updated

        pivot_row += 1
        if pivot_row == n_rows:
            break
    return pivot_row


def _add_term(
    polynomial: Polynomial,
    monomial: Monomial,
    coefficient: Fraction,
    max_terms: int,
    coefficient_budget: ExactRationalBudget | None = None,
) -> None:
    if coefficient_budget is not None:
        coefficient_budget.check(coefficient)
    if not coefficient:
        return
    previous = polynomial.get(monomial, Fraction(0))
    updated = (
        coefficient_budget.add(previous, coefficient)
        if coefficient_budget is not None else previous + coefficient
    )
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
    coefficient_budget: ExactRationalBudget | None = None,
) -> Polynomial:
    output: Polynomial = {}
    if not left or not right:
        return output
    for (left_monomial, left_coefficient), (right_monomial, right_coefficient) in product(
        left.items(), right.items()
    ):
        monomial = tuple(a + b for a, b in zip(left_monomial, right_monomial))
        product_coefficient = (
            coefficient_budget.multiply(left_coefficient, right_coefficient)
            if coefficient_budget is not None else left_coefficient * right_coefficient
        )
        _add_term(
            output,
            monomial,
            product_coefficient,
            max_terms,
            coefficient_budget,
        )
    return output


def _add_scaled(
    target: Polynomial,
    source: Mapping[Monomial, Fraction],
    scale: Fraction,
    max_terms: int,
    coefficient_budget: ExactRationalBudget | None = None,
) -> None:
    if coefficient_budget is not None:
        coefficient_budget.check(scale)
    if not scale:
        return
    for monomial, coefficient in source.items():
        product_coefficient = (
            coefficient_budget.multiply(scale, coefficient)
            if coefficient_budget is not None else scale * coefficient
        )
        _add_term(
            target,
            monomial,
            product_coefficient,
            max_terms,
            coefficient_budget,
        )


def _substitute_linear(
    polynomial: Mapping[Monomial, Fraction],
    matrix: tuple[tuple[Fraction, ...], ...],
    dimension: int,
    max_terms: int,
    coefficient_budget: ExactRationalBudget | None = None,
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
        if coefficient_budget is not None:
            coefficient_budget.check(coefficient)
        term: Polynomial = {zero: coefficient}
        for variable_index, exponent in enumerate(monomial):
            linear_form = linear_forms[variable_index]
            for _ in range(exponent):
                term = _multiply(
                    term,
                    linear_form,
                    max_terms,
                    coefficient_budget,
                )
        _add_scaled(
            result,
            term,
            Fraction(1),
            max_terms,
            coefficient_budget,
        )
    return result


def _canonical_residual(polynomial: Mapping[Monomial, Fraction]):
    return tuple(
        (monomial, coefficient)
        for monomial, coefficient in sorted(polynomial.items())
        if coefficient
    )


def verify_linear_conjugacy(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    *,
    max_intermediate_terms: int = 100_000,
    max_coefficient_bits: int = 16_384,
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS,
) -> LinearSystemEquivalenceResult:
    """Verify source xdot=F(x) and target ydot=G(y) under x=A y.

    The exact condition is F(A y) = A G(y). A must be an invertible square
    rational matrix. The function verifies the supplied witness; it does not
    search for a transformation.

    Distinct monomial count, exact numerator/denominator size, and exact
    rational arithmetic operations have independent limits. The rational
    budgets cover Gaussian elimination, polynomial substitution, and residual
    construction. Exhaustion of any limit returns unresolved.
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
    if (
        isinstance(max_coefficient_bits, bool)
        or not isinstance(max_coefficient_bits, int)
        or max_coefficient_bits < 1
    ):
        raise SystemEquivalenceInputError("max_coefficient_bits must be a positive integer")

    try:
        coefficient_budget = ExactRationalBudget(
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
    except ValueError as exc:
        raise SystemEquivalenceInputError(str(exc)) from exc

    dimension = source.dimension
    matrix = _normalize_matrix(transformation_matrix, dimension)
    scope = (
        "exact polynomial vector-field conjugacy under one supplied invertible "
        "rational linear coordinate map x=A*y; no time rescaling"
    )
    try:
        for row in matrix:
            for value in row:
                coefficient_budget.check(value)
        for field in (source, target):
            for component in field.components:
                for coefficient in component.values():
                    coefficient_budget.check(coefficient)

        if _matrix_rank(matrix, coefficient_budget) != dimension:
            raise SystemEquivalenceInputError(
                "transformation matrix must be invertible over the rational numbers"
            )

        residuals = []
        for output_index in range(dimension):
            transformed_source = _substitute_linear(
                source.components[output_index],
                matrix,
                dimension,
                max_intermediate_terms,
                coefficient_budget,
            )
            transformed_target: Polynomial = {}
            for target_index in range(dimension):
                _add_scaled(
                    transformed_target,
                    target.components[target_index],
                    matrix[output_index][target_index],
                    max_intermediate_terms,
                    coefficient_budget,
                )
            residual: Polynomial = dict(transformed_source)
            _add_scaled(
                residual,
                transformed_target,
                Fraction(-1),
                max_intermediate_terms,
                coefficient_budget,
            )
            canonical = _canonical_residual(residual)
            for _monomial, coefficient in canonical:
                coefficient_budget.check(coefficient)
            residuals.append(canonical)
    except CoefficientBitBudgetExceeded:
        return LinearSystemEquivalenceResult(
            status=SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
            transformation_matrix=matrix,
            source_variables=source.variables,
            target_variables=target.variables,
            residuals=(),
            complete=False,
            scope=scope,
            reason=(
                "exact rational arithmetic exceeded max_coefficient_bits during "
                "matrix-rank verification or polynomial conjugacy expansion; "
                "no equivalence or non-equivalence verdict was produced"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=coefficient_budget.largest_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=coefficient_budget.arithmetic_operations,
        )
    except ArithmeticOperationBudgetExceeded:
        return LinearSystemEquivalenceResult(
            status=SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
            transformation_matrix=matrix,
            source_variables=source.variables,
            target_variables=target.variables,
            residuals=(),
            complete=False,
            scope=scope,
            reason=(
                "exact rational arithmetic exceeded max_arithmetic_operations "
                "during matrix-rank verification or polynomial conjugacy expansion; "
                "no equivalence or non-equivalence verdict was produced"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=coefficient_budget.largest_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=coefficient_budget.arithmetic_operations,
        )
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
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=coefficient_budget.largest_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=coefficient_budget.arithmetic_operations,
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
        max_coefficient_bits=max_coefficient_bits,
        largest_coefficient_bits=coefficient_budget.largest_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
        arithmetic_operations=coefficient_budget.arithmetic_operations,
    )
