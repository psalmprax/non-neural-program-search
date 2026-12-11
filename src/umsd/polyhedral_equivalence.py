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
from .rational_budget import (
    ArithmeticOperationBudgetExceeded,
    CoefficientBitBudgetExceeded,
    ExactRationalBudget,
)
from .system_equivalence import (
    SYSTEM_EQUIVALENT,
    UNRESOLVED_BUDGET as SYSTEM_UNRESOLVED_EXPANSION_BUDGET,
    SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
    SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
    DEFAULT_MAX_ARITHMETIC_OPERATIONS,
    LinearSystemEquivalenceResult,
    verify_linear_conjugacy,
)

POLYHEDRA_EQUIVALENT = "POLYHEDRA_EQUIVALENT"
POLYHEDRA_NOT_EQUIVALENT = "POLYHEDRA_NOT_EQUIVALENT"
UNRESOLVED_ELIMINATION_BUDGET = "UNRESOLVED_ELIMINATION_BUDGET"
UNRESOLVED_DYNAMICAL_BUDGET = "UNRESOLVED_DYNAMICAL_BUDGET"
UNRESOLVED_COEFFICIENT_BUDGET = "UNRESOLVED_COEFFICIENT_BUDGET"
UNRESOLVED_ARITHMETIC_BUDGET = "UNRESOLVED_ARITHMETIC_BUDGET"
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
    max_coefficient_bits: int = 16_384
    largest_coefficient_bits: int = 0
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS
    arithmetic_operations: int = 0


def _exact(value: Rational, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise PolyhedralEquivalenceInputError(
            f"{label} must contain only exact integers or fractions"
        )
    return Fraction(value)


def _normalise_rows(
    rows: Sequence[InequalityRow],
    dimension: int,
    coefficient_budget: ExactRationalBudget | None = None,
) -> tuple[InequalityRow, ...] | None:
    """Drop tautologies, detect constant contradictions, and deduplicate rows."""
    normalized: set[InequalityRow] = set()
    for coefficients, bound, strict in rows:
        if coefficient_budget is not None:
            coefficient_budget.check_row((coefficients, bound, strict))
        if len(coefficients) != dimension:
            raise PolyhedralEquivalenceInputError(
                "internal inequality row has an inconsistent dimension"
            )
        if all(value == 0 for value in coefficients):
            if (strict and bound <= 0) or (not strict and bound < 0):
                return None
            continue

        first = next(value for value in coefficients if value)
        # Positive scaling preserves LE/LT orientation; count the sign
        # operation when the first coefficient is negative.
        scale = (
            coefficient_budget.negate(first)
            if coefficient_budget is not None and first < 0
            else abs(first)
        )
        if coefficient_budget is None:
            normalized_row = (
                tuple(value / scale for value in coefficients),
                bound / scale,
                bool(strict),
            )
        else:
            normalized_row = (
                tuple(coefficient_budget.divide(value, scale) for value in coefficients),
                coefficient_budget.divide(bound, scale),
                bool(strict),
            )
        if coefficient_budget is not None:
            coefficient_budget.check_row(normalized_row)
        normalized.add(normalized_row)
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
    coefficient_budget: ExactRationalBudget | None = None,
) -> bool:
    for value in point:
        if coefficient_budget is not None:
            coefficient_budget.check(value)
    for coefficients, bound, strict in rows:
        total = Fraction(0)
        for coefficient, value in zip(coefficients, point):
            if coefficient_budget is not None:
                coefficient_budget.check(coefficient)
                coefficient_budget.check(value)
            product = (
                coefficient_budget.multiply(coefficient, value)
                if coefficient_budget is not None else coefficient * value
            )
            total = (
                coefficient_budget.add(total, product)
                if coefficient_budget is not None else total + product
            )
        if total >= bound if strict else total > bound:
            return False
    return True


