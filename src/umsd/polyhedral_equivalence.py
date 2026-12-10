"""Exact Fourier-Motzkin polyhedral equivalence with rational counterexamples.

STRUCT-003 must first verify the supplied dynamical conjugacy x=A*y.
This module independently compares the transformed source and target rational
polyhedra. It decides inclusion by checking the exact feasibility of every
strict complement of a destination inequality. Fourier-Motzkin elimination
preserves strict/non-strict relations over Q and reconstructs rational
feasibility witnesses by exact back-substitution.

A returned counterexample is an exact rational state satisfying one domain
and violating a specific inequality of the other. If elimination exceeds the
declared cumulative row budget, the result is unresolved. No floating-point
solver or heuristic optimizer is involved.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from .constraint_preservation import (
    ConstraintPreservationInputError,
    LinearConstraintSet,
)
from .invariants import PolynomialVectorField
from .system_equivalence import (
    SYSTEM_EQUIVALENT,
    LinearSystemEquivalenceResult,
    verify_linear_conjugacy,
)

POLYHEDRA_EQUIVALENT = "POLYHEDRA_EQUIVALENT"
POLYHEDRA_NOT_EQUIVALENT = "POLYHEDRA_NOT_EQUIVALENT"
UNRESOLVED_ELIMINATION_BUDGET = "UNRESOLVED_ELIMINATION_BUDGET"
DYNAMICAL_MAP_NOT_VERIFIED = "DYNAMICAL_MAP_NOT_VERIFIED"

Rational = int | Fraction
InequalityRow = tuple[tuple[Fraction, ...], Fraction, bool]


class PolyhedralEquivalenceInputError(ValueError):
    """Malformed inputs or resource budgets for exact polyhedral comparison."""


@dataclass(frozen=True)
class LinearDomainCounterexample:
    """Exact point proving one domain is not included in the other."""

    direction: str
    point: tuple[Fraction, ...]
    violated_row_index: int
    violated_row: tuple[tuple[Fraction, ...], Fraction]
    source_domain_satisfied: bool
    target_domain_satisfied: bool


@dataclass(frozen=True)
class PolyhedralEquivalenceResult:
    """Exact inclusion/equivalence verdict with rational counterexamples."""

    status: str
    system_verification: LinearSystemEquivalenceResult
    source_to_target_status: str
    target_to_source_status: str
    source_to_target_counterexample: LinearDomainCounterexample | None
    target_to_source_counterexample: LinearDomainCounterexample | None
    transformed_source_rows: tuple[tuple[tuple[Fraction, ...], Fraction], ...]
    target_rows: tuple[tuple[tuple[Fraction, ...], Fraction], ...]
    generated_rows: int
    complete: bool
    scope: str
    reason: str


def _exact(value: Rational, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise PolyhedralEquivalenceInputError(
            f"{label} must contain only exact integers or fractions"
        )
    return Fraction(value)


def _normalise_rows(
    rows: Sequence[InequalityRow],
    dimension: int,
) -> tuple[InequalityRow, ...] | None:
    """Drop tautologies, detect constant contradictions, and deduplicate rows."""
    normalized: set[InequalityRow] = set()
    for coefficients, bound, strict in rows:
        if len(coefficients) != dimension:
            raise PolyhedralEquivalenceInputError(
                "internal inequality row has an inconsistent dimension"
            )
        if all(value == 0 for value in coefficients):
            if (strict and bound <= 0) or (not strict and bound < 0):
                return None
            continue

        first = next(value for value in coefficients if value)
        scale = abs(first)  # positive scaling preserves LE/LT orientation
        normalized.add(
            (
                tuple(value / scale for value in coefficients),
                bound / scale,
                bool(strict),
            )
        )
    return tuple(sorted(normalized))


def _row_satisfied(
    point: tuple[Fraction, ...],
    row: InequalityRow,
) -> bool:
    coefficients, bound, strict = row
    value = sum(a * x for a, x in zip(coefficients, point))
    return value < bound if strict else value <= bound


def _rows_satisfied(
    point: tuple[Fraction, ...],
    rows: Sequence[InequalityRow],
) -> bool:
    return all(_row_satisfied(point, row) for row in rows)


def _eliminate_one(
    rows: tuple[InequalityRow, ...],
    active_variables: tuple[int, ...],
    selected_position: int,
    remaining_budget: int,
) -> tuple[
    tuple[InequalityRow, ...] | None,
    int,
    bool,
]:
    """Eliminate one variable; bool says whether the row budget was exceeded."""
    positive: list[InequalityRow] = []
    negative: list[InequalityRow] = []
    zero: list[InequalityRow] = []

    for row in rows:
        coefficient = row[0][selected_position]
        if coefficient > 0:
            positive.append(row)
        elif coefficient < 0:
            negative.append(row)
        else:
            zero.append(row)

    expected = len(zero) + len(positive) * len(negative)
    if expected > remaining_budget:
        return None, 0, True

    projected: list[InequalityRow] = []
    for coefficients, bound, strict in zero:
        projected.append(
            (
                coefficients[:selected_position] + coefficients[selected_position + 1 :],
                bound,
                strict,
            )
        )

    for upper in positive:
        upper_coefficient = upper[0][selected_position]
        for lower in negative:
            lower_coefficient = lower[0][selected_position]
            multiplier_upper = -lower_coefficient
            multiplier_lower = upper_coefficient
            combined = tuple(
                multiplier_upper * upper[0][index]
                + multiplier_lower * lower[0][index]
                for index in range(len(active_variables))
                if index != selected_position
            )
            combined_bound = (
                multiplier_upper * upper[1] + multiplier_lower * lower[1]
            )
            projected.append(
                (
                    combined,
                    combined_bound,
                    upper[2] or lower[2],
                )
            )

    normalized = _normalise_rows(projected, len(active_variables) - 1)
    return normalized, expected, False


def _choose_variable(
    rows: tuple[InequalityRow, ...],
    active_variables: tuple[int, ...],
) -> int:
    """Choose the elimination variable with the smallest pair-product."""
    best_position = 0
    best_cost: int | None = None
    for position in range(len(active_variables)):
        positive = sum(row[0][position] > 0 for row in rows)
        negative = sum(row[0][position] < 0 for row in rows)
        cost = positive * negative
        if best_cost is None or cost < best_cost:
            best_cost = cost
            best_position = position
    return best_position


def _back_substitute(
    history: list[
        tuple[tuple[int, ...], tuple[InequalityRow, ...], int]
    ],
    dimension: int,
    original_rows: Sequence[InequalityRow],
) -> tuple[Fraction, ...] | None:
    """Reconstruct a rational point from the saved exact elimination stages."""
    assigned: dict[int, Fraction] = {}

    for active_variables, rows, selected_variable in reversed(history):
        selected_position = active_variables.index(selected_variable)
        lower_value: Fraction | None = None
        lower_strict = False
        upper_value: Fraction | None = None
        upper_strict = False

        for coefficients, bound, strict in rows:
            coefficient = coefficients[selected_position]
            rest = sum(
                coefficients[position] * assigned[variable]
                for position, variable in enumerate(active_variables)
                if position != selected_position
            )

            if coefficient == 0:
                valid = rest < bound if strict else rest <= bound
                if not valid:
                    return None
                continue

            endpoint = (bound - rest) / coefficient
            if coefficient > 0:
                if upper_value is None or endpoint < upper_value:
                    upper_value = endpoint
                    upper_strict = strict
                elif endpoint == upper_value:
                    upper_strict = upper_strict or strict
            else:
                if lower_value is None or endpoint > lower_value:
                    lower_value = endpoint
                    lower_strict = strict
                elif endpoint == lower_value:
                    lower_strict = lower_strict or strict

        if lower_value is not None and upper_value is not None:
            if lower_value > upper_value:
                return None
            if lower_value == upper_value:
                if lower_strict or upper_strict:
                    return None
                chosen = lower_value
            else:
                chosen = (lower_value + upper_value) / 2
        elif lower_value is not None:
            chosen = lower_value + 1 if lower_strict else lower_value
        elif upper_value is not None:
            chosen = upper_value - 1 if upper_strict else upper_value
        else:
            chosen = Fraction(0)

        assigned[selected_variable] = chosen

    if len(assigned) != dimension:
        return None
    point = tuple(assigned[index] for index in range(dimension))
    if not _rows_satisfied(point, original_rows):
        return None
    return point


def _fourier_motzkin_witness(
    rows: Sequence[InequalityRow],
    dimension: int,
    max_generated_rows: int,
) -> tuple[str, tuple[Fraction, ...] | None, int]:
    """Return FEASIBLE/INFEASIBLE/UNRESOLVED plus a checked rational witness."""
    normalized = _normalise_rows(rows, dimension)
    generated = len(rows)
    if generated > max_generated_rows:
        return "UNRESOLVED", None, generated
    if normalized is None:
        return "INFEASIBLE", None, generated

    original_rows = tuple(rows)
    active_variables = tuple(range(dimension))
    history: list[tuple[tuple[int, ...], tuple[InequalityRow, ...], int]] = []
    current_rows = normalized

    while active_variables:
        selected_position = _choose_variable(current_rows, active_variables)
        selected_variable = active_variables[selected_position]
        history.append((active_variables, current_rows, selected_variable))

        projected, count, exceeded = _eliminate_one(
            current_rows,
            active_variables,
            selected_position,
            max_generated_rows - generated,
        )
        if exceeded:
            return "UNRESOLVED", None, generated + count
        generated += count
        if projected is None:
            return "INFEASIBLE", None, generated

        current_rows = projected
        active_variables = (
            active_variables[:selected_position]
            + active_variables[selected_position + 1 :]
        )

    point = _back_substitute(history, dimension, original_rows)
    if point is None:
        # A failed reconstruction is not evidence of infeasibility.
        return "UNRESOLVED", None, generated
    return "FEASIBLE", point, generated


def _domain_rows(
    constraints: LinearConstraintSet,
    vector_field_order: tuple[str, ...],
    transformation_matrix: tuple[tuple[Fraction, ...], ...] | None = None,
) -> tuple[tuple[tuple[Fraction, ...], Fraction], ...]:
    """Build ordered <= rows and transform source coefficients by x=A*y."""
    index = {name: position for position, name in enumerate(constraints.variables)}
    rows: list[tuple[tuple[Fraction, ...], Fraction]] = []
    for constraint in constraints.constraints:
        ordered = tuple(
            constraint.coefficients[index[name]] for name in vector_field_order
        )
        if transformation_matrix is not None:
            coefficients = tuple(
                sum(
                    ordered[row] * transformation_matrix[row][column]
                    for row in range(len(vector_field_order))
                )
                for column in range(len(vector_field_order))
            )
        else:
            coefficients = ordered

        rows.append((coefficients, constraint.bound))
        if constraint.relation == "EQ":
            rows.append((tuple(-value for value in coefficients), -constraint.bound))
    return tuple(rows)


def _check_inclusion(
    source_rows: tuple[tuple[tuple[Fraction, ...], Fraction], ...],
    destination_rows: tuple[tuple[Fraction, ...], Fraction],
    *,
    direction: str,
    source_domain_rows: tuple[tuple[tuple[Fraction, ...], Fraction], ...],
    target_domain_rows: tuple[tuple[tuple[Fraction, ...], Fraction], ...],
    dimension: int,
    remaining_budget: int,
) -> tuple[
    str,
    LinearDomainCounterexample | None,
    int,
]:
    """Check P(source) subset P(destination) using strict-complement feasibility."""
    generated = 0
    for row_index, (coefficients, bound) in enumerate(destination_rows):
        # Violation of c*y <= d is -c*y < -d.
        complement: InequalityRow = (
            tuple(-value for value in coefficients),
            -bound,
            True,
        )
        feasibility_rows = tuple(
            (row_coefficients, row_bound, False)
            for row_coefficients, row_bound in source_rows
        ) + (complement,)

        status, point, used = _fourier_motzkin_witness(
            feasibility_rows,
            dimension,
            remaining_budget - generated,
        )
        generated += used
        if status == "UNRESOLVED":
            return "UNRESOLVED", None, generated
        if status == "FEASIBLE":
            assert point is not None
            counterexample = LinearDomainCounterexample(
                direction=direction,
                point=point,
                violated_row_index=row_index,
                violated_row=(coefficients, bound),
                source_domain_satisfied=_rows_satisfied(
                    point,
                    tuple((a, b, False) for a, b in source_domain_rows),
                ),
                target_domain_satisfied=_rows_satisfied(
                    point,
                    tuple((a, b, False) for a, b in target_domain_rows),
                ),
            )
            return "NOT_INCLUDED", counterexample, generated

    return "INCLUDED", None, generated


def verify_polyhedral_equivalence(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    source_constraints: LinearConstraintSet,
    target_constraints: LinearConstraintSet,
    *,
    max_generated_rows: int = 100_000,
    max_intermediate_terms: int = 100_000,
) -> PolyhedralEquivalenceResult:
    """Exactly compare nonempty or empty rational polyhedra under x=A*y.

    First require the STRUCT-003 identity F(A*y)=A*G(y). Then check both
    inclusion directions by deciding every strict complement exactly.
    A feasible complement returns a rational counterexample state. If every
    complement is infeasible in both directions, the polyhedra are equal,
    including the case where both are empty.
    """
    if not isinstance(source_constraints, LinearConstraintSet):
        raise PolyhedralEquivalenceInputError(
            "source_constraints must be a LinearConstraintSet"
        )
    if not isinstance(target_constraints, LinearConstraintSet):
        raise PolyhedralEquivalenceInputError(
            "target_constraints must be a LinearConstraintSet"
        )
    if (
        isinstance(max_generated_rows, bool)
        or not isinstance(max_generated_rows, int)
        or max_generated_rows < 1
    ):
        raise PolyhedralEquivalenceInputError(
            "max_generated_rows must be a positive integer"
        )
    try:
        source_constraints.validate_for(source, "source")
        target_constraints.validate_for(target, "target")
    except ConstraintPreservationInputError as exc:
        raise PolyhedralEquivalenceInputError(str(exc)) from exc

    system_result = verify_linear_conjugacy(
        source,
        target,
        transformation_matrix,
        max_intermediate_terms=max_intermediate_terms,
    )
    scope = (
        "exact equality of rational polyhedra represented by finite conjunctions "
        "of non-strict affine half-spaces and affine equalities under x=A*y; "
        "bidirectional exact Fourier-Motzkin inclusion with rational counterexamples"
    )
    empty = dict(
        source_to_target_status="UNRESOLVED",
        target_to_source_status="UNRESOLVED",
        source_to_target_counterexample=None,
        target_to_source_counterexample=None,
        transformed_source_rows=(),
        target_rows=(),
        generated_rows=0,
        complete=False,
        scope=scope,
    )

    if system_result.status != SYSTEM_EQUIVALENT:
        return PolyhedralEquivalenceResult(
            status=DYNAMICAL_MAP_NOT_VERIFIED,
            system_verification=system_result,
            reason=(
                "polyhedral comparison was not attempted because the exact "
                f"dynamical map was not verified: {system_result.status}"
            ),
            **empty,
        )

    transformed_source = _domain_rows(
        source_constraints,
        source.variables,
        system_result.transformation_matrix,
    )
    target_rows = _domain_rows(target_constraints, target.variables)

    source_to_target_status, source_to_target_cex, used = _check_inclusion(
        transformed_source,
        target_rows,
        direction="TRANSFORMED_SOURCE_NOT_SUBSET_OF_TARGET",
        source_domain_rows=transformed_source,
        target_domain_rows=target_rows,
        dimension=target.dimension,
        remaining_budget=max_generated_rows,
    )

    target_to_source_status, target_to_source_cex, used_reverse = _check_inclusion(
        target_rows,
        transformed_source,
        direction="TARGET_NOT_SUBSET_OF_TRANSFORMED_SOURCE",
        source_domain_rows=transformed_source,
        target_domain_rows=target_rows,
        dimension=target.dimension,
        remaining_budget=max_generated_rows - used,
    )
    generated = used + used_reverse

    has_counterexample = (
        source_to_target_cex is not None or target_to_source_cex is not None
    )
    both_included = (
        source_to_target_status == "INCLUDED"
        and target_to_source_status == "INCLUDED"
    )
    if has_counterexample:
        status = POLYHEDRA_NOT_EQUIVALENT
        complete = True
        reason = (
            "at least one exact rational state satisfies one domain and "
            "violates a constraint of the other domain"
        )
    elif both_included:
        status = POLYHEDRA_EQUIVALENT
        complete = True
        reason = (
            "all strict complements of all destination constraints were "
            "proved infeasible in both directions by exact Fourier-Motzkin elimination"
        )
    else:
        status = UNRESOLVED_ELIMINATION_BUDGET
        complete = False
        reason = (
            "the exact elimination row budget was exhausted before both "
            "inclusion directions were completely adjudicated"
        )

    return PolyhedralEquivalenceResult(
        status=status,
        system_verification=system_result,
        source_to_target_status=source_to_target_status,
        target_to_source_status=target_to_source_status,
        source_to_target_counterexample=source_to_target_cex,
        target_to_source_counterexample=target_to_source_cex,
        transformed_source_rows=transformed_source,
        target_rows=target_rows,
        generated_rows=generated,
        complete=complete,
        scope=scope,
        reason=reason,
    )
