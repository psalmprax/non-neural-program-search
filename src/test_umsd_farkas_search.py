"""Tests for bounded exact Farkas multiplier proposal search."""
from fractions import Fraction

import pytest

from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.farkas_preservation import FARKAS_DOMAIN_PRESERVED
from umsd.farkas_search import (
    COMMON_FEASIBLE_POINT_INVALID,
    DYNAMICAL_MAP_NOT_VERIFIED,
    DYNAMICAL_MAP_UNRESOLVED_BUDGET,
    FARKAS_PROPOSALS_FOUND,
    NO_FARKAS_CERTIFICATE_FOUND,
    UNRESOLVED_SEARCH_BUDGET,
    UNRESOLVED_ARITHMETIC_BUDGET,
    UNRESOLVED_COEFFICIENT_BUDGET,
    FarkasSearchInputError,
    farkas_support_candidate_count,
    search_farkas_domain_equivalence,
)
from umsd.invariants import PolynomialVectorField
from umsd.rational_budget import CoefficientBitBudgetExceeded, ExactRationalBudget
from umsd.farkas_search import _solve_independent_columns


def zero_field(*names):
    return PolynomialVectorField(
        variables=tuple(names),
        components=tuple({} for _ in names),
    )


def con(coefficients, relation, bound):
    return LinearConstraint(tuple(coefficients), relation, bound)


def test_support_count_uses_conic_caratheodory_dimension_bound():
    # One source row plus the bound-slack generator gives two generators.
    # In R^2, enumerate supports of sizes zero, one and two.
    assert farkas_support_candidate_count(1, 1) == 4
    assert farkas_support_candidate_count(3, 2) == 15
    with pytest.raises(FarkasSearchInputError, match="nonnegative integer"):
        farkas_support_candidate_count(-1, 1)


def test_proposer_discovers_and_independently_verifies_scaled_halfspace():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    target_domain = LinearConstraintSet(("y",), (con((3,), "LE", 3),))

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((2,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
        max_candidate_subsets=100,
    )
    assert result.status == FARKAS_PROPOSALS_FOUND
    assert result.certificate is not None
    assert result.verification is not None
    assert result.verification.status == FARKAS_DOMAIN_PRESERVED
    assert result.complete
    assert result.candidate_subsets_total == 8
    assert result.candidate_subsets_examined <= result.candidate_subsets_total


def test_proposer_finds_combination_proofs_for_redundant_triangle_constraints():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            con((-1, 0), "LE", 0),
            con((0, -1), "LE", 0),
            con((1, 1), "LE", 1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            con((-1, 0), "LE", 0),
            con((0, -1), "LE", 0),
            con((1, 1), "LE", 1),
            con((1, 0), "LE", 1),  # implied by -v <= 0 and u+v <= 1
            con((0, 1), "LE", 1),  # implied by -u <= 0 and u+v <= 1
        ),
    )

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        common_feasible_point=(0, 0),
        max_candidate_subsets=1_000,
    )
    assert result.status == FARKAS_PROPOSALS_FOUND
    assert result.verification.status == FARKAS_DOMAIN_PRESERVED
    assert result.candidate_subsets_total == 201
    # The proposer finds at least one combined-row proof with a support
    # containing two source inequalities (the verifier then checks it).
    multipliers = [
        cert.multipliers
        for cert in result.certificate.source_to_target.row_certificates
    ]
    assert any(sum(value != 0 for value in row) >= 2 for row in multipliers)


