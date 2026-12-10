"""Exact preservation checks for finite conjunctions of linear state constraints.

The supported source/target coordinate relation is x = A y, where A is
supplied and independently verified by STRUCT-003. This module checks closed
affine half-spaces (c·z <= b) and affine equalities (c·z = b) over Q.

The referee matches normalized atomic constraints exactly, modulo positive
rational scaling for inequalities and nonzero rational scaling for
equalities. This is a sound sufficient certificate for equality of the
represented conjunctions, not a complete polyhedral-equivalence algorithm:
logically equivalent domains with different/redundant decompositions may be
reported as not preserved.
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
DYNAMICAL_MAP_NOT_VERIFIED = "DYNAMICAL_MAP_NOT_VERIFIED"

Rational = int | Fraction
CanonicalConstraint = tuple[str, tuple[Fraction, ...]]


class ConstraintPreservationInputError(ValueError):
    """Malformed exact linear-constraint input."""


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
    """Exact domain-constraint result, gated by the STRUCT-003 dynamics referee."""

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


def adjudicate_linear_constraint_preservation(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    source_constraints: LinearConstraintSet,
    target_constraints: LinearConstraintSet,
    *,
    max_intermediate_terms: int = 100_000,
) -> ConstraintPreservationResult:
    """Verify that x=A*y carries the target conjunction exactly onto the source.

    STRUCT-003 first verifies F(A*y)=A*G(y) over Q. Then every source relation
    is substituted with x=A*y and normalized. A pass requires the resulting
    set of atomic target-coordinate relations to equal the target set exactly.
    """
    if not isinstance(source_constraints, LinearConstraintSet):
        raise ConstraintPreservationInputError(
            "source_constraints must be a LinearConstraintSet"
        )
    if not isinstance(target_constraints, LinearConstraintSet):
        raise ConstraintPreservationInputError(
            "target_constraints must be a LinearConstraintSet"
        )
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
        "half-spaces and affine equalities under x=A*y, after exact dynamical "
        "conjugacy verification; not a complete polyhedral-equivalence algorithm"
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

    transformed = _transformed_source_atoms(
        source_constraints,
        source.variables,
        target.variables,
        system_result.transformation_matrix,
    )
    target_atoms = _target_atoms(target_constraints, target.variables)
    transformed_set = set(transformed)
    target_set = set(target_atoms)
    unmatched_transformed = tuple(sorted(transformed_set - target_set))
    unmatched_target = tuple(sorted(target_set - transformed_set))
    preserved = not unmatched_transformed and not unmatched_target

    return ConstraintPreservationResult(
        status=(
            CONSTRAINT_DOMAIN_PRESERVED
            if preserved
            else CONSTRAINT_DOMAIN_NOT_PRESERVED
        ),
        system_verification=system_result,
        source_variables=source.variables,
        target_variables=target.variables,
        transformed_source_constraints=transformed,
        target_constraints=target_atoms,
        unmatched_transformed_source_constraints=unmatched_transformed,
        unmatched_target_constraints=unmatched_target,
        complete=True,
        scope=scope,
        reason=(
            "the transformed source conjunction and target conjunction contain "
            "the same normalized affine constraints"
            if preserved
            else "the transformed source conjunction and target conjunction differ"
        ),
    )
