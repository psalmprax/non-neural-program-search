"""Bounded proposers for exact linear dynamical-system transformations.

This module proposes monomial rational coordinate maps: one nonzero entry per
row and column, selected from a finite caller-supplied set of rational scales.
A proposal is not evidence of equivalence; each candidate must be checked by
the separate exact verifier in system_equivalence.py.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations, product
from math import factorial
from typing import Sequence

from .invariants import PolynomialVectorField
from .system_equivalence import (
    SYSTEM_EQUIVALENT,
    SYSTEM_NOT_EQUIVALENT,
    UNRESOLVED_BUDGET as UNRESOLVED_VERIFIER_BUDGET,
    SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
    SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
    DEFAULT_MAX_ARITHMETIC_OPERATIONS,
    LinearSystemEquivalenceResult,
    verify_linear_conjugacy,
)

PROPOSALS_COMPLETE = "PROPOSALS_COMPLETE"
UNRESOLVED_SEARCH_BUDGET = "UNRESOLVED_SEARCH_BUDGET"
WITNESS_FOUND = "WITNESS_FOUND"
NO_WITNESS_IN_DECLARED_CLASS = "NO_WITNESS_IN_DECLARED_CLASS"
UNRESOLVED_VERIFICATION_BUDGET = "UNRESOLVED_VERIFICATION_BUDGET"

Rational = int | Fraction
Matrix = tuple[tuple[Fraction, ...], ...]


class TransformationProposalInputError(ValueError):
    """Malformed inputs for bounded transformation proposal."""


@dataclass(frozen=True)
class TransformationProposalSet:
    status: str
    dimension: int
    scales: tuple[Fraction, ...]
    candidate_count: int
    candidates: tuple[Matrix, ...]
    complete: bool
    scope: str
    reason: str


@dataclass(frozen=True)
class BoundedConjugacySearchResult:
    status: str
    dimension: int
    scales: tuple[Fraction, ...]
    candidate_count: int
    candidates_checked: int
    unresolved_candidates: int
    witness_matrix: Matrix | None
    witness_referee_result: LinearSystemEquivalenceResult | None
    search_complete: bool
    scope: str
    reason: str


def _normalize_scales(scales: Sequence[Rational]) -> tuple[Fraction, ...]:
    if isinstance(scales, (str, bytes)):
        raise TransformationProposalInputError("scales must be a finite sequence of exact rationals")
    try:
        raw = tuple(scales)
    except TypeError as exc:
        raise TransformationProposalInputError("scales must be a finite sequence") from exc
    if not raw:
        raise TransformationProposalInputError("at least one scale is required")
    normalized = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
            raise TransformationProposalInputError(
                "scales must contain exact integers or fractions; floats are not accepted"
            )
        fraction = Fraction(value)
        if fraction == 0:
            raise TransformationProposalInputError("zero is not an allowed scale")
        if fraction not in normalized:
            normalized.append(fraction)
    return tuple(sorted(normalized))


def _validate_dimension(dimension: int) -> None:
    if isinstance(dimension, bool) or not isinstance(dimension, int) or dimension < 1:
        raise TransformationProposalInputError("dimension must be a positive integer")


def monomial_candidate_count(dimension: int, scales: Sequence[Rational]) -> int:
    """Return n! * k**n, the exact size of the finite monomial-map class."""
    _validate_dimension(dimension)
    normalized_scales = _normalize_scales(scales)
    return factorial(dimension) * len(normalized_scales) ** dimension


def enumerate_monomial_transformations(
    dimension: int,
    scales: Sequence[Rational] = (1, -1),
    *,
    max_candidates: int = 100_000,
) -> TransformationProposalSet:
    """Enumerate all monomial maps in a declared finite rational scale set.

    Each candidate matrix has exactly one nonzero entry in every row and
    column. The nonzero values are selected from scales. The full candidate
    count is computed before enumeration. If it exceeds max_candidates, the
    function returns no partial list and reports UNRESOLVED_SEARCH_BUDGET.
    """
    _validate_dimension(dimension)
    normalized_scales = _normalize_scales(scales)
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or max_candidates < 1:
        raise TransformationProposalInputError("max_candidates must be a positive integer")

    count = factorial(dimension) * len(normalized_scales) ** dimension
    scope = (
        "finite monomial rational matrices: one nonzero entry per row and "
        "column; each entry selected from the caller-supplied scale set"
    )
    if count > max_candidates:
        return TransformationProposalSet(
            status=UNRESOLVED_SEARCH_BUDGET,
            dimension=dimension,
            scales=normalized_scales,
            candidate_count=count,
            candidates=(),
            complete=False,
            scope=scope,
            reason=(
                f"complete class contains {count} matrices; "
                f"candidate budget is {max_candidates}; no partial enumeration performed"
            ),
        )

    candidates: list[Matrix] = []
    for column_permutation in permutations(range(dimension)):
        for row_scales in product(normalized_scales, repeat=dimension):
            matrix = [[Fraction(0) for _ in range(dimension)] for _ in range(dimension)]
            for row, column in enumerate(column_permutation):
                matrix[row][column] = row_scales[row]
            candidates.append(tuple(tuple(values) for values in matrix))

    return TransformationProposalSet(
        status=PROPOSALS_COMPLETE,
        dimension=dimension,
        scales=normalized_scales,
        candidate_count=count,
        candidates=tuple(candidates),
        complete=True,
        scope=scope,
        reason=f"exhaustively enumerated all {count} declared monomial matrices",
    )


def search_monomial_conjugacy(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    scales: Sequence[Rational] = (1, -1),
    *,
    max_candidates: int = 100_000,
    max_intermediate_terms: int = 100_000,
    max_coefficient_bits: int = 16_384,
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS,
) -> BoundedConjugacySearchResult:
    """Propose and independently adjudicate maps in a finite monomial class.

    The proposer enumerates the declared matrices; every candidate is passed
    to verify_linear_conjugacy. A verified witness is sufficient for
    WITNESS_FOUND even if earlier candidates were unresolved. A negative
    result is returned only when every matrix in the declared finite class
    received a complete exact verdict. Polynomial-term, rational coefficient-
    bit, and arithmetic-operation limits are forwarded to the independent referee.
    """
    if not isinstance(source, PolynomialVectorField) or not isinstance(
        target, PolynomialVectorField
    ):
        raise TransformationProposalInputError(
            "source and target must be PolynomialVectorField instances"
        )
    if source.dimension != target.dimension:
        raise TransformationProposalInputError("source and target dimensions must match")
    if (
        isinstance(max_intermediate_terms, bool)
        or not isinstance(max_intermediate_terms, int)
        or max_intermediate_terms < 1
    ):
        raise TransformationProposalInputError("max_intermediate_terms must be a positive integer")
    if (
        isinstance(max_coefficient_bits, bool)
        or not isinstance(max_coefficient_bits, int)
        or max_coefficient_bits < 1
    ):
        raise TransformationProposalInputError("max_coefficient_bits must be a positive integer")
    if (
        isinstance(max_arithmetic_operations, bool)
        or not isinstance(max_arithmetic_operations, int)
        or max_arithmetic_operations < 1
    ):
        raise TransformationProposalInputError("max_arithmetic_operations must be a positive integer")

    proposal_set = enumerate_monomial_transformations(
        source.dimension, scales, max_candidates=max_candidates
    )
    if proposal_set.status == UNRESOLVED_SEARCH_BUDGET:
        return BoundedConjugacySearchResult(
            status=UNRESOLVED_SEARCH_BUDGET,
            dimension=source.dimension,
            scales=proposal_set.scales,
            candidate_count=proposal_set.candidate_count,
            candidates_checked=0,
            unresolved_candidates=0,
            witness_matrix=None,
            witness_referee_result=None,
            search_complete=False,
            scope=proposal_set.scope,
            reason=proposal_set.reason,
        )

    checked = 0
    unresolved = 0
    for matrix in proposal_set.candidates:
        checked += 1
        referee = verify_linear_conjugacy(
            source,
            target,
            matrix,
            max_intermediate_terms=max_intermediate_terms,
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
        if referee.status == SYSTEM_EQUIVALENT:
            return BoundedConjugacySearchResult(
                status=WITNESS_FOUND,
                dimension=source.dimension,
                scales=proposal_set.scales,
                candidate_count=proposal_set.candidate_count,
                candidates_checked=checked,
                unresolved_candidates=unresolved,
                witness_matrix=matrix,
                witness_referee_result=referee,
                search_complete=False,
                scope=proposal_set.scope,
                reason=(
                    "candidate accepted by the independent exact vector-field referee; "
                    "search stopped at the first verified witness"
                ),
            )
        if referee.status in (
            UNRESOLVED_VERIFIER_BUDGET,
            SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
            SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
        ):
            unresolved += 1
        elif referee.status != SYSTEM_NOT_EQUIVALENT:
            raise RuntimeError(f"unexpected referee status: {referee.status}")

    if unresolved:
        return BoundedConjugacySearchResult(
            status=UNRESOLVED_VERIFICATION_BUDGET,
            dimension=source.dimension,
            scales=proposal_set.scales,
            candidate_count=proposal_set.candidate_count,
            candidates_checked=checked,
            unresolved_candidates=unresolved,
            witness_matrix=None,
            witness_referee_result=None,
            search_complete=False,
            scope=proposal_set.scope,
            reason=(
                f"{unresolved} candidate(s) could not be adjudicated within the exact "
                "polynomial-expansion or rational coefficient-bit budget; "
                "non-equivalence is not established"
            ),
        )

    return BoundedConjugacySearchResult(
        status=NO_WITNESS_IN_DECLARED_CLASS,
        dimension=source.dimension,
        scales=proposal_set.scales,
        candidate_count=proposal_set.candidate_count,
        candidates_checked=checked,
        unresolved_candidates=0,
        witness_matrix=None,
        witness_referee_result=None,
        search_complete=True,
        scope=proposal_set.scope,
        reason=(
            "every matrix in the declared finite monomial class was exactly rejected; "
            "this does not rule out transformations outside that class"
        ),
    )
