"""Exact, budgeted preservation checks for rational polyhedral state domains.

The source/target coordinate relation is x = A y. STRUCT-003 first verifies
the polynomial dynamics under this map. This module then proves equality of
the represented closed rational polyhedra by bidirectional implication
checking with exact Fourier-Motzkin elimination over rational inequalities.

A resource limit yields an explicit unresolved status; it is never converted
into a positive or negative domain verdict.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from .invariants import PolynomialVectorField
from .system_equivalence import (
    SYSTEM_EQUIVALENT,
    LinearSystemEquivalenceResult,
    verify_linear_conjugacy,
)

CONSTRAINT_DOMAIN_PRESERVED = "CONSTRAINT_DOMAIN_PRESERVED"
CONSTRAINT_DOMAIN_NOT_PRESERVED = "CONSTRAINT_DOMAIN_NOT_PRESERVED"
CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET = "CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET"
DYNAMICAL_MAP_NOT_VERIFIED = "DYNAMICAL_MAP_NOT_VERIFIED"

Rational = int | Fraction
CanonicalConstraint = tuple[str, tuple[Fraction, ...]]
# (coefficient vector, bound, is_strict) represents a·y <= b or a·y < b.
_Inequality = tuple[tuple[Fraction, ...], Fraction, bool]


class ConstraintPreservationInputError(ValueError):
    """Malformed exact linear-constraint input."""


class _PolyhedralBudgetExceeded(Exception):
    """Internal sentinel for exact elimination resource exhaustion."""


def _exact_rational(value: Rational, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise ConstraintPreservationInputError(
            f"{label} must contain only exact integers or fractions"
        )
    return Fraction(value)


def _text(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConstraintPreservationInputError(f"{label} must be a non-empty string")
    return value.strip()


def _validate_budget(value: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConstraintPreservationInputError(f"{label} must be a non-negative integer")
    return value


@dataclass(frozen=True)
class LinearConstraint:
    """One exact affine relation: coefficients·variables <= bound or = bound.

    Use relation="LE" for a non-strict inequality and relation="EQ" for an
    equality. A greater-than relation must be multiplied by -1 by the caller.
    """

    coefficients: tuple[Fraction, ...]
    relation: str
    bound: Fraction

    def __post_init__(self) -> None:
        if self.relation not in ("LE", "EQ"):
            raise ConstraintPreservationInputError("relation must be 'LE' or 'EQ'")
        if isinstance(self.coefficients, (str, bytes)):
            raise ConstraintPreservationInputError(
                "coefficients must be a non-empty sequence of exact rationals"
            )
        try:
            raw = tuple(self.coefficients)
        except TypeError as exc:
            raise ConstraintPreservationInputError(
                "coefficients must be a non-empty sequence of exact rationals"
            ) from exc
        if not raw:
            raise ConstraintPreservationInputError(
                "coefficients must contain at least one entry"
            )
        object.__setattr__(
            self,
            "coefficients",
            tuple(_exact_rational(value, "coefficients") for value in raw),
        )
        object.__setattr__(self, "bound", _exact_rational(self.bound, "bound"))


@dataclass(frozen=True)
class LinearConstraintSet:
    """A conjunction of exact linear constraints in a named variable order.

    An empty constraints tuple denotes the unconstrained state space. Variable
    names must be unique. Constraint coefficient vectors use this order.
    """

    variables: tuple[str, ...]
    constraints: tuple[LinearConstraint, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.variables, (str, bytes)):
            raise ConstraintPreservationInputError(
                "variables must be a non-empty sequence of names"
            )
        try:
            variables = tuple(_text(value, "variable name") for value in self.variables)
        except TypeError as exc:
            raise ConstraintPreservationInputError(
                "variables must be a non-empty sequence of names"
            ) from exc
        if not variables:
            raise ConstraintPreservationInputError("variables must not be empty")
        if len(set(variables)) != len(variables):
            raise ConstraintPreservationInputError("variable names must be unique")
        object.__setattr__(self, "variables", variables)

        if isinstance(self.constraints, (str, bytes)):
            raise ConstraintPreservationInputError(
                "constraints must be a sequence of LinearConstraint values"
            )
        try:
            constraints = tuple(self.constraints)
        except TypeError as exc:
            raise ConstraintPreservationInputError(
                "constraints must be a sequence of LinearConstraint values"
            ) from exc
        if any(not isinstance(item, LinearConstraint) for item in constraints):
            raise ConstraintPreservationInputError(
                "constraints must contain only LinearConstraint values"
            )
        if any(len(item.coefficients) != len(variables) for item in constraints):
            raise ConstraintPreservationInputError(
                "each constraint coefficient vector must match the variable count"
            )
        object.__setattr__(self, "constraints", constraints)

    def validate_for(self, field: PolynomialVectorField, label: str) -> None:
        if not isinstance(field, PolynomialVectorField):
            raise ConstraintPreservationInputError(f"{label} field is invalid")
        if len(self.variables) != field.dimension or set(self.variables) != set(field.variables):
            raise ConstraintPreservationInputError(
                f"{label} constraint variables must match the vector-field variables exactly"
            )


@dataclass(frozen=True)
class ConstraintPreservationResult:
    """Exact domain result, gated by the STRUCT-003 dynamics referee."""

    status: str
    system_verification: LinearSystemEquivalenceResult
    source_variables: tuple[str, ...]
    target_variables: tuple[str, ...]
    transformed_source_constraints: tuple[CanonicalConstraint, ...]
    target_constraints: tuple[CanonicalConstraint, ...]
    unmatched_transformed_source_constraints: tuple[CanonicalConstraint, ...]
    unmatched_target_constraints: tuple[CanonicalConstraint, ...]
    complete: bool
    scope: str
    reason: str
    failed_inclusions: tuple[tuple[str, CanonicalConstraint], ...] = ()
    generated_rows: int = 0
    elimination_pairs: int = 0


@dataclass
class _Budget:
    max_generated_rows: int
    max_elimination_pairs: int
    generated_rows: int = 0
    elimination_pairs: int = 0

    def consume(self, rows: int, pairs: int) -> None:
        if self.generated_rows + rows > self.max_generated_rows:
            raise _PolyhedralBudgetExceeded
        if self.elimination_pairs + pairs > self.max_elimination_pairs:
            raise _PolyhedralBudgetExceeded
        self.generated_rows += rows
        self.elimination_pairs += pairs


def _canonicalize(relation: str, augmented: tuple[Fraction, ...]) -> CanonicalConstraint:
    """Normalize scalar multiples without reversing an inequality."""
    first_nonzero = next((value for value in augmented if value), None)
    if first_nonzero is None:
        return relation, augmented
    scale = first_nonzero if relation == "EQ" else abs(first_nonzero)
    return relation, tuple(value / scale for value in augmented)


def _ordered_coefficients(
    constraint: LinearConstraint,
    declared_variables: tuple[str, ...],
    required_order: tuple[str, ...],
) -> tuple[Fraction, ...]:
    index = {name: position for position, name in enumerate(declared_variables)}
    return tuple(constraint.coefficients[index[name]] for name in required_order)


def _transformed_source_atoms(
    constraints: LinearConstraintSet,
    source_order: tuple[str, ...],
    target_order: tuple[str, ...],
    matrix: tuple[tuple[Fraction, ...], ...],
) -> tuple[CanonicalConstraint, ...]:
    atoms = set()
    for constraint in constraints.constraints:
        source_coefficients = _ordered_coefficients(
            constraint, constraints.variables, source_order
        )
        target_coefficients = tuple(
            sum(
                source_coefficients[row] * matrix[row][column]
                for row in range(len(source_order))
            )
            for column in range(len(target_order))
        )
        atoms.add(
            _canonicalize(
                constraint.relation,
                target_coefficients + (constraint.bound,),
            )
        )
    return tuple(sorted(atoms))


def _target_atoms(
    constraints: LinearConstraintSet,
    target_order: tuple[str, ...],
) -> tuple[CanonicalConstraint, ...]:
    atoms = set()
    for constraint in constraints.constraints:
        coefficients = _ordered_coefficients(
            constraint, constraints.variables, target_order
        )
        atoms.add(
            _canonicalize(
                constraint.relation,
                coefficients + (constraint.bound,),
            )
        )
    return tuple(sorted(atoms))


def _as_halfspaces(
    constraints: LinearConstraintSet,
    required_order: tuple[str, ...],
    *,
    source_order: tuple[str, ...] | None = None,
    matrix: tuple[tuple[Fraction, ...], ...] | None = None,
) -> tuple[_Inequality, ...]:
    """Convert constraints to <= rows, optionally substituting x=A*y."""
    rows: set[_Inequality] = set()
    for constraint in constraints.constraints:
        coefficients = _ordered_coefficients(
            constraint,
            constraints.variables,
            source_order or required_order,
        )
        if matrix is not None:
            coefficients = tuple(
                sum(
                    coefficients[row] * matrix[row][column]
                    for row in range(len(coefficients))
                )
                for column in range(len(required_order))
            )
        bound = constraint.bound
        rows.add((coefficients, bound, False))
        if constraint.relation == "EQ":
            rows.add((tuple(-value for value in coefficients), -bound, False))
    return tuple(sorted(rows))


def _normalize_inequality(row: _Inequality) -> _Inequality:
    coefficients, bound, strict = row
    first = next((value for value in coefficients if value), None)
    if first is None:
        return tuple(coefficients), Fraction(bound), bool(strict)
    # Positive scaling only: sign/orientation is retained.
    scale = abs(first)
    return (
        tuple(value / scale for value in coefficients),
        Fraction(bound) / scale,
        bool(strict),
    )


def _simplify_rows(
    rows: Sequence[_Inequality],
) -> tuple[list[_Inequality] | None, bool]:
    """Normalize/deduplicate rows; return None if a constant contradiction occurs."""
    normalized: set[_Inequality] = set()
    for raw in rows:
        coefficients, bound, strict = _normalize_inequality(raw)
        if all(value == 0 for value in coefficients):
            if (strict and bound <= 0) or (not strict and bound < 0):
                return None, True
            # 0 < b or 0 <= b with b >= 0 imposes no restriction.
            continue
        normalized.add((coefficients, bound, strict))
    return sorted(normalized), False


def _fourier_motzkin_feasible(
    rows: Sequence[_Inequality],
    dimension: int,
    budget: _Budget,
) -> bool:
    """Exact rational feasibility; strictness propagates by logical OR."""
    current, infeasible = _simplify_rows(rows)
    if infeasible:
        return False
    assert current is not None

    remaining_columns = set(range(dimension))
    while remaining_columns:
        # Deterministic minimum-product elimination reduces intermediate growth.
        counts = []
        for column in remaining_columns:
            positive = sum(row[0][column] > 0 for row in current)
            negative = sum(row[0][column] < 0 for row in current)
            counts.append((positive * negative, column, positive, negative))
        _, column, positive_count, negative_count = min(counts)
        positive = [row for row in current if row[0][column] > 0]
        negative = [row for row in current if row[0][column] < 0]
        zero = [row for row in current if row[0][column] == 0]
        pairs = positive_count * negative_count
        candidate_count = len(zero) + pairs
        budget.consume(candidate_count, pairs)

        projected: list[_Inequality] = list(zero)
        for upper in positive:
            upper_coefficient = upper[0][column]
            for lower in negative:
                lower_coefficient = lower[0][column]
                # Positive combinations cancel the selected variable.
                multiplier_upper = -lower_coefficient
                multiplier_lower = upper_coefficient
                coefficients = tuple(
                    multiplier_upper * upper[0][j]
                    + multiplier_lower * lower[0][j]
                    for j in range(dimension)
                )
                bound = (
                    multiplier_upper * upper[1]
                    + multiplier_lower * lower[1]
                )
                strict = upper[2] or lower[2]
                projected.append((coefficients, bound, strict))

        current, infeasible = _simplify_rows(projected)
        if infeasible:
            return False
        assert current is not None
        remaining_columns.remove(column)

    # All coefficients are eliminated; any impossible constant would have
    # been rejected by _simplify_rows. No remaining rows means feasible.
    return True


def _implication_holds(
    premise: Sequence[_Inequality],
    consequence: _Inequality,
    dimension: int,
    budget: _Budget,
) -> bool:
    """Check P => a·x<=b by testing P ∩ {a·x>b} for feasibility."""
    coefficients, bound, _strict = consequence
    complement: _Inequality = (
        tuple(-value for value in coefficients),
        -bound,
        True,
    )
    return not _fourier_motzkin_feasible(
        (*premise, complement),
        dimension,
        budget,
    )


def _polyhedra_equal(
    left: Sequence[_Inequality],
    right: Sequence[_Inequality],
    dimension: int,
    budget: _Budget,
) -> tuple[bool, tuple[tuple[str, CanonicalConstraint], ...]]:
    """Check both inclusions by exact implication; equalities are paired rows."""
    failed: list[tuple[str, CanonicalConstraint]] = []
    for row in right:
        if not _implication_holds(left, row, dimension, budget):
            failed.append(("source_not_subset_target", ("LE", row[0] + (row[1],))))
    for row in left:
        if not _implication_holds(right, row, dimension, budget):
            failed.append(("target_not_subset_source", ("LE", row[0] + (row[1],))))
    return not failed, tuple(failed)


def adjudicate_linear_constraint_preservation(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    source_constraints: LinearConstraintSet,
    target_constraints: LinearConstraintSet,
    *,
    max_intermediate_terms: int = 100_000,
    max_generated_rows: int = 100_000,
    max_elimination_pairs: int = 1_000_000,
) -> ConstraintPreservationResult:
    """Verify exact equality of rational polyhedral domains under x=A*y.

    STRUCT-003 first verifies F(A*y)=A*G(y) over Q. Then source and target
    affine constraints are converted to rational half-spaces. Equality is
    adjudicated by bidirectional implication using exact Fourier-Motzkin
    elimination. If a generated-row or elimination-pair budget is exhausted,
    the result is UNRESOLVED, never a false positive or negative.
    """
    if not isinstance(source_constraints, LinearConstraintSet):
        raise ConstraintPreservationInputError(
            "source_constraints must be a LinearConstraintSet"
        )
    if not isinstance(target_constraints, LinearConstraintSet):
        raise ConstraintPreservationInputError(
            "target_constraints must be a LinearConstraintSet"
        )
    max_generated_rows = _validate_budget(max_generated_rows, "max_generated_rows")
    max_elimination_pairs = _validate_budget(max_elimination_pairs, "max_elimination_pairs")
    source_constraints.validate_for(source, "source")
    target_constraints.validate_for(target, "target")

    system_result = verify_linear_conjugacy(
        source,
        target,
        transformation_matrix,
        max_intermediate_terms=max_intermediate_terms,
    )
    scope = (
        "exact equality of finite conjunctions of rational non-strict affine "
        "half-spaces and affine equalities under x=A*y, checked by bidirectional "
        "implication and exact Fourier-Motzkin elimination; bounded by explicit "
        "generated-row and elimination-pair budgets"
    )
    if system_result.status != SYSTEM_EQUIVALENT:
        return ConstraintPreservationResult(
            status=DYNAMICAL_MAP_NOT_VERIFIED,
            system_verification=system_result,
            source_variables=source.variables,
            target_variables=target.variables,
            transformed_source_constraints=(),
            target_constraints=(),
            unmatched_transformed_source_constraints=(),
            unmatched_target_constraints=(),
            complete=system_result.complete,
            scope=scope,
            reason=(
                "constraint-domain preservation was not adjudicated because "
                f"the exact dynamical map was not verified: {system_result.status}"
            ),
        )

    transformed_atoms = _transformed_source_atoms(
        source_constraints,
        source.variables,
        target.variables,
        system_result.transformation_matrix,
    )
    target_atoms = _target_atoms(target_constraints, target.variables)
    transformed_set = set(transformed_atoms)
    target_set = set(target_atoms)
    unmatched_transformed = tuple(sorted(transformed_set - target_set))
    unmatched_target = tuple(sorted(target_set - transformed_set))

    source_rows = _as_halfspaces(
        source_constraints,
        target.variables,
        source_order=source.variables,
        matrix=system_result.transformation_matrix,
    )
    target_rows = _as_halfspaces(target_constraints, target.variables)
    budget = _Budget(max_generated_rows, max_elimination_pairs)
    try:
        preserved, failed = _polyhedra_equal(
            source_rows,
            target_rows,
            target.dimension,
            budget,
        )
    except _PolyhedralBudgetExceeded:
        return ConstraintPreservationResult(
            status=CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET,
            system_verification=system_result,
            source_variables=source.variables,
            target_variables=target.variables,
            transformed_source_constraints=transformed_atoms,
            target_constraints=target_atoms,
            unmatched_transformed_source_constraints=unmatched_transformed,
            unmatched_target_constraints=unmatched_target,
            complete=False,
            scope=scope,
            reason=(
                "exact polyhedral implication exceeded max_generated_rows or "
                "max_elimination_pairs; no preserved/not-preserved verdict was produced"
            ),
            generated_rows=budget.generated_rows,
            elimination_pairs=budget.elimination_pairs,
        )

    return ConstraintPreservationResult(
        status=(
            CONSTRAINT_DOMAIN_PRESERVED
            if preserved
            else CONSTRAINT_DOMAIN_NOT_PRESERVED
        ),
        system_verification=system_result,
        source_variables=source.variables,
        target_variables=target.variables,
        transformed_source_constraints=transformed_atoms,
        target_constraints=target_atoms,
        unmatched_transformed_source_constraints=unmatched_transformed,
        unmatched_target_constraints=unmatched_target,
        complete=True,
        scope=scope,
        reason=(
            "both exact polyhedral inclusions were proved by rational Fourier-Motzkin elimination"
            if preserved
            else "an exact strict-complement feasibility check disproved at least one set inclusion"
        ),
        failed_inclusions=failed,
        generated_rows=budget.generated_rows,
        elimination_pairs=budget.elimination_pairs,
    )
