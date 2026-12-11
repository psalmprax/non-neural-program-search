"""Tests for exact Farkas-certificate domain-equivalence verification."""
from fractions import Fraction

import pytest

from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.farkas_preservation import (
    DYNAMICAL_MAP_NOT_VERIFIED,
    DYNAMICAL_MAP_UNRESOLVED_BUDGET,
    FARKAS_CERTIFICATE_REJECTED,
    FARKAS_DOMAIN_PRESERVED,
    FARKAS_UNRESOLVED_ARITHMETIC_BUDGET,
    FARKAS_UNRESOLVED_COEFFICIENT_BUDGET,
    FarkasCertificateInputError,
    FarkasDomainEquivalenceCertificate,
    FarkasImplicationCertificate,
    FarkasInclusionCertificate,
    verify_farkas_domain_equivalence,
)
from umsd.invariants import PolynomialVectorField


def zero_field(*names):
    return PolynomialVectorField(
        variables=tuple(names),
        components=tuple({} for _ in names),
    )


def con(coefficients, relation, bound):
    return LinearConstraint(tuple(coefficients), relation, bound)


def inclusion(*multipliers):
    return FarkasInclusionCertificate(
        tuple(FarkasImplicationCertificate(tuple(row)) for row in multipliers)
    )


def proof(forward, reverse, point):
    return FarkasDomainEquivalenceCertificate(
        source_to_target=inclusion(*forward),
        target_to_source=inclusion(*reverse),
        common_feasible_point=tuple(point),
    )


def test_positive_scaling_verified_with_exact_bidirectional_farkas_multipliers():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    target_domain = LinearConstraintSet(("y",), (con((3,), "LE", 3),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((2,),),
        source_domain,
        target_domain,
        proof(
            forward=((Fraction(3, 2),),),
            reverse=((Fraction(2, 3),),),
            point=(0,),
        ),
    )
    assert result.status == FARKAS_DOMAIN_PRESERVED
    assert result.common_feasible_point_verified
    assert result.source_to_target_verified
    assert result.target_to_source_verified
    assert result.transformed_source_rows == (((Fraction(2),), Fraction(2)),)
    assert result.target_rows == (((Fraction(3),), Fraction(3)),)


def test_sign_flip_domain_is_proved_only_with_correctly_oriented_target():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((-1,), "LE", 0),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 0),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((-1,),),
        source_domain,
        target_domain,
        proof(forward=((1,),), reverse=((1,),), point=(0,)),
    )
    assert result.status == FARKAS_DOMAIN_PRESERVED
    assert result.transformed_source_rows == (((Fraction(1),), Fraction(0)),)


def test_farkas_certificates_prove_redundant_combination_constraints():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            con((-1, 0), "LE", 0),  # x >= 0
            con((0, -1), "LE", 0),  # y >= 0
            con((1, 1), "LE", 1),   # x + y <= 1
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            con((-1, 0), "LE", 0),  # u >= 0
            con((0, -1), "LE", 0),  # v >= 0
            con((1, 1), "LE", 1),   # u + v <= 1
            con((1, 0), "LE", 1),   # redundant: follows from v >= 0
            con((0, 1), "LE", 1),   # redundant: follows from u >= 0
        ),
    )
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        proof(
            forward=(
                (1, 0, 0),
                (0, 1, 0),
                (0, 0, 1),
                (0, 1, 1),
                (1, 0, 1),
            ),
            reverse=(
                (1, 0, 0, 0, 0),
                (0, 1, 0, 0, 0),
                (0, 0, 1, 0, 0),
            ),
            point=(0, 0),
        ),
    )
    assert result.status == FARKAS_DOMAIN_PRESERVED
    assert len(result.target_rows) == 5
    assert result.source_to_target_verified
    assert result.target_to_source_verified


def test_equalities_are_expanded_to_two_non_strict_rows():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "EQ", 2),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "EQ", 1),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((2,),),
        source_domain,
        target_domain,
        proof(
            forward=((Fraction(1, 2), 0), (0, Fraction(1, 2))),
            reverse=((2, 0), (0, 2)),
            point=(1,),
        ),
    )
    assert result.status == FARKAS_DOMAIN_PRESERVED
    assert len(result.transformed_source_rows) == 2
    assert len(result.target_rows) == 2


def test_permuted_variable_orders_are_normalized_before_farkas_checking():
    source = zero_field("x", "z")
    target = zero_field("a", "b")
    source_domain = LinearConstraintSet(
        ("z", "x"),
        (con((1, 0), "LE", 4),),  # z <= 4
    )
    target_domain = LinearConstraintSet(
        ("b", "a"),
        (con((0, 1), "LE", 4),),  # a <= 4
    )
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((0, 1), (1, 0)),
        source_domain,
        target_domain,
        proof(
            forward=((1,),),
            reverse=((1,),),
            point=(0, 0),
        ),
    )
    assert result.status == FARKAS_DOMAIN_PRESERVED
    assert result.transformed_source_rows == (((Fraction(1), Fraction(0)), Fraction(4)),)


def test_invalid_negative_multiplier_is_rejected_without_claiming_non_equivalence():
    source = zero_field("x")
    target = zero_field("y")
    domain_x = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    domain_y = LinearConstraintSet(("y",), (con((2,), "LE", 2),))
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        proof(
            forward=((-1,),),
            reverse=((Fraction(1, 2),),),
            point=(0,),
        ),
    )
    assert result.status == FARKAS_CERTIFICATE_REJECTED
    assert not result.source_to_target_verified
    assert result.failed_source_to_target_rows == (0,)
    assert "no domain-equivalence verdict" in result.reason


