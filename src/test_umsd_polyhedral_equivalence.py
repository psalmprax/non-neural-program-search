"""Tests for exact polyhedral equivalence and rational counterexamples."""
from fractions import Fraction

import pytest

from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.invariants import PolynomialVectorField
from umsd.polyhedral_equivalence import (
    DYNAMICAL_MAP_NOT_VERIFIED,
    POLYHEDRA_EQUIVALENT,
    POLYHEDRA_NOT_EQUIVALENT,
    UNRESOLVED_ELIMINATION_BUDGET,
    UNRESOLVED_COEFFICIENT_BUDGET,
    UNRESOLVED_DYNAMICAL_BUDGET,
    UNRESOLVED_ARITHMETIC_BUDGET,
    PolyhedralEquivalenceInputError,
    verify_polyhedral_equivalence,
)


def zero_field(*names):
    return PolynomialVectorField(
        variables=tuple(names),
        components=tuple({} for _ in names),
    )


def con(coefficients, relation, bound):
    return LinearConstraint(tuple(coefficients), relation, bound)


def test_different_intervals_return_exact_rational_counterexample():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((1,), "LE", 1),
            con((-1,), "LE", 1),
        ),  # -1 <= x <= 1
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((1,), "LE", 2),
            con((-1,), "LE", 1),
        ),  # -1 <= y <= 2
    )

    result = verify_polyhedral_equivalence(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    assert result.source_to_target_status == "INCLUDED"
    assert result.target_to_source_status == "NOT_INCLUDED"
    counterexample = result.target_to_source_counterexample
    assert counterexample is not None
    assert counterexample.direction == "TARGET_NOT_SUBSET_OF_TRANSFORMED_SOURCE"
    assert counterexample.point[0] > 1
    assert counterexample.target_domain_satisfied
    assert not counterexample.source_domain_satisfied
    assert result.complete


def test_sign_flip_returns_witnesses_for_both_failed_inclusion_directions():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",), (con((-1,), "LE", 0),)  # x >= 0
    )
    target_domain = LinearConstraintSet(
        ("y",), (con((-1,), "LE", 0),)  # y >= 0; wrong under x=-y
    )

    result = verify_polyhedral_equivalence(
        source, target, ((-1,),), source_domain, target_domain
    )
    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    left = result.source_to_target_counterexample
    right = result.target_to_source_counterexample
    assert left is not None and right is not None
    assert left.point[0] < 0
    assert right.point[0] > 0
    assert left.source_domain_satisfied and not left.target_domain_satisfied
    assert right.target_domain_satisfied and not right.source_domain_satisfied


def test_redundant_triangle_constraints_are_proved_equivalent():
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
            con((1, 0), "LE", 1),  # implied by v >= 0 and u+v <= 1
            con((0, 1), "LE", 1),  # implied by u >= 0 and u+v <= 1
        ),
    )

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
    )
    assert result.status == POLYHEDRA_EQUIVALENT
    assert result.source_to_target_status == "INCLUDED"
    assert result.target_to_source_status == "INCLUDED"
    assert result.source_to_target_counterexample is None
    assert result.target_to_source_counterexample is None
    assert result.complete


def test_equivalent_empty_domains_with_different_contradictions_are_equal():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((1,), "LE", 0),
            con((-1,), "LE", -1),
        ),  # x <= 0 and x >= 1: empty
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((1,), "LE", 2),
            con((-1,), "LE", -3),
        ),  # y <= 2 and y >= 3: empty
    )

    result = verify_polyhedral_equivalence(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == POLYHEDRA_EQUIVALENT
    assert result.source_to_target_status == "INCLUDED"
    assert result.target_to_source_status == "INCLUDED"
    assert result.complete


def test_one_empty_and_one_nonempty_domain_return_nonempty_side_witness():
    source = zero_field("x")
    target = zero_field("y")
    empty_source = LinearConstraintSet(
        ("x",),
        (
            con((1,), "LE", 0),
            con((-1,), "LE", -1),
        ),
    )
    nonempty_target = LinearConstraintSet(("y",), ())

    result = verify_polyhedral_equivalence(
        source, target, ((1,),), empty_source, nonempty_target
    )
    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    counterexample = result.target_to_source_counterexample
    assert counterexample is not None
    assert counterexample.target_domain_satisfied
    assert not counterexample.source_domain_satisfied


def test_affine_equalities_are_compared_after_coordinate_transform():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "EQ", 2),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "EQ", 1),))

    result = verify_polyhedral_equivalence(
        source, target, ((2,),), source_domain, target_domain
    )
    assert result.status == POLYHEDRA_EQUIVALENT


