"""Exact comparison of polynomial invariant families as rational subspaces.

A family is compared by its row space over Q, not by pairing arbitrary basis
vectors. The declared transformation group is variable permutation/renaming.
The row-space representation automatically ignores basis changes and
non-zero rescaling of individual basis vectors.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
import json
from math import factorial
from typing import Mapping, Sequence

from .invariants import PolynomialInvariant, Rational
from .structure import StructureInputError, _exact_terms, _variable_names

FAMILY_FINGERPRINT_COMPLETE = "FAMILY_FINGERPRINT_COMPLETE"
FAMILY_EQUIVALENT = "FAMILY_EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS"
FAMILY_NOT_EQUIVALENT = "FAMILY_NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS"
UNRESOLVED_FAMILY_BUDGET = "UNRESOLVED_FAMILY_BUDGET"


@dataclass(frozen=True)
class InvariantFamilyFingerprint:
    status: str
    dimension: int
    rank: int
    monomial_basis: tuple[tuple[int, ...], ...]
    row_space: tuple[tuple[Fraction, ...], ...]
    canonical_variable_order: tuple[int, ...]
    permutations_examined: int
    digest: str | None
    scope: str
    reason: str = ""


@dataclass(frozen=True)
class InvariantFamilyComparison:
    status: str
    left: InvariantFamilyFingerprint
    right: InvariantFamilyFingerprint
    variable_mapping: tuple[tuple[str, str], ...]
    scope: str
    reason: str = ""


def _rref(rows: Sequence[Sequence[Fraction]]) -> tuple[tuple[Fraction, ...], ...]:
    """Unique reduced-row-echelon basis for a row space over Q."""
    if not rows:
        return ()
    width = len(rows[0])
    matrix = [[Fraction(v) for v in row] for row in rows]
    if any(len(row) != width for row in matrix):
        raise StructureInputError("invariant family matrix has inconsistent row widths")
    pivot_row = 0
    for col in range(width):
        pivot = next((r for r in range(pivot_row, len(matrix)) if matrix[r][col]), None)
        if pivot is None:
            continue
        matrix[pivot_row], matrix[pivot] = matrix[pivot], matrix[pivot_row]
        scale = matrix[pivot_row][col]
        matrix[pivot_row] = [v / scale for v in matrix[pivot_row]]
        for r in range(len(matrix)):
            if r == pivot_row:
                continue
            factor = matrix[r][col]
            if factor:
                matrix[r] = [a - factor * b for a, b in zip(matrix[r], matrix[pivot_row])]
        pivot_row += 1
        if pivot_row == len(matrix):
            break
    return tuple(tuple(row) for row in matrix[:pivot_row])


def _family_rows(
    family: Sequence[PolynomialInvariant | Mapping[tuple[int, ...], Rational]],
    dimension: int,
) -> tuple[tuple[tuple[int, ...], ...], tuple[tuple[Fraction, ...], ...]]:
    if isinstance(family, (str, bytes)):
        raise StructureInputError("family must be a sequence of polynomial invariants")
    members = tuple(family)
    if not members:
        raise StructureInputError("invariant family must not be empty")
    parsed = [_exact_terms(member, dimension) for member in members]
    monomials = tuple(sorted({m for terms in parsed for m, _ in terms}))
    index = {m: i for i, m in enumerate(monomials)}
    rows = []
    for terms in parsed:
        row = [Fraction(0) for _ in monomials]
        for monomial, coefficient in terms:
            row[index[monomial]] += coefficient
        rows.append(row)
    basis = _rref(rows)
    if not basis:
        raise StructureInputError("invariant family has zero rank")
    return monomials, basis


def canonicalize_invariant_family(
    family: Sequence[PolynomialInvariant | Mapping[tuple[int, ...], Rational]],
    variables: Sequence[str],
    *,
    max_permutations: int = 40_320,
) -> InvariantFamilyFingerprint:
    """Canonicalize the span of a family under variable permutations.

    Different bases for the same rational subspace produce the same result.
    The search is exhaustive or explicitly unresolved; no partial search is
    used to claim non-equivalence.
    """
    names = _variable_names(variables, "variables")
    if isinstance(max_permutations, bool) or not isinstance(max_permutations, int) or max_permutations < 1:
        raise StructureInputError("max_permutations must be a positive integer")
    required = factorial(len(names))
    scope = (
        "exact rational polynomial invariant subspace modulo variable "
        "renaming/permutation; basis changes and nonzero row scaling ignored"
    )
    if required > max_permutations:
        return InvariantFamilyFingerprint(
            UNRESOLVED_FAMILY_BUDGET, len(names), 0, (), (), (), 0, None,
            scope, f"complete canonicalization requires {required} permutations; budget is {max_permutations}",
        )

    parsed = [_exact_terms(member, len(names)) for member in tuple(family)]
    if not parsed:
        raise StructureInputError("invariant family must not be empty")
    best_key = None
    best_basis = ()
    best_rows = ()
    best_order = ()
    examined = 0
    for order in permutations(range(len(names))):
        transformed = [
            {tuple(m[i] for i in order): c for m, c in terms}
            for terms in parsed
        ]
        monomials = tuple(sorted({m for row in transformed for m in row}))
        columns = {m: i for i, m in enumerate(monomials)}
        matrix = []
        for polynomial in transformed:
            row = [Fraction(0) for _ in monomials]
            for monomial, coefficient in polynomial.items():
                row[columns[monomial]] += coefficient
            matrix.append(row)
        basis = _rref(matrix)
        key = (monomials, basis)
        examined += 1
        if best_key is None or key < best_key:
            best_key = key
            best_basis = basis
            best_rows = monomials
            best_order = tuple(order)

    payload = {
        "schema": "umsd.invariant-family.v1",
        "dimension": len(names),
        "monomials": [list(m) for m in best_rows],
        "row_space": [[[v.numerator, v.denominator] for v in row] for row in best_basis],
    }
    digest = sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return InvariantFamilyFingerprint(
        FAMILY_FINGERPRINT_COMPLETE, len(names), len(best_basis), best_rows,
        best_basis, best_order, examined, digest, scope,
        f"exhaustively checked all {examined} variable permutations",
    )


def compare_invariant_families(
    left: Sequence[PolynomialInvariant | Mapping[tuple[int, ...], Rational]],
    left_variables: Sequence[str],
    right: Sequence[PolynomialInvariant | Mapping[tuple[int, ...], Rational]],
    right_variables: Sequence[str],
    *,
    max_permutations: int = 40_320,
) -> InvariantFamilyComparison:
    left_names = _variable_names(left_variables, "left_variables")
    right_names = _variable_names(right_variables, "right_variables")
    left_fp = canonicalize_invariant_family(left, left_names, max_permutations=max_permutations)
    right_fp = canonicalize_invariant_family(right, right_names, max_permutations=max_permutations)
    scope = left_fp.scope
    if left_fp.status != FAMILY_FINGERPRINT_COMPLETE or right_fp.status != FAMILY_FINGERPRINT_COMPLETE:
        return InvariantFamilyComparison(
            UNRESOLVED_FAMILY_BUDGET, left_fp, right_fp, (), scope,
            "at least one complete permutation search exceeded its budget",
        )
    if (left_fp.dimension, left_fp.rank, left_fp.monomial_basis, left_fp.row_space) != (
        right_fp.dimension, right_fp.rank, right_fp.monomial_basis, right_fp.row_space
    ):
        return InvariantFamilyComparison(
            FAMILY_NOT_EQUIVALENT, left_fp, right_fp, (), scope,
            "rational invariant subspaces differ under every declared variable permutation",
        )
    mapping_by_left = {
        left_index: right_fp.canonical_variable_order[i]
        for i, left_index in enumerate(left_fp.canonical_variable_order)
    }
    mapping = tuple((left_names[i], right_names[mapping_by_left[i]]) for i in range(len(left_names)))
    return InvariantFamilyComparison(
        FAMILY_EQUIVALENT, left_fp, right_fp, mapping, scope,
        "exact canonical row spaces match; basis changes and row scaling are ignored",
    )
