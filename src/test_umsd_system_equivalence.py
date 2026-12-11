"""Tests for exact polynomial-vector-field linear conjugacy verification."""
from fractions import Fraction

import pytest

from umsd.invariants import PolynomialVectorField
from umsd.system_equivalence import (
    SYSTEM_EQUIVALENT,
    SYSTEM_NOT_EQUIVALENT,
    SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
    SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
    UNRESOLVED_BUDGET,
    SystemEquivalenceInputError,
    verify_linear_conjugacy,
)


def oscillator(variables=("x", "v"), frequency_squared=4):
    return PolynomialVectorField(
        variables=variables,
        components=(
            {(0, 1): 1},
            {(1, 0): -frequency_squared},
        ),
    )


def test_identity_map_verifies_identical_systems():
    field = oscillator()
    result = verify_linear_conjugacy(field, field, ((1, 0), (0, 1)))
    assert result.status == SYSTEM_EQUIVALENT
    assert result.complete
    assert result.residuals == ((), ())


def test_exact_rational_shear_verifies_oscillator_conjugacy():
    source = oscillator(("position", "velocity"))
    # x = A y, A=[[1,1],[0,1]]. Then G=A^{-1} J A y:
    # y1' = 4*y1 + 5*y2; y2' = -4*y1 - 4*y2.
    target = PolynomialVectorField(
        variables=("q", "p"),
        components=(
            {(1, 0): 4, (0, 1): 5},
            {(1, 0): -4, (0, 1): -4},
        ),
    )
    result = verify_linear_conjugacy(
        source, target, ((1, 1), (0, 1))
    )
    assert result.status == SYSTEM_EQUIVALENT
    assert result.transformation_matrix == (
        (Fraction(1), Fraction(1)),
        (Fraction(0), Fraction(1)),
    )


def test_rational_diagonal_scaling_verifies_oscillator_conjugacy():
    source = oscillator(("x", "v"))
    target = PolynomialVectorField(
        variables=("q", "p"),
        components=(
            {(0, 1): Fraction(3, 2)},
            {(1, 0): Fraction(-8, 3)},
        ),
    )
    result = verify_linear_conjugacy(
        source, target, ((2, 0), (0, 3))
    )
    assert result.status == SYSTEM_EQUIVALENT


def test_nonconjugate_system_returns_exact_nonzero_residual():
    source = oscillator(frequency_squared=4)
    target = oscillator(("q", "p"), frequency_squared=5)
    result = verify_linear_conjugacy(
        source, target, ((1, 0), (0, 1))
    )
    assert result.status == SYSTEM_NOT_EQUIVALENT
    assert result.complete
    assert result.residuals[1] == (((1, 0), Fraction(1)),)


def test_nonlinear_polynomial_field_is_substituted_exactly():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(2,): -1},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(2,): -2},),
    )
    result = verify_linear_conjugacy(source, target, ((2,),))
    assert result.status == SYSTEM_EQUIVALENT


def test_expansion_budget_returns_unresolved_not_non_equivalence():
    source = PolynomialVectorField(
        variables=("x", "z"),
        components=({(1, 1): 1}, {}),
    )
    target = PolynomialVectorField(
        variables=("y", "w"),
        components=({}, {}),
    )
    result = verify_linear_conjugacy(
        source, target, ((1, 1), (1, -1)), max_intermediate_terms=1
    )
    assert result.status == UNRESOLVED_BUDGET
    assert not result.complete
    assert result.residuals == ()


def test_singular_matrix_and_float_matrix_are_rejected():
    field = oscillator()
    with pytest.raises(SystemEquivalenceInputError, match="invertible"):
        verify_linear_conjugacy(field, field, ((1, 2), (2, 4)))
    with pytest.raises(SystemEquivalenceInputError, match="exact integers or fractions"):
        verify_linear_conjugacy(field, field, ((1.0, 0), (0, 1)))


def test_dimensions_and_budget_are_validated():
    with pytest.raises(SystemEquivalenceInputError, match="dimensions must match"):
        verify_linear_conjugacy(
            oscillator(),
            PolynomialVectorField(("z",), ({(1,): -1},)),
            ((1, 0), (0, 1)),
        )
    with pytest.raises(SystemEquivalenceInputError, match="positive integer"):
        verify_linear_conjugacy(oscillator(), oscillator(), ((1, 0), (0, 1)), max_intermediate_terms=0)

