"""Cross-domain exact polynomial structure equivalence tests."""
from fractions import Fraction

import pytest

from umsd.invariants import PolynomialVectorField, discover_polynomial_invariants
from umsd.structure import (
    EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS,
    FINGERPRINT_COMPLETE,
    NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS,
    UNRESOLVED_BUDGET,
    StructureInputError,
    canonicalize_polynomial_invariant,
    compare_polynomial_invariants,
)


def test_same_linear_conservation_structure_matches_across_renamed_domains():
    # A two-species conversion model and an abstract two-reservoir transfer
    # model have different names and rates, but the same exact invariant form.
    chemistry = PolynomialVectorField(
        variables=("A", "B"),
        components=({(1, 0): -3}, {(1, 0): 3}),
    )
    reservoirs = PolynomialVectorField(
        variables=("charge_left", "charge_right"),
        components=({(1, 0): -11}, {(1, 0): 11}),
    )
    chemical_result = discover_polynomial_invariants(chemistry, max_degree=1)
    reservoir_result = discover_polynomial_invariants(reservoirs, max_degree=1)
    assert len(chemical_result.candidates) == 1
    assert len(reservoir_result.candidates) == 1

    comparison = compare_polynomial_invariants(
        chemical_result.candidates[0], chemistry.variables,
        reservoir_result.candidates[0], reservoirs.variables,
    )
    assert comparison.status == EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS
    assert comparison.variable_mapping == (
        ("A", "charge_left"),
        ("B", "charge_right"),
    )
    assert comparison.scale_left_to_right == 1


def test_quadratic_structure_matches_after_variable_permutation_and_global_scale():
    left = {(2, 0): Fraction(4), (0, 2): Fraction(1)}
    right = {(2, 0): Fraction(20), (0, 2): Fraction(5)}
    comparison = compare_polynomial_invariants(
        left, ("x", "v"),
        right, ("p", "q"),
    )
    assert comparison.status == EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS
    assert comparison.variable_mapping == (("x", "p"), ("v", "q"))  # deterministic tie-break for symmetric axes
    assert comparison.scale_left_to_right == 5


def test_quadratic_ratio_change_is_not_hidden_by_permutation_or_global_scale():
    left = {(2, 0): 4, (0, 2): 1}
    altered = {(2, 0): 9, (0, 2): 1}
    comparison = compare_polynomial_invariants(
        left, ("x", "v"),
        altered, ("q", "p"),
    )
    assert comparison.status == NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS
    assert comparison.variable_mapping == ()
    assert comparison.scale_left_to_right is None


def test_global_nonzero_rational_scaling_and_sign_are_normalised():
    first = {(1, 0): Fraction(2, 3), (0, 1): Fraction(5, 7)}
    second = {(1, 0): Fraction(-8, 9), (0, 1): Fraction(-20, 21)}
    comparison = compare_polynomial_invariants(
        first, ("a", "b"),
        second, ("c", "d"),
    )
    assert comparison.status == EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS
    assert comparison.scale_left_to_right == Fraction(-4, 3)


def test_permutation_budget_exhaustion_is_unresolved_not_non_equivalence():
    terms = {(1, 0, 0, 0, 0, 0, 0, 0, 0): 1}
    fingerprint = canonicalize_polynomial_invariant(
        terms, tuple(f"x{i}" for i in range(9)), max_permutations=1_000
    )
    assert fingerprint.status == UNRESOLVED_BUDGET
    assert fingerprint.digest is None
    assert fingerprint.permutations_examined == 0

    comparison = compare_polynomial_invariants(
        terms, tuple(f"x{i}" for i in range(9)),
        terms, tuple(f"y{i}" for i in range(9)),
        max_permutations=1_000,
    )
    assert comparison.status == UNRESOLVED_BUDGET
    assert comparison.variable_mapping == ()


def test_fingerprint_is_deterministic_and_records_exhaustive_search():
    terms = {(2, 0, 0): 2, (0, 1, 0): 3, (0, 0, 1): -1}
    variables = ("u", "v", "w")
    first = canonicalize_polynomial_invariant(terms, variables)
    second = canonicalize_polynomial_invariant(terms, variables)
    assert first.status == FINGERPRINT_COMPLETE
    assert first.digest == second.digest
    assert first.canonical_terms == second.canonical_terms
    assert first.permutations_examined == 6


def test_invalid_coefficients_dimensions_and_zero_polynomials_are_rejected():
    with pytest.raises(StructureInputError, match="exact integers or fractions"):
        canonicalize_polynomial_invariant({(1,): 0.5}, ("x",))
    with pytest.raises(StructureInputError, match="one exponent per variable"):
        canonicalize_polynomial_invariant({(1, 0): 1}, ("x",))
    with pytest.raises(StructureInputError, match="zero polynomial"):
        canonicalize_polynomial_invariant({(1,): 0}, ("x",))
    with pytest.raises(StructureInputError, match="unique"):
        canonicalize_polynomial_invariant({(1, 0): 1}, ("x", "x"))
    with pytest.raises(StructureInputError, match="max_permutations"):
        canonicalize_polynomial_invariant({(1,): 1}, ("x",), max_permutations=0)


def test_different_dimensions_do_not_match_in_this_equivalence_group():
    comparison = compare_polynomial_invariants(
        {(1, 0): 1}, ("x", "y"),
        {(1,): 1}, ("z",),
    )
    assert comparison.status == NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS
    assert "other transformations were not searched" in comparison.reason