def test_search_budget_is_checked_before_enumeration_and_returns_no_partial_proof():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    target_domain = LinearConstraintSet(("y",), (con((3,), "LE", 3),))

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((2,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
        max_candidate_subsets=7,
    )
    assert result.status == UNRESOLVED_SEARCH_BUDGET
    assert result.candidate_subsets_total == 8
    assert result.candidate_subsets_examined == 0
    assert result.certificate is None
    assert not result.complete


def test_search_returns_no_certificate_without_promoting_non_equivalence_verdict():
    source = zero_field("x")
    target = zero_field("y")
    # Source: -1 <= x <= 1. Target: -1 <= y <= 2.
    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((1,), "LE", 1),
            con((-1,), "LE", 1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((1,), "LE", 2),
            con((-1,), "LE", 1),
        ),
    )

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
        max_candidate_subsets=1_000,
    )
    assert result.status == NO_FARKAS_CERTIFICATE_FOUND
    assert result.failed_direction == "TARGET_TO_SOURCE"
    assert result.failed_row_index == 0
    assert result.certificate is None
    assert "not emitted as a domain non-equivalence verdict" in result.reason


def test_common_point_must_be_exact_and_feasible_before_search():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((-1,), "LE", 0),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 0),))

    bad = search_farkas_domain_equivalence(
        source,
        target,
        ((-1,),),
        source_domain,
        target_domain,
        common_feasible_point=(1,),
    )
    assert bad.status == COMMON_FEASIBLE_POINT_INVALID
    assert bad.candidate_subsets_examined == 0
    assert bad.certificate is None

    with pytest.raises(FarkasSearchInputError, match="exact integers or fractions"):
        search_farkas_domain_equivalence(
            source,
            target,
            ((-1,),),
            source_domain,
            target_domain,
            common_feasible_point=(0.5,),
        )


def test_dynamics_must_pass_before_farkas_search():
    source = zero_field("x")
    target = PolynomialVectorField(
        variables=("y",),
        components=({(0,): 1},),
    )
    source_domain = LinearConstraintSet(("x",), ())
    target_domain = LinearConstraintSet(("y",), ())
    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
    )
    assert result.status == DYNAMICAL_MAP_NOT_VERIFIED
    assert result.candidate_subsets_examined == 0
    assert result.certificate is None


def test_unconstrained_domains_are_certified_without_nonempty_support_enumeration():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), ())
    target_domain = LinearConstraintSet(("y",), ())
    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
        max_candidate_subsets=1,
    )
    assert result.status == FARKAS_PROPOSALS_FOUND
    assert result.candidate_subsets_total == 0
    assert result.verification.status == FARKAS_DOMAIN_PRESERVED


def test_affine_equalities_are_expanded_and_certificates_are_found():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "EQ", 2),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "EQ", 1),))
    result = search_farkas_domain_equivalence(
        source,
        target,
        ((2,),),
        source_domain,
        target_domain,
        common_feasible_point=(1,),
        max_candidate_subsets=100,
    )
    assert result.status == FARKAS_PROPOSALS_FOUND
    assert len(result.certificate.source_to_target.row_certificates) == 2
    assert len(result.certificate.target_to_source.row_certificates) == 2


def test_invalid_candidate_budget_is_rejected():
    with pytest.raises(FarkasSearchInputError, match="positive integer"):
        search_farkas_domain_equivalence(
            zero_field("x"),
            zero_field("y"),
            ((1,),),
            LinearConstraintSet(("x",), ()),
            LinearConstraintSet(("y",), ()),
            common_feasible_point=(0,),
            max_candidate_subsets=0,
        )



def test_proposer_uses_positive_bound_slack_for_redundant_target_row():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((1,), "LE", 1),
            con((-1,), "LE", -1),
        ),  # x = 1
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((1,), "LE", 1),
            con((-1,), "LE", -1),
            con((2,), "LE", 3),  # redundant: x=1 implies 2*y <= 2 <= 3
        ),
    )
    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        common_feasible_point=(1,),
        max_candidate_subsets=500,
    )
    assert result.status == FARKAS_PROPOSALS_FOUND
    assert result.verification.status == FARKAS_DOMAIN_PRESERVED
    # The redundant final target row is proved with multiplier 2 on x <= 1,
    # leaving a positive slack of 3 - 2 = 1.
    final_row = result.certificate.source_to_target.row_certificates[2]
    assert final_row.multipliers == (Fraction(2), Fraction(0))



