"""Exact Farkas-certificate verification for linear-domain equivalence.

A supplied invertible rational map x=A*y must first pass STRUCT-003.
This module then verifies explicit rational Farkas multipliers proving
inclusion of the transformed source polyhedron in the target polyhedron and
the reverse inclusion. A common rational feasible point is required so that
the accepted domain is explicitly nonempty.

Every equality is expanded into a pair of non-strict inequalities. Missing or
invalid proof objects are rejected; this verifier never treats a failed
certificate search as proof of non-equivalence.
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
    LinearSystemEquivalenceResult,
    verify_linear_conjugacy,
)

FARKAS_DOMAIN_PRESERVED = "FARKAS_DOMAIN_PRESERVED"
FARKAS_CERTIFICATE_REJECTED = "FARKAS_CERTIFICATE_REJECTED"
DYNAMICAL_MAP_NOT_VERIFIED = "DYNAMICAL_MAP_NOT_VERIFIED"
DYNAMICAL_MAP_UNRESOLVED_BUDGET = "DYNAMICAL_MAP_UNRESOLVED_BUDGET"
FARKAS_UNRESOLVED_COEFFICIENT_BUDGET = "FARKAS_UNRESOLVED_COEFFICIENT_BUDGET"
FARKAS_UNRESOLVED_ARITHMETIC_BUDGET = "FARKAS_UNRESOLVED_ARITHMETIC_BUDGET"
DEFAULT_MAX_COEFFICIENT_BITS = 16_384
DEFAULT_MAX_ARITHMETIC_OPERATIONS = 1_000_000

Rational = int | Fraction
InequalityRow = tuple[tuple[Fraction, ...], Fraction]


class FarkasCertificateInputError(ValueError):
    """Malformed Farkas proof object or certificate-verification input."""


def _rational(value: Rational, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise FarkasCertificateInputError(
            f"{label} must contain only exact integers or fractions"
        )
    return Fraction(value)


def _rational_tuple(values: Sequence[Rational], label: str) -> tuple[Fraction, ...]:
    if isinstance(values, (str, bytes)):
        raise FarkasCertificateInputError(f"{label} must be a sequence of exact rationals")
    try:
        raw = tuple(values)
    except TypeError as exc:
        raise FarkasCertificateInputError(
            f"{label} must be a sequence of exact rationals"
        ) from exc
    return tuple(_rational(value, label) for value in raw)


@dataclass(frozen=True)
class FarkasImplicationCertificate:
    """Multipliers proving one target row from all source rows.

    For source rows a_i·y <= b_i and target row c·y <= d, the exact
    certificate requires lambda_i >= 0, sum(lambda_i*a_i) = c, and
    sum(lambda_i*b_i) <= d. The nonnegative slack is d - sum(lambda_i*b_i).
    """

    multipliers: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "multipliers", _rational_tuple(self.multipliers, "multipliers")
        )


@dataclass(frozen=True)
class FarkasInclusionCertificate:
    """One Farkas implication certificate for each destination inequality."""

    row_certificates: tuple[FarkasImplicationCertificate, ...]

    def __post_init__(self) -> None:
        if isinstance(self.row_certificates, (str, bytes)):
            raise FarkasCertificateInputError(
                "row_certificates must be a sequence of FarkasImplicationCertificate values"
            )
        try:
            rows = tuple(self.row_certificates)
        except TypeError as exc:
            raise FarkasCertificateInputError(
                "row_certificates must be a sequence of FarkasImplicationCertificate values"
            ) from exc
        if any(not isinstance(item, FarkasImplicationCertificate) for item in rows):
            raise FarkasCertificateInputError(
                "row_certificates must contain only FarkasImplicationCertificate values"
            )
        object.__setattr__(self, "row_certificates", rows)


@dataclass(frozen=True)
class FarkasDomainEquivalenceCertificate:
    """Bidirectional Farkas witnesses plus a common exact feasible state."""

    source_to_target: FarkasInclusionCertificate
    target_to_source: FarkasInclusionCertificate
    common_feasible_point: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.source_to_target, FarkasInclusionCertificate):
            raise FarkasCertificateInputError(
                "source_to_target must be a FarkasInclusionCertificate"
            )
        if not isinstance(self.target_to_source, FarkasInclusionCertificate):
            raise FarkasCertificateInputError(
                "target_to_source must be a FarkasInclusionCertificate"
            )
        object.__setattr__(
            self,
            "common_feasible_point",
            _rational_tuple(self.common_feasible_point, "common_feasible_point"),
        )


@dataclass(frozen=True)
class FarkasDomainEquivalenceResult:
    """Exact verification result; failed proof obligations are not negatives."""

    status: str
    system_verification: LinearSystemEquivalenceResult
    transformed_source_rows: tuple[InequalityRow, ...]
    target_rows: tuple[InequalityRow, ...]
    common_feasible_point: tuple[Fraction, ...]
    common_feasible_point_verified: bool
    source_to_target_verified: bool
    target_to_source_verified: bool
    failed_source_to_target_rows: tuple[int, ...]
    failed_target_to_source_rows: tuple[int, ...]
    complete: bool
    scope: str
    reason: str
    max_coefficient_bits: int = DEFAULT_MAX_COEFFICIENT_BITS
    largest_coefficient_bits: int = 0
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS
    arithmetic_operations: int = 0


def _rows_for_domain(
    constraints: LinearConstraintSet,
    vector_field_order: tuple[str, ...],
    transformation_matrix: tuple[tuple[Fraction, ...], ...] | None = None,
    *,
    budget: ExactRationalBudget | None = None,
) -> tuple[InequalityRow, ...]:
    """Expand LE/EQ atoms into ordered rational <= rows, optionally map x=A*y."""
    index = {name: position for position, name in enumerate(constraints.variables)}
    rows: list[InequalityRow] = []
    for constraint in constraints.constraints:
        ordered = tuple(
            budget.check(constraint.coefficients[index[name]])
            if budget is not None else Fraction(constraint.coefficients[index[name]])
            for name in vector_field_order
        )
        bound = (
            budget.check(constraint.bound)
            if budget is not None else Fraction(constraint.bound)
        )
        if transformation_matrix is not None:
            if budget is not None:
                for matrix_row in transformation_matrix:
                    for value in matrix_row:
                        budget.check(value)
                coefficients = tuple(
                    budget.sum(
                        budget.multiply(ordered[row], transformation_matrix[row][column])
                        for row in range(len(vector_field_order))
                    )
                    for column in range(len(vector_field_order))
                )
            else:
                coefficients = tuple(
                    sum(
                        ordered[row] * transformation_matrix[row][column]
                        for row in range(len(vector_field_order))
                    )
                    for column in range(len(vector_field_order))
                )
        else:
            coefficients = ordered
        if budget is not None:
            for value in coefficients:
                budget.check(value)
        rows.append((coefficients, bound))
        if constraint.relation == "EQ":
            if budget is not None:
                rows.append((tuple(budget.negate(value) for value in coefficients), budget.negate(bound)))
            else:
                rows.append((tuple(-value for value in coefficients), -bound))
    return tuple(rows)


def _satisfies(
    point: tuple[Fraction, ...],
    rows: tuple[InequalityRow, ...],
    *,
    budget: ExactRationalBudget | None = None,
) -> bool:
    if budget is None:
        return all(
            sum(coefficient * value for coefficient, value in zip(row, point)) <= bound
            for row, bound in rows
        )
    for value in point:
        budget.check(value)
    for row, bound in rows:
        lhs = budget.sum(
            budget.multiply(coefficient, value)
            for coefficient, value in zip(row, point)
        )
        if lhs > budget.check(bound):
            return False
    return True


def _verify_inclusion(
    source_rows: tuple[InequalityRow, ...],
    destination_rows: tuple[InequalityRow, ...],
    certificate: FarkasInclusionCertificate,
    *,
    budget: ExactRationalBudget | None = None,
) -> tuple[bool, tuple[int, ...]]:
    """Check all rational multiplier identities for P(source) subset P(dest)."""
    failures: list[int] = []
    if len(certificate.row_certificates) != len(destination_rows):
        expected = len(destination_rows)
        supplied = len(certificate.row_certificates)
        return False, tuple(range(min(expected, supplied), max(expected, supplied)))

    for row_index, (target_coefficients, target_bound) in enumerate(destination_rows):
        multipliers = certificate.row_certificates[row_index].multipliers
        if len(multipliers) != len(source_rows):
            failures.append(row_index)
            continue
        if budget is not None:
            for value in multipliers:
                budget.check(value)
        if any(value < 0 for value in multipliers):
            failures.append(row_index)
            continue

        if budget is None:
            derived_coefficients = tuple(
                sum(
                    multipliers[source_index] * source_rows[source_index][0][column]
                    for source_index in range(len(source_rows))
                )
                for column in range(len(target_coefficients))
            )
            derived_bound = sum(
                multipliers[source_index] * source_rows[source_index][1]
                for source_index in range(len(source_rows))
            )
        else:
            derived_coefficients = tuple(
                budget.sum(
                    budget.multiply(
                        multipliers[source_index],
                        source_rows[source_index][0][column],
                    )
                    for source_index in range(len(source_rows))
                )
                for column in range(len(target_coefficients))
            )
            derived_bound = budget.sum(
                budget.multiply(multipliers[source_index], source_rows[source_index][1])
                for source_index in range(len(source_rows))
            )
        if (
            derived_coefficients != target_coefficients
            or derived_bound > target_bound
        ):
            failures.append(row_index)

    return not failures, tuple(failures)


def verify_farkas_domain_equivalence(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    source_constraints: LinearConstraintSet,
    target_constraints: LinearConstraintSet,
    certificate: FarkasDomainEquivalenceCertificate,
    *,
    max_intermediate_terms: int = 100_000,
    max_coefficient_bits: int = DEFAULT_MAX_COEFFICIENT_BITS,
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS,
) -> FarkasDomainEquivalenceResult:
    """Verify exact domain equality under a supplied, exactly verified map.

    If x=A*y, STRUCT-003 first verifies F(A*y)=A*G(y). This gate then checks
    a common rational feasible point and bidirectional Farkas multipliers.
    Every rational input/intermediate and every rational arithmetic operation
    in the Farkas phase is accounted for. Exhaustion is UNRESOLVED, never a
    certificate rejection or a domain non-equivalence verdict.
    """
    if not isinstance(source_constraints, LinearConstraintSet):
        raise FarkasCertificateInputError(
            "source_constraints must be a LinearConstraintSet"
        )
    if not isinstance(target_constraints, LinearConstraintSet):
        raise FarkasCertificateInputError(
            "target_constraints must be a LinearConstraintSet"
        )
    if not isinstance(certificate, FarkasDomainEquivalenceCertificate):
        raise FarkasCertificateInputError(
            "certificate must be a FarkasDomainEquivalenceCertificate"
        )
    try:
        source_constraints.validate_for(source, "source")
        target_constraints.validate_for(target, "target")
    except ConstraintPreservationInputError as exc:
        raise FarkasCertificateInputError(str(exc)) from exc

    try:
        budget = ExactRationalBudget(
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
    except ValueError as exc:
        raise FarkasCertificateInputError(str(exc)) from exc

    system_result = verify_linear_conjugacy(
        source,
        target,
        transformation_matrix,
        max_intermediate_terms=max_intermediate_terms,
        max_coefficient_bits=max_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
    )
    scope = (
        "exact equality of nonempty rational polyhedra represented by finite "
        "conjunctions of non-strict affine half-spaces/equalities, proved by "
        "bidirectional Farkas certificates under x=A*y; after STRUCT-003 exact "
        "polynomial-vector-field conjugacy"
    )
    if system_result.status != SYSTEM_EQUIVALENT:
        unresolved = system_result.status in (
            SYSTEM_UNRESOLVED_EXPANSION_BUDGET,
            SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
            SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
        )
        return FarkasDomainEquivalenceResult(
            status=(
                DYNAMICAL_MAP_UNRESOLVED_BUDGET
                if unresolved
                else DYNAMICAL_MAP_NOT_VERIFIED
            ),
            system_verification=system_result,
            transformed_source_rows=(),
            target_rows=(),
            common_feasible_point=certificate.common_feasible_point,
            common_feasible_point_verified=False,
            source_to_target_verified=False,
            target_to_source_verified=False,
            failed_source_to_target_rows=(),
            failed_target_to_source_rows=(),
            complete=system_result.complete,
            scope=scope,
            reason=(
                "Farkas domain verification was not attempted because the exact "
                f"dynamical map was not verified or resolved: {system_result.status}"
            ),
            **{
                **budget.metrics(),
                "largest_coefficient_bits": max(
                    budget.largest_coefficient_bits,
                    system_result.largest_coefficient_bits,
                ),
            },
        )

    try:
        transformed_source_rows = _rows_for_domain(
            source_constraints,
            source.variables,
            system_result.transformation_matrix,
            budget=budget,
        )
        target_rows = _rows_for_domain(
            target_constraints,
            target.variables,
            budget=budget,
        )

        point = tuple(budget.check(value) for value in certificate.common_feasible_point)
        point_ok = (
            len(point) == target.dimension
            and _satisfies(point, transformed_source_rows, budget=budget)
            and _satisfies(point, target_rows, budget=budget)
        )

        forward_ok, forward_failures = _verify_inclusion(
            transformed_source_rows,
            target_rows,
            certificate.source_to_target,
            budget=budget,
        )
        reverse_ok, reverse_failures = _verify_inclusion(
            target_rows,
            transformed_source_rows,
            certificate.target_to_source,
            budget=budget,
        )
    except CoefficientBitBudgetExceeded as exc:
        return FarkasDomainEquivalenceResult(
            status=FARKAS_UNRESOLVED_COEFFICIENT_BUDGET,
            system_verification=system_result,
            transformed_source_rows=(),
            target_rows=(),
            common_feasible_point=certificate.common_feasible_point,
            common_feasible_point_verified=False,
            source_to_target_verified=False,
            target_to_source_verified=False,
            failed_source_to_target_rows=(),
            failed_target_to_source_rows=(),
            complete=False,
            scope=scope,
            reason=(
                "Farkas verification exceeded max_coefficient_bits; no proof "
                f"acceptance or rejection was produced: {exc}"
            ),
            **{
                **budget.metrics(),
                "largest_coefficient_bits": max(
                    budget.largest_coefficient_bits,
                    system_result.largest_coefficient_bits,
                ),
            },
        )
    except ArithmeticOperationBudgetExceeded as exc:
        return FarkasDomainEquivalenceResult(
            status=FARKAS_UNRESOLVED_ARITHMETIC_BUDGET,
            system_verification=system_result,
            transformed_source_rows=(),
            target_rows=(),
            common_feasible_point=certificate.common_feasible_point,
            common_feasible_point_verified=False,
            source_to_target_verified=False,
            target_to_source_verified=False,
            failed_source_to_target_rows=(),
            failed_target_to_source_rows=(),
            complete=False,
            scope=scope,
            reason=(
                "Farkas verification exceeded max_arithmetic_operations; "
                f"no proof acceptance or rejection was produced: {exc}"
            ),
            **{
                **budget.metrics(),
                "largest_coefficient_bits": max(
                    budget.largest_coefficient_bits,
                    system_result.largest_coefficient_bits,
                ),
            },
        )

    accepted = point_ok and forward_ok and reverse_ok
    return FarkasDomainEquivalenceResult(
        status=FARKAS_DOMAIN_PRESERVED if accepted else FARKAS_CERTIFICATE_REJECTED,
        system_verification=system_result,
        transformed_source_rows=transformed_source_rows,
        target_rows=target_rows,
        common_feasible_point=point,
        common_feasible_point_verified=point_ok,
        source_to_target_verified=forward_ok,
        target_to_source_verified=reverse_ok,
        failed_source_to_target_rows=forward_failures,
        failed_target_to_source_rows=reverse_failures,
        complete=True,
        scope=scope,
        reason=(
            "the exact dynamical map passed, a common rational feasible point was verified, "
            "and Farkas multipliers proved both domain inclusions"
            if accepted
            else "one or more exact feasibility or Farkas proof obligations failed; "
            "no domain-equivalence verdict was established"
        ),
        **{
            **budget.metrics(),
            "largest_coefficient_bits": max(
                budget.largest_coefficient_bits,
                system_result.largest_coefficient_bits,
            ),
        },
    )
