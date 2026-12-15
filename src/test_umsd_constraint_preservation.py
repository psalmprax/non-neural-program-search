"""Tests for STRUCT-006 exact linear constraint preservation."""
from fractions import Fraction

import pytest

from umsd.constraint_preservation import (
    CONSTRAINT_DOMAIN_NOT_PRESERVED,
    CONSTRAINT_DOMAIN_PRESERVED,
    CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET,
    DYNAMICAL_MAP_NOT_VERIFIED,
    ConstraintPreservationInputError,
    LinearConstraint,
    LinearConstraintSet,
    adjudicate_linear_constraint_preservation,
)
from umsd.invariants import PolynomialVectorField


def zero_field(name):
    return PolynomialVectorField(variables=(name,), components=({},))


def constraint(coefficients, relation, bound):
    return LinearConstraint(
        coefficients=tuple(coefficients),
        relation=relation,
        bound=bound,
    )


def test_positive_coordinate_scaling_preserves_halfspace():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (constraint((1,), "LE", 2),),  # x <= 2
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (constraint((3,), "LE", 3),),  # 3y <= 3
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((2,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED
    assert result.transformed_source_constraints == result.target_constraints
    assert result.complete


def test_sign_flip_detects_nonnegative_to_nonpositive_domain_change():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (constraint((-1,), "LE", 0),),  # x >= 0
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (constraint((-1,), "LE", 0),),  # y >= 0, not the image under x=-y
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((-1,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_NOT_PRESERVED
    assert result.unmatched_transformed_source_constraints
    assert result.unmatched_target_constraints


def test_sign_flip_passes_when_target_domain_is_correctly_transformed():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (constraint((-1,), "LE", 0),),  # x >= 0
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (constraint((1,), "LE", 0),),  # y <= 0
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((-1,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED


def test_affine_equalities_are_invariant_under_nonzero_rational_scaling():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (constraint((1,), "EQ", 2),),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (constraint((-3,), "EQ", -3),),
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((2,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED


def test_constraint_coefficients_are_reordered_by_variable_names():
    source = PolynomialVectorField(
        variables=("x", "z"),
        components=({}, {}),
    )
    target = PolynomialVectorField(
        variables=("a", "b"),
        components=({}, {}),
    )
    # A maps x=b and z=a.
    source_domain = LinearConstraintSet(
        ("z", "x"),
        (constraint((1, 0), "LE", 4),),  # z <= 4
    )
    target_domain = LinearConstraintSet(
        ("b", "a"),
        (constraint((0, 1), "LE", 4),),  # a <= 4? reordered below
    )
    result = adjudicate_linear_constraint_preservation(
        source,
        target,
        ((0, 1), (1, 0)),
        source_domain,
        target_domain,
    )
    # z maps to a, hence target a <= 4.
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED


def test_unconstrained_domain_is_preserved_only_by_unconstrained_target():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), ())
    target_domain = LinearConstraintSet(("y",), ())
    result = adjudicate_linear_constraint_preservation(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED

    bounded_target = LinearConstraintSet(
        ("y",),
        (constraint((1,), "LE", 10),),
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((1,),), source_domain, bounded_target
    )
    assert result.status == CONSTRAINT_DOMAIN_NOT_PRESERVED


def test_constraint_check_is_blocked_when_dynamics_are_not_verified():
    source = zero_field("x")
    target = PolynomialVectorField(
        variables=("y",),
        components=({(0,): 1},),
    )
    domain_x = LinearConstraintSet(("x",), ())
    domain_y = LinearConstraintSet(("y",), ())
    result = adjudicate_linear_constraint_preservation(
        source, target, ((1,),), domain_x, domain_y
    )
    assert result.status == DYNAMICAL_MAP_NOT_VERIFIED
    assert not result.transformed_source_constraints
    assert not result.complete  # the domain comparison is skipped when dynamics fail
    assert result.system_verification.complete


def test_exact_input_validation_rejects_float_and_variable_mismatch():
    with pytest.raises(ConstraintPreservationInputError, match="exact integers or fractions"):
        constraint((0.5,), "LE", 1)
    with pytest.raises(ConstraintPreservationInputError, match="relation"):
        constraint((1,), "LT", 1)
    with pytest.raises(ConstraintPreservationInputError, match="variables must match"):
        adjudicate_linear_constraint_preservation(
            zero_field("x"),
            zero_field("y"),
            ((1,),),
            LinearConstraintSet(("other",), ()),
            LinearConstraintSet(("y",), ()),
        )


def test_duplicate_scaled_atoms_are_deduplicated_without_changing_the_domain():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (
            constraint((1,), "LE", 2),
            constraint((2,), "LE", 4),
        ),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (constraint((1,), "LE", 1),),
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((2,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED



def test_equivalent_domain_accepts_combination_derived_redundant_constraints():
    source = PolynomialVectorField(
        variables=("x", "y"),
        components=({}, {}),
    )
    target = PolynomialVectorField(
        variables=("u", "v"),
        components=({}, {}),
    )
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            constraint((-1, 0), "LE", 0),
            constraint((0, -1), "LE", 0),
            constraint((1, 1), "LE", 1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            constraint((-1, 0), "LE", 0),
            constraint((0, -1), "LE", 0),
            constraint((1, 1), "LE", 1),
            constraint((1, 0), "LE", 1),
            constraint((0, 1), "LE", 1),
        ),
    )
    result = adjudicate_linear_constraint_preservation(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED
    assert result.complete
    assert result.generated_rows > 0


def test_equivalent_empty_domains_with_different_constraints_are_equal():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (constraint((1,), "LE", 0), constraint((-1,), "LE", -1)),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (constraint((1,), "LE", 2), constraint((-1,), "LE", -3)),
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_PRESERVED


def test_distinct_polyhedra_return_exact_negative_inclusion_certificate():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",), (constraint((1,), "LE", 1),)
    )
    target_domain = LinearConstraintSet(
        ("y",), (constraint((1,), "LE", 2),)
    )
    result = adjudicate_linear_constraint_preservation(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == CONSTRAINT_DOMAIN_NOT_PRESERVED
    assert result.complete
    assert result.failed_inclusions


def test_polyhedral_elimination_budget_exhaustion_is_unresolved():
    source = zero_field("x")
    target = zero_field("y")
    domain_x = LinearConstraintSet(
        ("x",), (constraint((1,), "LE", 1),)
    )
    domain_y = LinearConstraintSet(
        ("y",), (constraint((1,), "LE", 1),)
    )
    result = adjudicate_linear_constraint_preservation(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        max_generated_rows=1,
    )
    assert result.status == CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET
    assert not result.complete
    assert result.reason.startswith("the exact elimination row budget was exhausted")



def test_struct006_adapter_preserves_coefficient_budget_abstention():
    source = PolynomialVectorField(
        variables=("x", "y"),
        components=({}, {}),
    )
    target = PolynomialVectorField(
        variables=("u", "v"),
        components=({}, {}),
    )
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            constraint((1, Fraction(7, 5)), "LE", 1),
            constraint((-1, Fraction(7, 5)), "LE", 1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            constraint((1, Fraction(7, 5)), "LE", 1),
            constraint((-1, Fraction(7, 5)), "LE", 1),
        ),
    )
    result = adjudicate_linear_constraint_preservation(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        max_coefficient_bits=3,
    )
    assert result.status == CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET
    assert not result.complete
    assert result.polyhedral_verification is not None
    assert result.polyhedral_verification.status == (
        "UNRESOLVED_COEFFICIENT_BUDGET"
    )
    # An unresolved exact run must not trigger unbudgeted diagnostic arithmetic.
    assert result.transformed_source_constraints == ()
    assert result.target_constraints == ()



def test_struct006_adapter_propagates_struct003_coefficient_budget_abstention():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(1,): 2**64},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(1,): 2**64},),
    )
    result = adjudicate_linear_constraint_preservation(
        source,
        target,
        ((1,),),
        LinearConstraintSet(("x",), ()),
        LinearConstraintSet(("y",), ()),
        max_coefficient_bits=64,
    )
    assert result.status == CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET
    assert not result.complete
    assert result.polyhedral_verification is not None
    assert result.polyhedral_verification.status == (
        "UNRESOLVED_COEFFICIENT_BUDGET"
    )
    assert result.generated_rows == 0
    assert result.transformed_source_constraints == ()
    assert result.target_constraints == ()



def test_struct006_adapter_propagates_fourier_motzkin_arithmetic_abstention():
    source = zero_field("x")
    target = zero_field("y")
    domain_x = LinearConstraintSet(
        ("x",), (constraint((1,), "LE", 1),)
    )
    domain_y = LinearConstraintSet(
        ("y",), (constraint((1,), "LE", 1),)
    )
    result = adjudicate_linear_constraint_preservation(
        source,
        target,
        ((1,),),
        domain_x,
        domain_y,
        max_arithmetic_operations=3,
    )

    assert result.status == CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET
    assert not result.complete
    assert result.polyhedral_verification is not None
    assert result.polyhedral_verification.status == (
        "UNRESOLVED_ARITHMETIC_BUDGET"
    )
    assert result.transformed_source_constraints == ()
    assert result.target_constraints == ()


def test_shared_constraint_types_and_authoritative_verdict():
    from umsd import _linear_constraints as types
    from umsd import constraint_preservation as compat
    from umsd import polyhedral_equivalence as poly
    assert compat.LinearConstraint is types.LinearConstraint
    assert compat.LinearConstraintSet is poly.LinearConstraintSet is types.LinearConstraintSet
    assert compat.ConstraintPreservationInputError is poly.ConstraintPreservationInputError is types.ConstraintPreservationInputError
    with pytest.raises(compat.ConstraintPreservationInputError):
        types.LinearConstraint((0.5,), "LE", 1)
    source, target = zero_field("x"), zero_field("y")
    left = types.LinearConstraintSet(("x",), (constraint((1,), "LE", 2),))
    for bound, status in ((1, CONSTRAINT_DOMAIN_PRESERVED), (2, CONSTRAINT_DOMAIN_NOT_PRESERVED)):
        right = LinearConstraintSet(("y",), (constraint((1,), "LE", bound),))
        direct = poly.verify_polyhedral_equivalence(source, target, ((2,),), left, right)
        wrapped = compat.adjudicate_linear_constraint_preservation(source, target, ((2,),), left, right)
        assert wrapped.status == status
        assert wrapped.polyhedral_verification == direct
        assert wrapped.complete == direct.complete