def test_farkas_search_preserves_dynamics_coefficient_budget_abstention():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(1,): 2**16384},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(1,): 2**16384},),
    )
    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        LinearConstraintSet(("x",), ()),
        LinearConstraintSet(("y",), ()),
        common_feasible_point=(0,),
    )
    assert result.status == DYNAMICAL_MAP_UNRESOLVED_BUDGET
    assert result.system_verification.status == (
        "UNRESOLVED_COEFFICIENT_BUDGET"
    )
    assert result.candidate_subsets_examined == 0
    assert result.certificate is None
    assert not result.complete



def test_farkas_search_abstains_when_elimination_intermediate_exceeds_bit_limit():
    # Every input coefficient is <= 127 (8 bits), but the first elimination
    # product is 127 * 127 = 16129 (14 bits).
    budget = ExactRationalBudget(
        max_coefficient_bits=8,
        max_arithmetic_operations=100,
    )
    columns = ((1, 127), (127, 1))
    with pytest.raises(CoefficientBitBudgetExceeded):
        _solve_independent_columns(
            columns,
            (1, 1),
            budget=budget,
        )
    assert budget.largest_coefficient_bits > 8


def test_farkas_search_abstains_when_constraint_coefficient_exceeds_bit_limit():
    source = zero_field("x")
    target = zero_field("y")
    large = 2**20

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        LinearConstraintSet(("x",), (con((large,), "LE", 0),)),
        LinearConstraintSet(("y",), (con((large,), "LE", 0),)),
        common_feasible_point=(0,),
        max_coefficient_bits=16,
    )

    assert result.status == UNRESOLVED_COEFFICIENT_BUDGET
    assert result.certificate is None
    assert result.candidate_subsets_examined == 0
    assert not result.complete
    assert result.largest_coefficient_bits > 16


def test_farkas_search_abstains_on_arithmetic_operation_budget_without_partial_proof():
    source = zero_field("x")
    target = zero_field("y")
    domain_x = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    domain_y = LinearConstraintSet(("y",), (con((1,), "LE", 2),))

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        common_feasible_point=(0,),
        max_arithmetic_operations=1,
    )

    assert result.status == UNRESOLVED_ARITHMETIC_BUDGET
    assert result.certificate is None
    assert result.candidate_subsets_examined == 0
    assert not result.complete
    assert result.arithmetic_operations == 2
    assert result.max_arithmetic_operations == 1


def test_farkas_search_validates_rational_budget_configuration():
    with pytest.raises(FarkasSearchInputError, match="max_arithmetic_operations"):
        search_farkas_domain_equivalence(
            zero_field("x"),
            zero_field("y"),
            ((1,),),
            LinearConstraintSet(("x",), ()),
            LinearConstraintSet(("y",), ()),
            common_feasible_point=(0,),
            max_arithmetic_operations=0,
        )



def test_farkas_search_preserves_struct003_arithmetic_budget_abstention():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(200,): 1},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(200,): 1},),
    )
    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        LinearConstraintSet(("x",), ()),
        LinearConstraintSet(("y",), ()),
        common_feasible_point=(0,),
        max_intermediate_terms=10,
        max_arithmetic_operations=10,
    )

    assert result.status == DYNAMICAL_MAP_UNRESOLVED_BUDGET
    assert result.system_verification.status == "UNRESOLVED_ARITHMETIC_BUDGET"
    assert result.candidate_subsets_examined == 0
    assert result.certificate is None
    assert not result.complete



def test_farkas_search_abstains_inside_gaussian_elimination_without_partial_certificate():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 2),))

    result = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
        max_candidate_subsets=100,
        max_arithmetic_operations=8,
    )

    assert result.status == UNRESOLVED_ARITHMETIC_BUDGET
    assert result.certificate is None
    assert result.candidate_subsets_examined == 2
    assert not result.complete
    assert result.arithmetic_operations == 9
    assert result.max_arithmetic_operations == 8