def test_permuted_constraint_and_field_variable_orders_are_supported():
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

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((0, 1), (1, 0)),
        source_domain,
        target_domain,
    )
    assert result.status == POLYHEDRA_EQUIVALENT


def test_closed_boundary_is_not_mistaken_for_a_strict_violation():
    source = zero_field("x")
    target = zero_field("y")
    domain = LinearConstraintSet(("x",), (con((1,), "LE", 0),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 0),))

    result = verify_polyhedral_equivalence(
        source, target, ((1,),), domain, target_domain
    )
    assert result.status == POLYHEDRA_EQUIVALENT


def test_row_budget_exhaustion_is_unresolved_not_a_verdict():
    source = zero_field("x")
    target = zero_field("y")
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

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        max_generated_rows=1,
    )
    assert result.status == UNRESOLVED_ELIMINATION_BUDGET
    assert not result.complete
    assert result.source_to_target_status == "UNRESOLVED" or result.target_to_source_status == "UNRESOLVED"


def test_dynamics_must_be_verified_before_polyhedral_referee_runs():
    source = zero_field("x")
    target = PolynomialVectorField(
        variables=("y",),
        components=({(0,): 1},),
    )
    source_domain = LinearConstraintSet(("x",), ())
    target_domain = LinearConstraintSet(("y",), ())

    result = verify_polyhedral_equivalence(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == DYNAMICAL_MAP_NOT_VERIFIED
    assert not result.complete
    assert result.generated_rows == 0


def test_invalid_float_budget_and_variable_metadata_are_rejected():
    with pytest.raises(PolyhedralEquivalenceInputError, match="positive integer"):
        verify_polyhedral_equivalence(
            zero_field("x"),
            zero_field("y"),
            ((1,),),
            LinearConstraintSet(("x",), ()),
            LinearConstraintSet(("y",), ()),
            max_generated_rows=0,
        )
    with pytest.raises(PolyhedralEquivalenceInputError, match="variables must match"):
        verify_polyhedral_equivalence(
            zero_field("x"),
            zero_field("y"),
            ((1,),),
            LinearConstraintSet(("wrong",), ()),
            LinearConstraintSet(("y",), ()),
        )



def test_two_dimensional_counterexample_is_rational_and_satisfies_source_domain():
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
            con((-1, 0), "LE", 0),
            con((0, -1), "LE", 0),
            con((1, 1), "LE", 1),
            con((3, 0), "LE", 1),  # u <= 1/3
        ),
    )
    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
    )
    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    counterexample = result.source_to_target_counterexample
    assert counterexample is not None
    x_value, y_value = counterexample.point
    assert isinstance(x_value, Fraction) and isinstance(y_value, Fraction)
    assert x_value >= 0 and y_value >= 0
    assert x_value + y_value <= 1
    assert x_value > Fraction(1, 3)
    assert counterexample.source_domain_satisfied
    assert not counterexample.target_domain_satisfied



def test_coefficient_budget_rejects_oversized_input_rational_without_verdict():
    source = zero_field("x")
    target = zero_field("y")
    large_bound = 2**64
    source_domain = LinearConstraintSet(
        ("x",), (con((1,), "LE", large_bound),)
    )
    target_domain = LinearConstraintSet(
        ("y",), (con((1,), "LE", large_bound),)
    )

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        max_coefficient_bits=64,
    )
    assert result.status == UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 65
    assert result.max_coefficient_bits == 64
    assert result.source_to_target_status == "UNRESOLVED"
    assert result.target_to_source_status == "UNRESOLVED"


