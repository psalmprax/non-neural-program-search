"""Tests for bounded rational transformation proposals and independent checks."""
from fractions import Fraction

import pytest

from umsd.invariants import PolynomialVectorField
from umsd.transformation_search import (
    NO_WITNESS_IN_DECLARED_CLASS,
    PROPOSALS_COMPLETE,
    UNRESOLVED_SEARCH_BUDGET,
    UNRESOLVED_VERIFICATION_BUDGET,
    WITNESS_FOUND,
    TransformationProposalInputError,
    enumerate_monomial_transformations,
    monomial_candidate_count,
    search_monomial_conjugacy,
)


def oscillator(variables=("x", "v"), frequency_squared=4):
    return PolynomialVectorField(
        variables=variables,
        components=(
            {(0, 1): 1},
            {(1, 0): -frequency_squared},
        ),
    )


def test_enumerator_is_complete_and_returns_only_invertible_monomial_maps():
    result = enumerate_monomial_transformations(2, scales=(1, -1))
    assert result.status == PROPOSALS_COMPLETE
    assert result.complete
    assert result.candidate_count == 8
    assert len(result.candidates) == 8
    assert len(set(result.candidates)) == 8
    for matrix in result.candidates:
        assert all(sum(value != 0 for value in row) == 1 for row in matrix)
        assert all(sum(matrix[row][column] != 0 for row in range(2)) == 1 for column in range(2))


def test_candidate_count_formula_is_exact():
    assert monomial_candidate_count(3, (1, -1, Fraction(1, 2))) == 6 * 27


def test_search_recovers_hidden_rational_diagonal_conjugacy():
    source = oscillator()
    # With x=A y and A=diag(2,1), target G=A^-1 F(Ay).
    target = PolynomialVectorField(
        variables=("q", "p"),
        components=(
            {(0, 1): Fraction(1, 2)},
            {(1, 0): -8},
        ),
    )
    result = search_monomial_conjugacy(
        source, target, scales=(1, Fraction(1, 2), 2)
    )
    assert result.status == WITNESS_FOUND
    assert result.witness_matrix is not None
    assert result.witness_referee_result is not None
    assert result.witness_referee_result.residuals == ((), ())
    assert result.candidates_checked <= result.candidate_count


def test_search_rejects_different_dynamics_inside_complete_finite_class():
    source = oscillator(frequency_squared=4)
    target = oscillator(("q", "p"), frequency_squared=5)
    result = search_monomial_conjugacy(source, target, scales=(1, -1))
    assert result.status == NO_WITNESS_IN_DECLARED_CLASS
    assert result.search_complete
    assert result.candidates_checked == result.candidate_count
    assert result.unresolved_candidates == 0


def test_search_budget_exhaustion_returns_no_partial_proposals():
    result = enumerate_monomial_transformations(
        4, scales=(1, -1), max_candidates=100
    )
    assert result.status == UNRESOLVED_SEARCH_BUDGET
    assert result.candidate_count == 384
    assert result.candidates == ()
    assert not result.complete


def test_search_budget_exhaustion_does_not_claim_non_equivalence():
    source = oscillator()
    target = oscillator(("q", "p"))
    result = search_monomial_conjugacy(
        source, target, scales=(1, -1), max_candidates=2
    )
    assert result.status == UNRESOLVED_SEARCH_BUDGET
    assert result.witness_matrix is None
    assert result.candidates_checked == 0


def test_verification_budget_exhaustion_is_not_a_negative_result():
    source = PolynomialVectorField(
        variables=("x", "z"),
        components=(
            {(1, 0): 1, (0, 1): 1},
            {},
        ),
    )
    result = search_monomial_conjugacy(
        source, source, scales=(1,), max_intermediate_terms=1
    )
    assert result.status == UNRESOLVED_VERIFICATION_BUDGET
    assert result.unresolved_candidates == result.candidate_count
    assert not result.search_complete


def test_scale_set_must_be_exact_nonzero_and_finite_sequence():
    with pytest.raises(TransformationProposalInputError, match="exact integers or fractions"):
        enumerate_monomial_transformations(2, scales=(1.0,))
    with pytest.raises(TransformationProposalInputError, match="zero"):
        enumerate_monomial_transformations(2, scales=(0, 1))
    with pytest.raises(TransformationProposalInputError, match="at least one scale"):
        enumerate_monomial_transformations(2, scales=())


def test_duplicate_scales_are_deduplicated_deterministically():
    result = enumerate_monomial_transformations(2, scales=(2, 1, 2, Fraction(1, 1)))
    assert result.scales == (Fraction(1), Fraction(2))
    assert result.candidate_count == 8
    assert len(result.candidates) == 8


def test_dimension_and_budget_validation():
    with pytest.raises(TransformationProposalInputError, match="positive integer"):
        enumerate_monomial_transformations(0)
    with pytest.raises(TransformationProposalInputError, match="positive integer"):
        enumerate_monomial_transformations(2, max_candidates=0)



def test_search_treats_coefficient_budget_exhaustion_as_unresolved():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(1,): 2**64},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(1,): 2**64},),
    )
    result = search_monomial_conjugacy(
        source,
        target,
        scales=(1,),
        max_coefficient_bits=64,
    )
    assert result.status == UNRESOLVED_VERIFICATION_BUDGET
    assert result.candidates_checked == 1
    assert result.unresolved_candidates == 1
    assert result.witness_matrix is None
    assert not result.search_complete


def test_search_validates_coefficient_budget():
    field = oscillator()
    for invalid in (0, -1, True, 1.5):
        with pytest.raises(
            TransformationProposalInputError,
            match="max_coefficient_bits must be a positive integer",
        ):
            search_monomial_conjugacy(
                field,
                field,
                scales=(1,),
                max_coefficient_bits=invalid,
            )



def test_search_treats_arithmetic_operation_exhaustion_as_unresolved():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(200,): 1},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(200,): 1},),
    )
    result = search_monomial_conjugacy(
        source,
        target,
        scales=(1,),
        max_intermediate_terms=10,
        max_arithmetic_operations=10,
    )

    assert result.status == UNRESOLVED_VERIFICATION_BUDGET
    assert result.candidates_checked == 1
    assert result.unresolved_candidates == 1
    assert result.witness_matrix is None
    assert not result.search_complete


def test_transformation_search_validates_arithmetic_budget():
    field = oscillator()
    with pytest.raises(
        TransformationProposalInputError,
        match="max_arithmetic_operations must be a positive integer",
    ):
        search_monomial_conjugacy(
            field,
            field,
            scales=(1,),
            max_arithmetic_operations=0,
        )
