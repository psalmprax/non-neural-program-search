"""Bounded exact Farkas-certificate proposer for rational polyhedral domains.

The proposer searches conic representations of each destination inequality.
It uses conic Caratheodory: in R^(n+1), any vector in a finitely generated
cone has a representation using at most n+1 linearly independent generators.
One additional generator represents nonnegative bound slack.

The full candidate-subset count is computed before enumeration. If it exceeds
the declared budget, the function returns unresolved without partial proofs.
Every completed proposal is passed to the separate exact Farkas verifier.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import comb
from typing import Sequence

from .constraint_preservation import LinearConstraintSet
from .farkas_preservation import (
    FARKAS_DOMAIN_PRESERVED,
    FARKAS_UNRESOLVED_ARITHMETIC_BUDGET,
    FARKAS_UNRESOLVED_COEFFICIENT_BUDGET,
    FarkasDomainEquivalenceCertificate,
    FarkasDomainEquivalenceResult,
    FarkasImplicationCertificate,
    FarkasInclusionCertificate,
    _rows_for_domain,
    _satisfies,
    verify_farkas_domain_equivalence,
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

FARKAS_PROPOSALS_FOUND = "FARKAS_PROPOSALS_FOUND"
NO_FARKAS_CERTIFICATE_FOUND = "NO_FARKAS_CERTIFICATE_FOUND"
UNRESOLVED_SEARCH_BUDGET = "UNRESOLVED_SEARCH_BUDGET"
COMMON_FEASIBLE_POINT_INVALID = "COMMON_FEASIBLE_POINT_INVALID"
DYNAMICAL_MAP_NOT_VERIFIED = "DYNAMICAL_MAP_NOT_VERIFIED"
DYNAMICAL_MAP_UNRESOLVED_BUDGET = "DYNAMICAL_MAP_UNRESOLVED_BUDGET"
FARKAS_PROPOSAL_VERIFICATION_FAILED = "FARKAS_PROPOSAL_VERIFICATION_FAILED"
UNRESOLVED_COEFFICIENT_BUDGET = "UNRESOLVED_COEFFICIENT_BUDGET"
UNRESOLVED_ARITHMETIC_BUDGET = "UNRESOLVED_ARITHMETIC_BUDGET"
DEFAULT_MAX_COEFFICIENT_BITS = 16_384
DEFAULT_MAX_ARITHMETIC_OPERATIONS = 1_000_000

Rational = int | Fraction


class FarkasSearchInputError(ValueError):
    """Malformed inputs or resource budgets for the bounded Farkas proposer."""


def _rational_tuple(values: Sequence[Rational], label: str) -> tuple[Fraction, ...]:
    if isinstance(values, (str, bytes)):
        raise FarkasSearchInputError(f"{label} must be a sequence of exact rationals")
    try:
        raw = tuple(values)
    except TypeError as exc:
        raise FarkasSearchInputError(
            f"{label} must be a sequence of exact rationals"
        ) from exc
    output = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
            raise FarkasSearchInputError(
                f"{label} must contain only exact integers or fractions"
            )
        output.append(Fraction(value))
    return tuple(output)


def farkas_support_candidate_count(
    source_row_count: int,
    dimension: int,
) -> int:
    """Count all support subsets, including the empty support, before search."""
    if (
        isinstance(source_row_count, bool)
        or not isinstance(source_row_count, int)
        or source_row_count < 0
    ):
        raise FarkasSearchInputError("source_row_count must be a nonnegative integer")
    if (
        isinstance(dimension, bool)
        or not isinstance(dimension, int)
        or dimension < 1
    ):
        raise FarkasSearchInputError("dimension must be a positive integer")
    generator_count = source_row_count + 1  # source rows plus the slack generator
    max_support = min(dimension + 1, generator_count)
    return sum(comb(generator_count, size) for size in range(max_support + 1))


def _solve_independent_columns(
    columns: tuple[tuple[Fraction, ...], ...],
    target: tuple[Fraction, ...],
    *,
    budget: ExactRationalBudget | None = None,
) -> tuple[Fraction, ...] | None:
    """Solve M*z=target exactly, accounting for every elimination operation."""
    dimension = len(target)
    count = len(columns)
    if budget is not None:
        for column in columns:
            for value in column:
                budget.check(value)
        for value in target:
            budget.check(value)
    if count == 0:
        return () if all(value == 0 for value in target) else None
    if count > dimension:
        return None
    if any(len(column) != dimension for column in columns):
        raise FarkasSearchInputError("internal conic generator dimension mismatch")

    # Augmented matrix is row-major: one row per equation, one column per
    # selected generator, and a final right-hand-side column.
    matrix = [
        [columns[column][row] for column in range(count)] + [target[row]]
        for row in range(dimension)
    ]
    pivot_rows: list[int] = []
    pivot_row = 0

    for column in range(count):
        selected = next(
            (row for row in range(pivot_row, dimension) if matrix[row][column]),
            None,
        )
        if selected is None:
            # Dependent support. Caratheodory guarantees a smaller independent
            # support will also be considered by the outer enumeration.
            return None
        matrix[pivot_row], matrix[selected] = matrix[selected], matrix[pivot_row]
        pivot = matrix[pivot_row][column]
        if budget is not None:
            matrix[pivot_row] = [
                budget.divide(value, pivot) for value in matrix[pivot_row]
            ]
        else:
            matrix[pivot_row] = [value / pivot for value in matrix[pivot_row]]

        for row in range(dimension):
            if row == pivot_row:
                continue
            factor = matrix[row][column]
            if factor:
                if budget is not None:
                    matrix[row] = [
                        budget.subtract(value, budget.multiply(factor, pivot_value))
                        for value, pivot_value in zip(matrix[row], matrix[pivot_row])
                    ]
                else:
                    matrix[row] = [
                        value - factor * pivot_value
                        for value, pivot_value in zip(matrix[row], matrix[pivot_row])
                    ]
        pivot_rows.append(pivot_row)
        pivot_row += 1

    for row in range(dimension):
        if all(matrix[row][column] == 0 for column in range(count)):
            if matrix[row][count] != 0:
                return None

    solution = tuple(matrix[pivot_rows[column]][count] for column in range(count))
    if budget is not None:
        for value in solution:
            budget.check(value)
    if any(value < 0 for value in solution):
        return None
    return solution


def _find_implication_certificate(
    source_rows: tuple[tuple[tuple[Fraction, ...], Fraction], ...],
    destination_row: tuple[tuple[Fraction, ...], Fraction],
    *,
    dimension: int,
    budget: ExactRationalBudget | None = None,
    examined_counter: list[int] | None = None,
) -> tuple[FarkasImplicationCertificate | None, int]:
    """Find one exact nonnegative conic representation for a destination row."""
    # Lift each source inequality a*y <= b to generator (a,b). The final
    # generator (0,...,0,1) absorbs the permitted nonnegative bound slack.
    generators = tuple(
        tuple(coefficients) + (bound,)
        for coefficients, bound in source_rows
    ) + ((Fraction(0),) * dimension + (Fraction(1),),)
    target = destination_row[0] + (destination_row[1],)
    if budget is not None:
        for generator in generators:
            for value in generator:
                budget.check(value)
        for value in target:
            budget.check(value)

    examined = 0
    max_support = min(dimension + 1, len(generators))
    for support_size in range(0, max_support + 1):
        for selected_indices in combinations(range(len(generators)), support_size):
            examined += 1
            if examined_counter is not None:
                examined_counter[0] += 1
            selected_columns = tuple(generators[index] for index in selected_indices)
            solution = _solve_independent_columns(
                selected_columns,
                target,
                budget=budget,
            )
            if solution is None:
                continue

            multipliers = [Fraction(0)] * len(source_rows)
            valid = True
            for generator_index, weight in zip(selected_indices, solution):
                if weight < 0:
                    valid = False
                    break
                if generator_index < len(source_rows):
                    multipliers[generator_index] = weight
            if valid:
                candidate = FarkasImplicationCertificate(tuple(multipliers))
                # Recheck the defining implication identity independently of
                # the conic solve's internal matrix representation.
                if budget is not None:
                    for value in candidate.multipliers:
                        budget.check(value)
                    derived_coefficients = tuple(
                        budget.sum(
                            budget.multiply(
                                candidate.multipliers[i],
                                source_rows[i][0][column],
                            )
                            for i in range(len(source_rows))
                        )
                        for column in range(dimension)
                    )
                    derived_bound = budget.sum(
                        budget.multiply(candidate.multipliers[i], source_rows[i][1])
                        for i in range(len(source_rows))
                    )
                else:
                    derived_coefficients = tuple(
                        sum(
                            candidate.multipliers[i] * source_rows[i][0][column]
                            for i in range(len(source_rows))
                        )
                        for column in range(dimension)
                    )
                    derived_bound = sum(
                        candidate.multipliers[i] * source_rows[i][1]
                        for i in range(len(source_rows))
                    )
                if (
                    all(weight >= 0 for weight in candidate.multipliers)
                    and derived_coefficients == destination_row[0]
                    and derived_bound <= destination_row[1]
                ):
                    return candidate, examined

    return None, examined


@dataclass(frozen=True)
class FarkasCertificateSearchResult:
    """Bounded proposal result; only the independent verifier can confirm it."""

    status: str
    certificate: FarkasDomainEquivalenceCertificate | None
    verification: FarkasDomainEquivalenceResult | None
    system_verification: LinearSystemEquivalenceResult
    candidate_subsets_total: int
    candidate_subsets_examined: int
    failed_direction: str | None
    failed_row_index: int | None
    complete: bool
    scope: str
    reason: str
    max_coefficient_bits: int = DEFAULT_MAX_COEFFICIENT_BITS
    largest_coefficient_bits: int = 0
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS
    arithmetic_operations: int = 0


def search_farkas_domain_equivalence(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[Rational]],
    source_constraints: LinearConstraintSet,
    target_constraints: LinearConstraintSet,
    common_feasible_point: Sequence[Rational],
    *,
    max_candidate_subsets: int = 100_000,
    max_intermediate_terms: int = 100_000,
    max_coefficient_bits: int = DEFAULT_MAX_COEFFICIENT_BITS,
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS,
) -> FarkasCertificateSearchResult:
    """Search the complete bounded-support Farkas class for both inclusions.

    Candidate-subset enumeration, exact rational coefficient size, and exact
    rational arithmetic work have independent limits. The proposer and its
    separate verifier each receive the declared rational limits. Any resource
    exhaustion returns an unresolved status and no accepted/partial certificate.
    """
    if not isinstance(source_constraints, LinearConstraintSet):
        raise FarkasSearchInputError("source_constraints must be a LinearConstraintSet")
    if not isinstance(target_constraints, LinearConstraintSet):
        raise FarkasSearchInputError("target_constraints must be a LinearConstraintSet")
    try:
        source_constraints.validate_for(source, "source")
        target_constraints.validate_for(target, "target")
    except ValueError as exc:
        raise FarkasSearchInputError(str(exc)) from exc

    if (
        isinstance(max_candidate_subsets, bool)
        or not isinstance(max_candidate_subsets, int)
        or max_candidate_subsets < 1
    ):
        raise FarkasSearchInputError("max_candidate_subsets must be a positive integer")
    try:
        budget = ExactRationalBudget(
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
    except ValueError as exc:
        raise FarkasSearchInputError(str(exc)) from exc

    system_result = verify_linear_conjugacy(
        source,
        target,
        transformation_matrix,
        max_intermediate_terms=max_intermediate_terms,
        max_coefficient_bits=max_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
    )
    scope = (
        "bounded exact Farkas multiplier proposal over all linearly independent "
        "supports of size at most dimension+1, with precomputed support-count "
        "budget, exact-rational coefficient/operation budgets, and separate "
        "exact STRUCT-003/Farkas verification"
    )

    def metrics() -> dict[str, int]:
        values = budget.metrics()
        values["largest_coefficient_bits"] = max(
            budget.largest_coefficient_bits,
            system_result.largest_coefficient_bits,
        )
        return values

    def result_fields(
        *,
        certificate=None,
        verification=None,
        total=0,
        examined=0,
        failed_direction=None,
        failed_row_index=None,
        complete=False,
    ):
        return dict(
            certificate=certificate,
            verification=verification,
            system_verification=system_result,
            candidate_subsets_total=total,
            candidate_subsets_examined=examined,
            failed_direction=failed_direction,
            failed_row_index=failed_row_index,
            complete=complete,
            scope=scope,
            **metrics(),
        )

    if system_result.status != SYSTEM_EQUIVALENT:
        unresolved = system_result.status in (
            SYSTEM_UNRESOLVED_EXPANSION_BUDGET,
            SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
            SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
        )
        return FarkasCertificateSearchResult(
            status=(
                DYNAMICAL_MAP_UNRESOLVED_BUDGET
                if unresolved
                else DYNAMICAL_MAP_NOT_VERIFIED
            ),
            reason=(
                "Farkas proposal search was not attempted because the exact "
                f"dynamical map was not verified or resolved: {system_result.status}"
            ),
            **result_fields(),
        )

    total = 0
    examined_counter = [0]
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
        point = tuple(
            budget.check(value)
            for value in _rational_tuple(common_feasible_point, "common_feasible_point")
        )
        point_ok = (
            len(point) == target.dimension
            and _satisfies(point, transformed_source_rows, budget=budget)
            and _satisfies(point, target_rows, budget=budget)
        )
        if not point_ok:
            return FarkasCertificateSearchResult(
                status=COMMON_FEASIBLE_POINT_INVALID,
                reason=(
                    "the supplied exact rational point does not satisfy both "
                    "the transformed source and target domains"
                ),
                **result_fields(),
            )

        total = (
            len(target_rows)
            * farkas_support_candidate_count(
                len(transformed_source_rows),
                target.dimension,
            )
            + len(transformed_source_rows)
            * farkas_support_candidate_count(len(target_rows), target.dimension)
        )
        if total > max_candidate_subsets:
            return FarkasCertificateSearchResult(
                status=UNRESOLVED_SEARCH_BUDGET,
                reason=(
                    f"the complete Farkas support class contains {total} candidate "
                    f"subsets, exceeding max_candidate_subsets={max_candidate_subsets}; "
                    "no partial enumeration or certificate was returned"
                ),
                **result_fields(total=total),
            )

        forward: list[FarkasImplicationCertificate] = []
        for row_index, destination_row in enumerate(target_rows):
            certificate, _count = _find_implication_certificate(
                transformed_source_rows,
                destination_row,
                dimension=target.dimension,
                budget=budget,
                examined_counter=examined_counter,
            )
            if certificate is None:
                return FarkasCertificateSearchResult(
                    status=NO_FARKAS_CERTIFICATE_FOUND,
                    reason=(
                        "no nonnegative Farkas multiplier certificate was found "
                        "for this destination row after exhaustive support search; "
                        "this result is not emitted as a domain non-equivalence verdict"
                    ),
                    **result_fields(
                        total=total,
                        examined=examined_counter[0],
                        failed_direction="SOURCE_TO_TARGET",
                        failed_row_index=row_index,
                    ),
                )
            forward.append(certificate)

        reverse: list[FarkasImplicationCertificate] = []
        for row_index, destination_row in enumerate(transformed_source_rows):
            certificate, _count = _find_implication_certificate(
                target_rows,
                destination_row,
                dimension=target.dimension,
                budget=budget,
                examined_counter=examined_counter,
            )
            if certificate is None:
                return FarkasCertificateSearchResult(
                    status=NO_FARKAS_CERTIFICATE_FOUND,
                    reason=(
                        "no nonnegative Farkas multiplier certificate was found "
                        "for this reverse-inclusion row after exhaustive support search; "
                        "this result is not emitted as a domain non-equivalence verdict"
                    ),
                    **result_fields(
                        total=total,
                        examined=examined_counter[0],
                        failed_direction="TARGET_TO_SOURCE",
                        failed_row_index=row_index,
                    ),
                )
            reverse.append(certificate)

        proposed = FarkasDomainEquivalenceCertificate(
            source_to_target=FarkasInclusionCertificate(tuple(forward)),
            target_to_source=FarkasInclusionCertificate(tuple(reverse)),
            common_feasible_point=point,
        )
    except CoefficientBitBudgetExceeded as exc:
        return FarkasCertificateSearchResult(
            status=UNRESOLVED_COEFFICIENT_BUDGET,
            reason=(
                "Farkas proposal search exceeded max_coefficient_bits; no "
                f"certificate was emitted: {exc}"
            ),
            **result_fields(total=total, examined=examined_counter[0]),
        )
    except ArithmeticOperationBudgetExceeded as exc:
        return FarkasCertificateSearchResult(
            status=UNRESOLVED_ARITHMETIC_BUDGET,
            reason=(
                "Farkas proposal search exceeded max_arithmetic_operations; "
                f"no certificate was emitted: {exc}"
            ),
            **result_fields(total=total, examined=examined_counter[0]),
        )

    # The independent verifier starts a separate budget with the same limits.
    verification = verify_farkas_domain_equivalence(
        source,
        target,
        transformation_matrix,
        source_constraints,
        target_constraints,
        proposed,
        max_intermediate_terms=max_intermediate_terms,
        max_coefficient_bits=max_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
    )
    if verification.status == FARKAS_UNRESOLVED_COEFFICIENT_BUDGET:
        return FarkasCertificateSearchResult(
            status=UNRESOLVED_COEFFICIENT_BUDGET,
            reason=(
                "the proposed certificate could not be independently adjudicated "
                "within max_coefficient_bits; the proposal is withheld"
            ),
            **result_fields(
                verification=verification,
                total=total,
                examined=examined_counter[0],
            ),
        )
    if verification.status == FARKAS_UNRESOLVED_ARITHMETIC_BUDGET:
        return FarkasCertificateSearchResult(
            status=UNRESOLVED_ARITHMETIC_BUDGET,
            reason=(
                "the proposed certificate could not be independently adjudicated "
                "within max_arithmetic_operations; the proposal is withheld"
            ),
            **result_fields(
                verification=verification,
                total=total,
                examined=examined_counter[0],
            ),
        )
    if verification.status != FARKAS_DOMAIN_PRESERVED:
        return FarkasCertificateSearchResult(
            status=FARKAS_PROPOSAL_VERIFICATION_FAILED,
            reason=(
                "the proposer constructed a proof object but the independent "
                "Farkas verifier rejected it; the candidate is not accepted"
            ),
            **result_fields(
                certificate=proposed,
                verification=verification,
                total=total,
                examined=examined_counter[0],
            ),
        )

    return FarkasCertificateSearchResult(
        status=FARKAS_PROPOSALS_FOUND,
        reason=(
            "the complete bounded support search produced bidirectional "
            "Farkas certificates and the independent exact verifier accepted them"
        ),
        **result_fields(
            certificate=proposed,
            verification=verification,
            total=total,
            examined=examined_counter[0],
            complete=True,
        ),
    )