def _eliminate_one(
    rows: tuple[InequalityRow, ...],
    active_variables: tuple[int, ...],
    selected_position: int,
    remaining_budget: int,
    coefficient_budget: ExactRationalBudget | None = None,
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
            multiplier_upper = (
                coefficient_budget.negate(lower_coefficient)
                if coefficient_budget is not None else -lower_coefficient
            )
            multiplier_lower = upper_coefficient
            combined_values = []
            for index in range(len(active_variables)):
                if index == selected_position:
                    continue
                if coefficient_budget is not None:
                    left_product = coefficient_budget.multiply(multiplier_upper, upper[0][index])
                    right_product = coefficient_budget.multiply(multiplier_lower, lower[0][index])
                    combined_value = coefficient_budget.add(left_product, right_product)
                else:
                    left_product = multiplier_upper * upper[0][index]
                    right_product = multiplier_lower * lower[0][index]
                    combined_value = left_product + right_product
                combined_values.append(combined_value)
            combined = tuple(combined_values)
            if coefficient_budget is not None:
                left_bound = coefficient_budget.multiply(multiplier_upper, upper[1])
                right_bound = coefficient_budget.multiply(multiplier_lower, lower[1])
                combined_bound = coefficient_budget.add(left_bound, right_bound)
            else:
                left_bound = multiplier_upper * upper[1]
                right_bound = multiplier_lower * lower[1]
                combined_bound = left_bound + right_bound
            projected.append(
                (
                    combined,
                    combined_bound,
                    upper[2] or lower[2],
                )
            )

    normalized = _normalise_rows(
        projected,
        len(active_variables) - 1,
        coefficient_budget=coefficient_budget,
    )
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
    coefficient_budget: ExactRationalBudget | None = None,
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
            rest = Fraction(0)
            for position, variable in enumerate(active_variables):
                if position == selected_position:
                    continue
                product = (
                    coefficient_budget.multiply(coefficients[position], assigned[variable])
                    if coefficient_budget is not None
                    else coefficients[position] * assigned[variable]
                )
                rest = (
                    coefficient_budget.add(rest, product)
                    if coefficient_budget is not None else rest + product
                )

            if coefficient == 0:
                valid = rest < bound if strict else rest <= bound
                if not valid:
                    return None
                continue

            numerator = (
                coefficient_budget.subtract(bound, rest)
                if coefficient_budget is not None else bound - rest
            )
            endpoint = (
                coefficient_budget.divide(numerator, coefficient)
                if coefficient_budget is not None else numerator / coefficient
            )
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
                midpoint_sum = (
                    coefficient_budget.add(lower_value, upper_value)
                    if coefficient_budget is not None else lower_value + upper_value
                )
                chosen = (
                    coefficient_budget.divide(midpoint_sum, 2)
                    if coefficient_budget is not None else midpoint_sum / 2
                )
        elif lower_value is not None:
            chosen = (
                coefficient_budget.add(lower_value, 1)
                if coefficient_budget is not None and lower_strict
                else lower_value + 1 if lower_strict else lower_value
            )
        elif upper_value is not None:
            chosen = (
                coefficient_budget.subtract(upper_value, 1)
                if coefficient_budget is not None and upper_strict
                else upper_value - 1 if upper_strict else upper_value
            )
        else:
            chosen = Fraction(0)

        if coefficient_budget is not None:
            coefficient_budget.check(chosen)
        assigned[selected_variable] = chosen

    if len(assigned) != dimension:
        return None
    point = tuple(assigned[index] for index in range(dimension))
    if not _rows_satisfied(point, original_rows, coefficient_budget):
        return None
    return point


def _fourier_motzkin_witness(
    rows: Sequence[InequalityRow],
    dimension: int,
    max_generated_rows: int,
    coefficient_budget: ExactRationalBudget | None = None,
) -> tuple[str, tuple[Fraction, ...] | None, int]:
    """Return FEASIBLE/INFEASIBLE/UNRESOLVED plus a checked rational witness."""
    generated = len(rows)
    try:
        normalized = _normalise_rows(rows, dimension, coefficient_budget)
    except CoefficientBitBudgetExceeded:
        return UNRESOLVED_COEFFICIENT_BUDGET, None, generated
    except ArithmeticOperationBudgetExceeded:
        return UNRESOLVED_ARITHMETIC_BUDGET, None, generated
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

        try:
            projected, count, exceeded = _eliminate_one(
                current_rows,
                active_variables,
                selected_position,
                max_generated_rows - generated,
                coefficient_budget,
            )
        except CoefficientBitBudgetExceeded:
            return UNRESOLVED_COEFFICIENT_BUDGET, None, generated
        except ArithmeticOperationBudgetExceeded:
            return UNRESOLVED_ARITHMETIC_BUDGET, None, generated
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

    try:
        point = _back_substitute(history, dimension, original_rows, coefficient_budget)
    except CoefficientBitBudgetExceeded:
        return UNRESOLVED_COEFFICIENT_BUDGET, None, generated
    except ArithmeticOperationBudgetExceeded:
        return UNRESOLVED_ARITHMETIC_BUDGET, None, generated
    if point is None:
        # A failed reconstruction is not evidence of infeasibility.
        return "UNRESOLVED", None, generated
    return "FEASIBLE", point, generated


def _domain_rows(
    constraints: LinearConstraintSet,
    vector_field_order: tuple[str, ...],
    transformation_matrix: tuple[tuple[Fraction, ...], ...] | None = None,
    coefficient_budget: ExactRationalBudget | None = None,
) -> tuple[tuple[tuple[Fraction, ...], Fraction], ...]:
    """Build ordered <= rows and transform source coefficients by x=A*y."""
    index = {name: position for position, name in enumerate(constraints.variables)}
    rows: list[tuple[tuple[Fraction, ...], Fraction]] = []
    for constraint in constraints.constraints:
        ordered = tuple(
            constraint.coefficients[index[name]] for name in vector_field_order
        )
        if transformation_matrix is not None:
            transformed = []
            for column in range(len(vector_field_order)):
                total = Fraction(0)
                for row in range(len(vector_field_order)):
                    product = (
                        coefficient_budget.multiply(ordered[row], transformation_matrix[row][column])
                        if coefficient_budget is not None
                        else ordered[row] * transformation_matrix[row][column]
                    )
                    total = (
                        coefficient_budget.add(total, product)
                        if coefficient_budget is not None else total + product
                    )
                transformed.append(total)
            coefficients = tuple(transformed)
        else:
            coefficients = ordered

        rows.append((coefficients, constraint.bound))
        if coefficient_budget is not None:
            coefficient_budget.check_row((coefficients, constraint.bound, False))
        if constraint.relation == "EQ":
            if coefficient_budget is not None:
                opposite = (
                    tuple(coefficient_budget.negate(value) for value in coefficients),
                    coefficient_budget.negate(constraint.bound),
                )
                coefficient_budget.check_row((opposite[0], opposite[1], False))
            else:
                opposite = (tuple(-value for value in coefficients), -constraint.bound)
            rows.append(opposite)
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
    coefficient_budget: ExactRationalBudget | None = None,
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
            tuple(
                coefficient_budget.negate(value)
                if coefficient_budget is not None else -value
                for value in coefficients
            ),
            coefficient_budget.negate(bound) if coefficient_budget is not None else -bound,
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
            coefficient_budget,
        )
        generated += used
        if status in (
            "UNRESOLVED",
            UNRESOLVED_COEFFICIENT_BUDGET,
            UNRESOLVED_ARITHMETIC_BUDGET,
        ):
            return status, None, generated
        if status == "FEASIBLE":
            assert point is not None
            try:
                source_satisfied = _rows_satisfied(
                    point,
                    tuple((a, b, False) for a, b in source_domain_rows),
                    coefficient_budget,
                )
                target_satisfied = _rows_satisfied(
                    point,
                    tuple((a, b, False) for a, b in target_domain_rows),
                    coefficient_budget,
                )
            except CoefficientBitBudgetExceeded:
                return UNRESOLVED_COEFFICIENT_BUDGET, None, generated
            except ArithmeticOperationBudgetExceeded:
                return UNRESOLVED_ARITHMETIC_BUDGET, None, generated
            counterexample = LinearDomainCounterexample(
                direction=direction,
                point=point,
                violated_row_index=row_index,
                violated_row=(coefficients, bound),
                source_domain_satisfied=source_satisfied,
                target_domain_satisfied=target_satisfied,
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
    max_coefficient_bits: int = 16_384,
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS,
) -> PolyhedralEquivalenceResult:
    """Exactly compare nonempty or empty rational polyhedra under x=A*y.

    First require the STRUCT-003 identity F(A*y)=A*G(y). Then check both
    inclusion directions by deciding every strict complement exactly.
    A feasible complement returns a rational counterexample state. If every
    complement is infeasible in both directions, the polyhedra are equal,
    including the case where both are empty. Exact rational growth is bounded
    by max_coefficient_bits and max_arithmetic_operations in the prerequisite
    STRUCT-003 verifier; exhaustion returns unresolved, never a verdict.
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
    if (
        isinstance(max_coefficient_bits, bool)
        or not isinstance(max_coefficient_bits, int)
        or max_coefficient_bits < 1
    ):
        raise PolyhedralEquivalenceInputError(
            "max_coefficient_bits must be a positive integer"
        )
    if (
        isinstance(max_arithmetic_operations, bool)
        or not isinstance(max_arithmetic_operations, int)
        or max_arithmetic_operations < 1
    ):
        raise PolyhedralEquivalenceInputError(
            "max_arithmetic_operations must be a positive integer"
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
        max_coefficient_bits=max_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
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
        max_coefficient_bits=max_coefficient_bits,
        largest_coefficient_bits=system_result.largest_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
        arithmetic_operations=system_result.arithmetic_operations,
    )

    if system_result.status == SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET:
        return PolyhedralEquivalenceResult(
            status=UNRESOLVED_COEFFICIENT_BUDGET,
            system_verification=system_result,
            reason=(
                "polyhedral comparison was not attempted because STRUCT-003 "
                "exceeded max_coefficient_bits during matrix-rank verification "
                "or polynomial conjugacy expansion"
            ),
            largest_coefficient_bits=system_result.largest_coefficient_bits,
            **{key: value for key, value in empty.items() if key != "largest_coefficient_bits"},
        )

    if system_result.status == SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET:
        return PolyhedralEquivalenceResult(
            status=UNRESOLVED_ARITHMETIC_BUDGET,
            system_verification=system_result,
            reason=(
                "polyhedral comparison was not attempted because STRUCT-003 "
                "exceeded max_arithmetic_operations during exact rational computation"
            ),
            **empty,
        )

    if system_result.status == SYSTEM_UNRESOLVED_EXPANSION_BUDGET:
        return PolyhedralEquivalenceResult(
            status=UNRESOLVED_DYNAMICAL_BUDGET,
            system_verification=system_result,
            reason=(
                "polyhedral comparison was not attempted because STRUCT-003 "
                "exceeded max_intermediate_terms during polynomial expansion"
            ),
            **empty,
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

    try:
        coefficient_budget = ExactRationalBudget(
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
    except ValueError as exc:
        raise PolyhedralEquivalenceInputError(str(exc)) from exc

    try:
        for constraints in (source_constraints, target_constraints):
            for constraint in constraints.constraints:
                for value in constraint.coefficients:
                    coefficient_budget.check(value)
                coefficient_budget.check(constraint.bound)
        for row in system_result.transformation_matrix:
            for value in row:
                coefficient_budget.check(value)

        transformed_source = _domain_rows(
            source_constraints,
            source.variables,
            system_result.transformation_matrix,
            coefficient_budget,
        )
        target_rows = _domain_rows(
            target_constraints,
            target.variables,
            coefficient_budget=coefficient_budget,
        )
        for row in transformed_source:
            coefficient_budget.check_row((row[0], row[1], False))
        for row in target_rows:
            coefficient_budget.check_row((row[0], row[1], False))
    except CoefficientBitBudgetExceeded:
        return PolyhedralEquivalenceResult(
            status=UNRESOLVED_COEFFICIENT_BUDGET,
            system_verification=system_result,
            source_to_target_status="UNRESOLVED",
            target_to_source_status="UNRESOLVED",
            source_to_target_counterexample=None,
            target_to_source_counterexample=None,
            transformed_source_rows=(),
            target_rows=(),
            generated_rows=0,
            complete=False,
            scope=scope,
            reason=(
                "an input or transformed rational coefficient exceeded "
                "max_coefficient_bits before polyhedral adjudication"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=max(
                coefficient_budget.largest_coefficient_bits,
                system_result.largest_coefficient_bits,
            ),
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=coefficient_budget.arithmetic_operations,
        )
    except ArithmeticOperationBudgetExceeded:
        return PolyhedralEquivalenceResult(
            status=UNRESOLVED_ARITHMETIC_BUDGET,
            system_verification=system_result,
            source_to_target_status="UNRESOLVED",
            target_to_source_status="UNRESOLVED",
            source_to_target_counterexample=None,
            target_to_source_counterexample=None,
            transformed_source_rows=(),
            target_rows=(),
            generated_rows=0,
            complete=False,
            scope=scope,
            reason=(
                "exact rational operation budget was exhausted while transforming "
                "the declared domains; no equivalence or non-equivalence verdict was produced"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=max(
                coefficient_budget.largest_coefficient_bits,
                system_result.largest_coefficient_bits,
            ),
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=coefficient_budget.arithmetic_operations,
        )

    try:
        source_to_target_status, source_to_target_cex, used = _check_inclusion(
            transformed_source,
            target_rows,
            direction="TRANSFORMED_SOURCE_NOT_SUBSET_OF_TARGET",
            source_domain_rows=transformed_source,
            target_domain_rows=target_rows,
            dimension=target.dimension,
            remaining_budget=max_generated_rows,
            coefficient_budget=coefficient_budget,
        )
    except CoefficientBitBudgetExceeded:
        source_to_target_status = UNRESOLVED_COEFFICIENT_BUDGET
        source_to_target_cex = None
        used = 0
    except ArithmeticOperationBudgetExceeded:
        source_to_target_status = UNRESOLVED_ARITHMETIC_BUDGET
        source_to_target_cex = None
        used = 0

    if source_to_target_status in (
        "UNRESOLVED",
        UNRESOLVED_COEFFICIENT_BUDGET,
        UNRESOLVED_ARITHMETIC_BUDGET,
    ):
        target_to_source_status = "UNRESOLVED"
        target_to_source_cex = None
        used_reverse = 0
    else:
        try:
            target_to_source_status, target_to_source_cex, used_reverse = _check_inclusion(
                target_rows,
                transformed_source,
                direction="TARGET_NOT_SUBSET_OF_TRANSFORMED_SOURCE",
                source_domain_rows=transformed_source,
                target_domain_rows=target_rows,
                dimension=target.dimension,
                remaining_budget=max_generated_rows - used,
                coefficient_budget=coefficient_budget,
            )
        except CoefficientBitBudgetExceeded:
            target_to_source_status = UNRESOLVED_COEFFICIENT_BUDGET
            target_to_source_cex = None
            used_reverse = 0
        except ArithmeticOperationBudgetExceeded:
            target_to_source_status = UNRESOLVED_ARITHMETIC_BUDGET
            target_to_source_cex = None
            used_reverse = 0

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
    elif (
        source_to_target_status == UNRESOLVED_ARITHMETIC_BUDGET
        or target_to_source_status == UNRESOLVED_ARITHMETIC_BUDGET
    ):
        status = UNRESOLVED_ARITHMETIC_BUDGET
        complete = False
        reason = (
            "the exact Fourier-Motzkin computation exceeded "
            "max_arithmetic_operations; no equivalence or non-equivalence verdict was produced"
        )
    elif (
        source_to_target_status == UNRESOLVED_COEFFICIENT_BUDGET
        or target_to_source_status == UNRESOLVED_COEFFICIENT_BUDGET
    ):
        status = UNRESOLVED_COEFFICIENT_BUDGET
        complete = False
        reason = (
            "the exact Fourier-Motzkin computation exceeded max_coefficient_bits; "
            "no equivalence or non-equivalence verdict was produced"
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
        max_coefficient_bits=max_coefficient_bits,
        largest_coefficient_bits=max(
            coefficient_budget.largest_coefficient_bits,
            system_result.largest_coefficient_bits,
        ),
        max_arithmetic_operations=max_arithmetic_operations,
        arithmetic_operations=coefficient_budget.arithmetic_operations,
    )