def test_fractional_rational_coordinate_map_is_exact():
    source = oscillator(("x", "v"))
    target = PolynomialVectorField(
        variables=("q", "p"),
        components=(
            {(0, 1): 4},
            {(1, 0): -1},
        ),
    )
    result = verify_linear_conjugacy(
        source, target, ((Fraction(1, 2), 0), (0, 2))
    )
    assert result.status == SYSTEM_EQUIVALENT
    assert result.transformation_matrix[0][0] == Fraction(1, 2)



def test_coefficient_budget_rejects_oversized_matrix_input_without_verdict():
    field = PolynomialVectorField(variables=("x",), components=({},))
    result = verify_linear_conjugacy(
        field,
        field,
        ((2**64,),),
        max_coefficient_bits=64,
    )
    assert result.status == SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 65
    assert result.max_coefficient_bits == 64
    assert result.residuals == ()


def test_coefficient_budget_rejects_oversized_polynomial_coefficient():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(1,): 2**64},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(1,): 2**64},),
    )
    result = verify_linear_conjugacy(
        source,
        target,
        ((1,),),
        max_coefficient_bits=64,
    )
    assert result.status == SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 65
    assert result.residuals == ()


def test_coefficient_budget_catches_growth_during_matrix_rank_elimination():
    field = PolynomialVectorField(
        variables=("x", "y"),
        components=({}, {}),
    )
    matrix = (
        (Fraction(2, 3), Fraction(1, 2)),
        (Fraction(1, 2), Fraction(2, 5)),
    )
    # Every input rational fits in three bits. Exact elimination creates 3/8
    # while reducing the second row, which needs four denominator bits.
    result = verify_linear_conjugacy(
        field,
        field,
        matrix,
        max_coefficient_bits=3,
    )
    assert result.status == SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 4
    assert result.reason.startswith("exact rational arithmetic exceeded")


def test_coefficient_budget_catches_growth_during_polynomial_substitution():
    source = PolynomialVectorField(
        variables=("x",),
        components=({(2,): 1},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(2,): Fraction(7, 5)},),
    )
    result = verify_linear_conjugacy(
        source,
        target,
        ((Fraction(7, 5),),),
        max_coefficient_bits=4,
    )
    assert result.status == SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET
    assert not result.complete
    assert result.largest_coefficient_bits == 6
    assert result.residuals == ()


def test_coefficient_bit_limit_is_validated_and_success_reports_size():
    field = oscillator()
    for invalid in (0, -1, True, 1.5):
        with pytest.raises(
            SystemEquivalenceInputError,
            match="max_coefficient_bits must be a positive integer",
        ):
            verify_linear_conjugacy(
                field,
                field,
                ((1, 0), (0, 1)),
                max_coefficient_bits=invalid,
            )

    result = verify_linear_conjugacy(
        field,
        field,
        ((1, 0), (0, 1)),
    )
    assert result.status == SYSTEM_EQUIVALENT
    assert result.complete
    assert result.max_coefficient_bits == 16_384
    assert 1 <= result.largest_coefficient_bits <= result.max_coefficient_bits



def test_arithmetic_operation_budget_bounds_high_degree_single_monomial():
    # The monomial remains one term throughout substitution, so a term-count
    # cap alone cannot bound the number of repeated exact multiplications.
    source = PolynomialVectorField(
        variables=("x",),
        components=({(200,): 1},),
    )
    target = PolynomialVectorField(
        variables=("y",),
        components=({(200,): 1},),
    )

    result = verify_linear_conjugacy(
        source,
        target,
        ((1,),),
        max_intermediate_terms=10,
        max_arithmetic_operations=10,
    )

    assert result.status == SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET
    assert not result.complete
    assert result.residuals == ()
    assert result.max_arithmetic_operations == 10
    assert result.arithmetic_operations == 11


def test_arithmetic_operation_limit_is_validated_and_reported_on_success():
    field = PolynomialVectorField(variables=("x",), components=({},))
    with pytest.raises(SystemEquivalenceInputError, match="max_arithmetic_operations"):
        verify_linear_conjugacy(
            field,
            field,
            ((1,),),
            max_arithmetic_operations=0,
        )

    result = verify_linear_conjugacy(
        field,
        field,
        ((1,),),
        max_arithmetic_operations=100,
    )
    assert result.status == SYSTEM_EQUIVALENT
    assert result.max_arithmetic_operations == 100
    assert result.arithmetic_operations > 0
