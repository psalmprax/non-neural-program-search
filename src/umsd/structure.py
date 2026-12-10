"""Exact structural comparison for polynomial invariants.

The initial equivalence group is intentionally narrow:
- arbitrary variable renaming;
- permutation of variable axes;
- one non-zero rational global scale factor.

No affine, nonlinear, dimensional, or physical interpretation is inferred.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
import json
from math import factorial
from typing import Mapping, Sequence, TypeAlias

from .invariants import Monomial, PolynomialInvariant, Rational

FINGERPRINT_COMPLETE = "FINGERPRINT_COMPLETE"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"
EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS = "EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS"
NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS = "NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS"


class StructureInputError(ValueError):
    """Malformed or inexact input to structural canonicalization."""


CanonicalTerms: TypeAlias = tuple[tuple[Monomial, Fraction], ...]


@dataclass(frozen=True)
class PolynomialStructureFingerprint:
    """Canonical representation modulo variable permutations and global scale."""

    status: str
    dimension: int
    canonical_terms: CanonicalTerms
    canonical_variable_order: tuple[int, ...]
    leading_coefficient: Fraction | None
    permutations_examined: int
    digest: str | None
    scope: str
    reason: str = ""


@dataclass(frozen=True)
class PolynomialStructureComparison:
    """Exact comparison plus a witness when the narrow equivalence holds."""

    status: str
    left: PolynomialStructureFingerprint
    right: PolynomialStructureFingerprint
    variable_mapping: tuple[tuple[str, str], ...]
    scale_left_to_right: Fraction | None
    scope: str
    reason: str = ""


def _variable_names(values: Sequence[str], label: str) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise StructureInputError(f"{label} must be a sequence of names, not a string")
    names = tuple(values)
    if not names or any(not isinstance(name, str) or not name.strip() for name in names):
        raise StructureInputError(f"{label} must contain non-empty names")
    if len(set(names)) != len(names):
        raise StructureInputError(f"{label} must contain unique names")
    return names


def _exact_terms(
    invariant: PolynomialInvariant | Mapping[Monomial, Rational],
    dimension: int,
) -> CanonicalTerms:
    if isinstance(invariant, PolynomialInvariant):
        rows = invariant.terms
    elif isinstance(invariant, Mapping):
        rows = tuple(invariant.items())
    else:
        raise StructureInputError(
            "invariant must be a PolynomialInvariant or exact monomial mapping"
        )

    merged: dict[Monomial, Fraction] = {}
    for raw_monomial, raw_coefficient in rows:
        if not isinstance(raw_monomial, tuple) or len(raw_monomial) != dimension:
            raise StructureInputError("each monomial must have one exponent per variable")
        if any(
            isinstance(power, bool) or not isinstance(power, int) or power < 0
            for power in raw_monomial
        ):
            raise StructureInputError("monomial exponents must be non-negative integers")
        if isinstance(raw_coefficient, bool) or not isinstance(raw_coefficient, (int, Fraction)):
            raise StructureInputError("coefficients must be exact integers or fractions")
        coefficient = Fraction(raw_coefficient)
        if coefficient:
            monomial = tuple(raw_monomial)
            merged[monomial] = merged.get(monomial, Fraction(0)) + coefficient
    terms = tuple((monomial, coefficient) for monomial, coefficient in sorted(merged.items()) if coefficient)
    if not terms:
        raise StructureInputError("the zero polynomial has no projective structure fingerprint")
    return terms


def _payload(terms: CanonicalTerms, dimension: int) -> dict:
    return {
        "schema": "umsd.polynomial-structure.v1",
        "dimension": dimension,
        "terms": [
            {
                "powers": list(monomial),
                "coefficient": [coefficient.numerator, coefficient.denominator],
            }
            for monomial, coefficient in terms
        ],
    }


def canonicalize_polynomial_invariant(
    invariant: PolynomialInvariant | Mapping[Monomial, Rational],
    variables: Sequence[str],
    *,
    max_permutations: int = 40_320,
) -> PolynomialStructureFingerprint:
    """Canonicalize an exact polynomial modulo permutations and global scale.

    canonical_variable_order[j] is the input variable index occupying
    canonical axis j. Exhaustive permutation search is performed only when
    dimension factorial is at most max_permutations. Otherwise an unresolved
    result is returned.
    """
    names = _variable_names(variables, "variables")
    if isinstance(max_permutations, bool) or not isinstance(max_permutations, int) or max_permutations < 1:
        raise StructureInputError("max_permutations must be a positive integer")
    terms = _exact_terms(invariant, len(names))
    required = factorial(len(names))
    scope = (
        "exact polynomial invariant modulo variable renaming/permutation and "
        "one non-zero rational global scale"
    )
    if required > max_permutations:
        return PolynomialStructureFingerprint(
            status=UNRESOLVED_BUDGET,
            dimension=len(names),
            canonical_terms=(),
            canonical_variable_order=(),
            leading_coefficient=None,
            permutations_examined=0,
            digest=None,
            scope=scope,
            reason=(
                f"complete canonicalization requires {required} permutations; "
                f"budget is {max_permutations}"
            ),
        )

    best_key = None
    best_terms: CanonicalTerms = ()
    best_order: tuple[int, ...] = ()
    best_leading: Fraction | None = None
    examined = 0

    for order in permutations(range(len(names))):
        transformed = tuple(
            sorted(
                (tuple(monomial[index] for index in order), coefficient)
                for monomial, coefficient in terms
            )
        )
        leading = transformed[0][1]
        normalized = tuple(
            (monomial, coefficient / leading)
            for monomial, coefficient in transformed
        )
        key = tuple((monomial, coefficient) for monomial, coefficient in normalized)
        examined += 1
        if best_key is None or key < best_key:
            best_key = key
            best_terms = normalized
            best_order = tuple(order)
            best_leading = leading

    assert best_leading is not None
    encoded = json.dumps(_payload(best_terms, len(names)), sort_keys=True, separators=(",", ":"))
    digest = sha256(encoded.encode("utf-8")).hexdigest()
    return PolynomialStructureFingerprint(
        status=FINGERPRINT_COMPLETE,
        dimension=len(names),
        canonical_terms=best_terms,
        canonical_variable_order=best_order,
        leading_coefficient=best_leading,
        permutations_examined=examined,
        digest=digest,
        scope=scope,
        reason=f"exhaustively checked all {examined} variable permutations",
    )


def compare_polynomial_invariants(
    left: PolynomialInvariant | Mapping[Monomial, Rational],
    left_variables: Sequence[str],
    right: PolynomialInvariant | Mapping[Monomial, Rational],
    right_variables: Sequence[str],
    *,
    max_permutations: int = 40_320,
) -> PolynomialStructureComparison:
    """Compare two exact polynomial invariants under the declared symmetry.

    On a match, variable_mapping maps each left variable name to its
    corresponding right variable name. scale_left_to_right is the exact
    non-zero rational multiplier which maps the left polynomial to the right
    polynomial after applying that variable mapping.
    """
    left_names = _variable_names(left_variables, "left_variables")
    right_names = _variable_names(right_variables, "right_variables")
    left_fp = canonicalize_polynomial_invariant(
        left, left_names, max_permutations=max_permutations
    )
    right_fp = canonicalize_polynomial_invariant(
        right, right_names, max_permutations=max_permutations
    )
    scope = left_fp.scope
    if left_fp.status != FINGERPRINT_COMPLETE or right_fp.status != FINGERPRINT_COMPLETE:
        return PolynomialStructureComparison(
            status=UNRESOLVED_BUDGET,
            left=left_fp,
            right=right_fp,
            variable_mapping=(),
            scale_left_to_right=None,
            scope=scope,
            reason="at least one canonicalization exceeded its permutation budget",
        )

    if left_fp.dimension != right_fp.dimension or left_fp.canonical_terms != right_fp.canonical_terms:
        return PolynomialStructureComparison(
            status=NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS,
            left=left_fp,
            right=right_fp,
            variable_mapping=(),
            scale_left_to_right=None,
            scope=scope,
            reason=(
                "no exact match under variable renaming/permutation and global rational scaling; "
                "other transformations were not searched"
            ),
        )

    assert left_fp.leading_coefficient is not None
    assert right_fp.leading_coefficient is not None
    mapping_by_left_index: dict[int, int] = {}
    for canonical_index, left_index in enumerate(left_fp.canonical_variable_order):
        mapping_by_left_index[left_index] = right_fp.canonical_variable_order[canonical_index]
    mapping = tuple(
        (left_names[index], right_names[mapping_by_left_index[index]])
        for index in range(len(left_names))
    )
    scale = right_fp.leading_coefficient / left_fp.leading_coefficient
    return PolynomialStructureComparison(
        status=EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS,
        left=left_fp,
        right=right_fp,
        variable_mapping=mapping,
        scale_left_to_right=scale,
        scope=scope,
        reason="exact canonical forms match; the returned mapping and scale are a witness",
    )
