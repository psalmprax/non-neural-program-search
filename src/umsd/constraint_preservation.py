"""Compatibility API for exact transformation-aware linear-domain preservation.

STRUCT-006 introduced explicit rational linear constraints after STRUCT-003.
The authoritative complete decision procedure is STRUCT-009
(polyhedral_equivalence.py), which checks both inclusions and returns rational
counterexamples. This module preserves the original STRUCT-006 API and delegates
the verdict to STRUCT-009 so the two public entry points cannot disagree.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from .invariants import PolynomialVectorField
from .system_equivalence import SYSTEM_EQUIVALENT, LinearSystemEquivalenceResult

CONSTRAINT_DOMAIN_PRESERVED = "CONSTRAINT_DOMAIN_PRESERVED"
CONSTRAINT_DOMAIN_NOT_PRESERVED = "CONSTRAINT_DOMAIN_NOT_PRESERVED"
CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET = "CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET"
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
    equality. A greater-than constraint must be multiplied by -1 by the caller.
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
    """STRUCT-006 API result backed by the authoritative STRUCT-009 referee."""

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
    polyhedral_verification: object | None = None


class _DiagnosticCoefficientBudgetExceeded(Exception):
    """Syntactic diagnostics exceeded their independent rational-size guard."""


def _check_diagnostic_rational(value: Fraction, max_coefficient_bits: int) -> None:
    rational = Fraction(value)
    bits = max(abs(rational.numerator).bit_length(), rational.denominator.bit_length())
    if bits > max_coefficient_bits:
        raise _DiagnosticCoefficientBudgetExceeded


def _canonicalize(relation: str, augmented: tuple[Fraction, ...]) -> CanonicalConstraint:
    """Normalize scalar multiples for diagnostics only, never for the verdict."""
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


def _diagnostic_atoms(
    constraints: LinearConstraintSet,
    required_order: tuple[str, ...],
    *,
    max_coefficient_bits: int,
    source_order: tuple[str, ...] | None = None,
    matrix: tuple[tuple[Fraction, ...], ...] | None = None,
) -> tuple[CanonicalConstraint, ...]:
    """Build optional atom diagnostics without exceeding the exact bit ceiling."""
    atoms = set()
    for constraint in constraints.constraints:
        for value in constraint.coefficients:
            _check_diagnostic_rational(value, max_coefficient_bits)
        _check_diagnostic_rational(constraint.bound, max_coefficient_bits)
        coefficients = _ordered_coefficients(
            constraint, constraints.variables, source_order or required_order
        )
        if matrix is not None:
            transformed = []
            for column in range(len(required_order)):
                total = Fraction(0)
                for row in range(len(coefficients)):
                    product = coefficients[row] * matrix[row][column]
                    _check_diagnostic_rational(product, max_coefficient_bits)
                    total += product
                    _check_diagnostic_rational(total, max_coefficient_bits)
                transformed.append(total)
            coefficients = tuple(transformed)
        for value in coefficients:
            _check_diagnostic_rational(value, max_coefficient_bits)
        canonical = _canonicalize(
            constraint.relation,
            coefficients + (constraint.bound,),
        )
        for value in canonical[1]:
            _check_diagnostic_rational(value, max_coefficient_bits)
        atoms.add(canonical)
    return tuple(sorted(atoms))


def adjudicate_linear_constraint_preservation(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    source_constraints: LinearConstraintSet,
    target_constraints: LinearConstraintSet,
    *,
    max_intermediate_terms: int = 100_000,
    max_generated_rows: int = 100_000,
    max_coefficient_bits: int = 16_384,
    max_arithmetic_operations: int = 1_000_000,
) -> ConstraintPreservationResult:
    """Verify exact domain preservation using STRUCT-009 after STRUCT-003.

    This public STRUCT-006 compatibility API delegates its verdict to
    verify_polyhedral_equivalence. Normalized atom differences are returned
    only as diagnostics; they cannot make equivalent polyhedra fail.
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

    # Lazy import avoids a cycle: STRUCT-009 reuses LinearConstraintSet from
    # this module as its canonical typed input.
    from .polyhedral_equivalence import (
        DYNAMICAL_MAP_NOT_VERIFIED as POLYHEDRAL_DYNAMICS_NOT_VERIFIED,
        POLYHEDRA_EQUIVALENT,
        POLYHEDRA_NOT_EQUIVALENT,
        UNRESOLVED_ELIMINATION_BUDGET,
        UNRESOLVED_DYNAMICAL_BUDGET,
        UNRESOLVED_COEFFICIENT_BUDGET,
        UNRESOLVED_ARITHMETIC_BUDGET,
        PolyhedralEquivalenceInputError,
        verify_polyhedral_equivalence,
    )

    try:
        verification = verify_polyhedral_equivalence(
            source,
            target,
            transformation_matrix,
            source_constraints,
            target_constraints,
            max_generated_rows=max_generated_rows,
            max_intermediate_terms=max_intermediate_terms,
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
    except PolyhedralEquivalenceInputError as exc:
        raise ConstraintPreservationInputError(str(exc)) from exc

    if verification.status == POLYHEDRA_EQUIVALENT:
        status = CONSTRAINT_DOMAIN_PRESERVED
    elif verification.status == POLYHEDRA_NOT_EQUIVALENT:
        status = CONSTRAINT_DOMAIN_NOT_PRESERVED
    elif verification.status in (
        UNRESOLVED_ELIMINATION_BUDGET,
        UNRESOLVED_DYNAMICAL_BUDGET,
        UNRESOLVED_COEFFICIENT_BUDGET,
        UNRESOLVED_ARITHMETIC_BUDGET,
    ):
        status = CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET
    elif verification.status == POLYHEDRAL_DYNAMICS_NOT_VERIFIED:
        status = DYNAMICAL_MAP_NOT_VERIFIED
    else:
        raise RuntimeError(f"unrecognized STRUCT-009 status: {verification.status}")

    system_result = verification.system_verification
    if system_result.status == SYSTEM_EQUIVALENT and verification.complete:
        try:
            transformed_atoms = _diagnostic_atoms(
                source_constraints,
                target.variables,
                max_coefficient_bits=max_coefficient_bits,
                source_order=source.variables,
                matrix=system_result.transformation_matrix,
            )
            target_atoms = _diagnostic_atoms(
                target_constraints,
                target.variables,
                max_coefficient_bits=max_coefficient_bits,
            )
        except _DiagnosticCoefficientBudgetExceeded:
            # Atom comparison is diagnostic only. If its optional arithmetic
            # exceeds the ceiling, omit it without changing STRUCT-009's verdict.
            transformed_atoms = ()
            target_atoms = ()
    else:
        transformed_atoms = ()
        target_atoms = ()

    transformed_set = set(transformed_atoms)
    target_set = set(target_atoms)
    failed = []
    if verification.source_to_target_counterexample is not None:
        counterexample = verification.source_to_target_counterexample
        row = counterexample.violated_row
        failed.append(
            ("source_not_subset_target", ("LE", row[0] + (row[1],)))
        )
    if verification.target_to_source_counterexample is not None:
        counterexample = verification.target_to_source_counterexample
        row = counterexample.violated_row
        failed.append(
            ("target_not_subset_source", ("LE", row[0] + (row[1],)))
        )

    return ConstraintPreservationResult(
        status=status,
        system_verification=system_result,
        source_variables=source.variables,
        target_variables=target.variables,
        transformed_source_constraints=transformed_atoms,
        target_constraints=target_atoms,
        unmatched_transformed_source_constraints=tuple(
            sorted(transformed_set - target_set)
        ),
        unmatched_target_constraints=tuple(sorted(target_set - transformed_set)),
        complete=verification.complete,
        scope=verification.scope,
        reason=verification.reason,
        failed_inclusions=tuple(failed),
        generated_rows=verification.generated_rows,
        polyhedral_verification=verification,
    )