def test_coefficient_budget_catches_growth_created_inside_fourier_motzkin():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            con((1, Fraction(7, 5)), "LE", 1),
            con((-1, Fraction(7, 5)), "LE", 1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            con((1, Fraction(7, 5)), "LE", 1),
            con((-1, Fraction(7, 5)), "LE", 1),
        ),
    )

    # Every supplied rational fits in three bits. Eliminating x combines
    # 7/5 + 7/5 = 14/5, whose numerator needs four bits.
    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        max_coefficient_bits=3,
    )
    assert result.status == UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 4
    assert result.reason.startswith("the exact Fourier-Motzkin computation exceeded")


def test_coefficient_budget_rejects_invalid_limits():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), ())
    target_domain = LinearConstraintSet(("y",), ())

    for invalid in (0, -1, True, 1.5):
        with pytest.raises(
            PolyhedralEquivalenceInputError,
            match="max_coefficient_bits must be a positive integer",
        ):
            verify_polyhedral_equivalence(
                source,
                target,
                ((1,),),
                source_domain,
                target_domain,
                max_coefficient_bits=invalid,
            )


def test_successful_result_reports_exact_rational_size_ceiling():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",), (con((1,), "LE", Fraction(1, 3)),)
    )
    target_domain = LinearConstraintSet(
        ("y",), (con((1,), "LE", Fraction(1, 3)),)
    )
    result = verify_polyhedral_equivalence(
        source, target, ((1,),), source_domain, target_domain
    )
    assert result.status == POLYHEDRA_EQUIVALENT
    assert result.complete
    assert result.max_coefficient_bits == 16_384
    assert 1 <= result.largest_coefficient_bits <= result.max_coefficient_bits



def test_coefficient_budget_catches_denominator_growth_created_inside_elimination():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            con((1, Fraction(1, 5)), "LE", 1),
            con((-1, Fraction(1, 7)), "LE", 1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            con((1, Fraction(1, 5)), "LE", 1),
            con((-1, Fraction(1, 7)), "LE", 1),
        ),
    )

    # The input denominators need at most three bits, but elimination can
    # create 1/5 + 1/7 = 12/35, whose denominator needs six bits.
    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        max_coefficient_bits=3,
    )
    assert result.status == UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 6



def test_polyhedral_gate_propagates_struct003_coefficient_budget_abstention():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(1,): 2**64},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(1,): 2**64},),
    )
    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        LinearConstraintSet(("x",), ()),
        LinearConstraintSet(("y",), ()),
        max_coefficient_bits=64,
    )
    assert result.status == UNRESOLVED_COEFFICIENT_BUDGET
    assert result.system_verification.status == (
        "UNRESOLVED_COEFFICIENT_BUDGET"
    )
    assert not result.complete
    assert result.generated_rows == 0
    assert result.largest_coefficient_bits == 65


def test_polyhedral_gate_distinguishes_struct003_term_budget_from_bad_map():
    source = PolynomialVectorField(
        variables=("x", "z"),
        components=({(1, 1): 1}, {}),
    )
    target = PolynomialVectorField(
        variables=("y", "w"),
        components=({}, {}),
    )
    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 1), (1, -1)),
        LinearConstraintSet(("x", "z"), ()),
        LinearConstraintSet(("y", "w"), ()),
        max_intermediate_terms=1,
    )
    assert result.status == UNRESOLVED_DYNAMICAL_BUDGET
    assert result.system_verification.status == "UNRESOLVED_BUDGET"
    assert not result.complete
    assert result.generated_rows == 0



def test_polyhedral_operation_budget_covers_fourier_motzkin_not_only_dynamics():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 1),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 1),))

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        max_arithmetic_operations=9,
    )

    assert result.status == UNRESOLVED_ARITHMETIC_BUDGET
    assert not result.complete
    assert result.source_to_target_status == UNRESOLVED_ARITHMETIC_BUDGET
    assert result.target_to_source_status == "UNRESOLVED"
    assert result.source_to_target_counterexample is None
    assert result.target_to_source_counterexample is None
    assert result.arithmetic_operations == 10
    assert result.max_arithmetic_operations == 9


def test_polyhedral_operation_budget_is_reported_on_success():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(("x",), (con((1,), "LE", 1),))
    target_domain = LinearConstraintSet(("y",), (con((1,), "LE", 1),))

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        max_arithmetic_operations=100,
    )

    assert result.status == POLYHEDRA_EQUIVALENT
    assert result.complete
    assert result.max_arithmetic_operations == 100
    assert result.arithmetic_operations > 0