def test_invalid_common_point_rejects_the_certificate_even_if_multipliers_are_valid():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((-1,), "LE", 0),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 0),))
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((-1,),),
        source_domain,
        target_domain,
        proof(forward=((1,),), reverse=((1,),), point=(1,)),
    )
    assert result.status == FARKAS_CERTIFICATE_REJECTED
    assert not result.common_feasible_point_verified
    assert result.source_to_target_verified
    assert result.target_to_source_verified


def test_dynamics_must_be_verified_before_domain_certificates_are_checked():
    source = zero_field("x")
    target = PolynomialVectorField(
        variables=("y",),
        components=({(0,): 1},),
    )
    domain_x = LinearConstraintSet(("x",), ())
    domain_y = LinearConstraintSet(("y",), ())
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        proof(forward=(), reverse=(), point=(0,)),
    )
    assert result.status == DYNAMICAL_MAP_NOT_VERIFIED
    assert not result.common_feasible_point_verified


def test_unconstrained_nonempty_domains_can_be_certified_with_empty_row_proofs():
    source = zero_field("x")
    target = zero_field("y")
    domain_x = LinearConstraintSet(("x",), ())
    domain_y = LinearConstraintSet(("y",), ())
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        proof(forward=(), reverse=(), point=(0,)),
    )
    assert result.status == FARKAS_DOMAIN_PRESERVED


def test_float_proof_weights_are_rejected():
    with pytest.raises(FarkasCertificateInputError, match="exact integers or fractions"):
        FarkasImplicationCertificate((0.5,))



def test_farkas_referee_distinguishes_dynamics_coefficient_budget_abstention():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(1,): 2**16384},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(1,): 2**16384},),
    )
    empty_x = LinearConstraintSet(("x",), ())
    empty_y = LinearConstraintSet(("y",), ())
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        empty_x,
        empty_y,
        proof(forward=(), reverse=(), point=(0,)),
    )
    assert result.status == DYNAMICAL_MAP_UNRESOLVED_BUDGET
    assert result.system_verification.status == (
        "UNRESOLVED_COEFFICIENT_BUDGET"
    )
    assert not result.complete
    assert not result.common_feasible_point_verified



def test_farkas_verifier_abstains_when_multiplier_product_exceeds_coefficient_limit():
    source = zero_field("x")
    target = zero_field("y")
    large = 2**80
    source_domain = LinearConstraintSet(( "x",), (con((large,), "LE", 0),))
    target_domain = LinearConstraintSet(( "y",), (con((large,), "LE", 0),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        proof(forward=((large,),), reverse=((large,),), point=(0,)),
        max_coefficient_bits=128,
    )

    assert result.status == FARKAS_UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.transformed_source_rows == ()
    assert result.target_rows == ()
    assert not result.source_to_target_verified
    assert not result.target_to_source_verified
    assert result.largest_coefficient_bits > 128
    assert result.max_coefficient_bits == 128


def test_farkas_verifier_abstains_on_arithmetic_operation_budget_not_certificate_rejection():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 2),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        proof(forward=((1,),), reverse=((1,),), point=(0,)),
        max_arithmetic_operations=1,
    )

    assert result.status == FARKAS_UNRESOLVED_ARITHMETIC_BUDGET
    assert not result.complete
    assert result.transformed_source_rows == ()
    assert result.target_rows == ()
    assert result.arithmetic_operations == 2
    assert result.max_arithmetic_operations == 1


def test_farkas_verifier_bounds_constraint_inputs_even_when_dynamics_are_small():
    source = zero_field("x")
    target = zero_field("y")
    large = 2**20
    domain_x = LinearConstraintSet(("x",), (con((large,), "LE", 0),))
    domain_y = LinearConstraintSet(("y",), (con((large,), "LE", 0),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        proof(forward=((1,),), reverse=((1,),), point=(0,)),
        max_coefficient_bits=16,
    )

    assert result.status == FARKAS_UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits > 16


def test_farkas_verifier_rejects_invalid_budget_configuration():
    with pytest.raises(FarkasCertificateInputError, match="max_coefficient_bits"):
        verify_farkas_domain_equivalence(
            zero_field("x"),
            zero_field("y"),
            ((1,),),
            LinearConstraintSet(("x",), ()),
            LinearConstraintSet(("y",), ()),
            proof(forward=(), reverse=(), point=(0,)),
            max_coefficient_bits=0,
        )



def test_farkas_verifier_preserves_struct003_arithmetic_budget_abstention():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(200,): 1},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(200,): 1},),
    )
    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        LinearConstraintSet(("x",), ()),
        LinearConstraintSet(("y",), ()),
        proof(forward=(), reverse=(), point=(0,)),
        max_intermediate_terms=10,
        max_arithmetic_operations=10,
    )

    assert result.status == DYNAMICAL_MAP_UNRESOLVED_BUDGET
    assert result.system_verification.status == "UNRESOLVED_ARITHMETIC_BUDGET"
    assert not result.complete
    assert result.transformed_source_rows == ()
    assert not result.common_feasible_point_verified



def test_farkas_verifier_abstains_when_multiplier_identity_exhausts_operation_budget():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 2),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 2),))

    result = verify_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        proof(forward=((1,),), reverse=((1,),), point=(0,)),
        max_arithmetic_operations=8,
    )

    assert result.status == FARKAS_UNRESOLVED_ARITHMETIC_BUDGET
    assert not result.complete
    assert result.transformed_source_rows == ()
    assert result.target_rows == ()
    assert not result.source_to_target_verified
    assert not result.target_to_source_verified
    assert result.arithmetic_operations == 9
    assert result.max_arithmetic_operations == 8
