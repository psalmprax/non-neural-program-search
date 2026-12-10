"""Tests for exact polynomial-vector-field linear conjugacy verification."""
from fractions import Fraction

import pytest

from umsd.invariants import PolynomialVectorField
from umsd.system_equivalence import (
    SYSTEM_EQUIVALENT,
    SYSTEM_NOT_EQUIVALENT,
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
