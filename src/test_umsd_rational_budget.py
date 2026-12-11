"""Tests for shared exact-rational coefficient and arithmetic budgets."""
from fractions import Fraction

import pytest

from umsd.rational_budget import (
    ArithmeticOperationBudgetExceeded,
    CoefficientBitBudgetExceeded,
    ExactRationalBudget,
)


def test_rational_budget_tracks_maximum_numerator_and_denominator_bits():
    budget = ExactRationalBudget(max_coefficient_bits=8)
    assert budget.check(Fraction(127, 3)) == Fraction(127, 3)
    assert budget.largest_coefficient_bits == 7
    with pytest.raises(CoefficientBitBudgetExceeded):
        budget.check(Fraction(1, 257))
    assert budget.largest_coefficient_bits == 9


def test_rational_budget_checks_intermediate_products_not_only_inputs():
    budget = ExactRationalBudget(
        max_coefficient_bits=8,
        max_arithmetic_operations=10,
    )
    with pytest.raises(CoefficientBitBudgetExceeded):
        budget.multiply(127, 127)
    assert budget.arithmetic_operations == 1
    assert budget.largest_coefficient_bits == 14


def test_rational_budget_counts_each_exact_arithmetic_operation():
    budget = ExactRationalBudget(
        max_coefficient_bits=64,
        max_arithmetic_operations=4,
    )
    assert budget.add(Fraction(1, 3), Fraction(1, 6)) == Fraction(1, 2)
    assert budget.subtract(3, 1) == 2
    assert budget.multiply(2, 5) == 10
    assert budget.divide(10, 2) == 5
    with pytest.raises(ArithmeticOperationBudgetExceeded):
        budget.negate(5)
    assert budget.arithmetic_operations == 5


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_coefficient_bits": 0},
        {"max_coefficient_bits": True},
        {"max_arithmetic_operations": 0},
        {"max_arithmetic_operations": True},
    ],
)
def test_rational_budget_rejects_invalid_limits(kwargs):
    with pytest.raises(ValueError):
        ExactRationalBudget(**kwargs)


def test_rational_budget_rejects_inexact_and_boolean_values():
    budget = ExactRationalBudget()
    with pytest.raises(TypeError, match="only integers or Fractions"):
        budget.check(0.5)
    with pytest.raises(TypeError, match="only integers or Fractions"):
        budget.check(True)



def test_rational_budget_checks_all_row_coefficients_and_bound():
    budget = ExactRationalBudget(max_coefficient_bits=8)
    budget.check_row(((1, Fraction(127, 3)), Fraction(1, 5), False))
    assert budget.largest_coefficient_bits == 7

    with pytest.raises(CoefficientBitBudgetExceeded):
        budget.check_row(((1, 2), 257, True))
    assert budget.largest_coefficient_bits == 9
