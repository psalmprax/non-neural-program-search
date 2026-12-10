"""Exact structural-discovery tests spanning independent scientific domains."""
from fractions import Fraction

import pytest

from umsd import (
    FOUND,
    NO_INVARIANT_IN_BOUNDED_ANSATZ,
    UNRESOLVED_BUDGET,
    PolynomialVectorField,
    UMSDInputError,
    discover_polynomial_invariants,
    verify_polynomial_invariant,
)


def test_chemical_conversion_discovers_total_concentration_invariant():
    # A --k--> B; dA/dt=-kA, dB/dt=+kA. The conserved quantity is A+B.
    field = PolynomialVectorField(
        variables=("A", "B"),
        components=({(1, 0): -3}, {(1, 0): 3}),
    )
    result = discover_polynomial_invariants(field, max_degree=1)
    assert result.status == FOUND
    assert result.complete is True
    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert candidate.as_dict() == {(1, 0): Fraction(1), (0, 1): Fraction(1)}
    assert candidate.to_expression(field.variables) == "1*A + 1*B"
    assert verify_polynomial_invariant(field, candidate)


def test_harmonic_oscillator_discovers_quadratic_energy_invariant():
    # x'=v, v'=-4x. One invariant is 4*x^2 + v^2 (up to scale).
    field = PolynomialVectorField(
        variables=("x", "v"),
        components=({(0, 1): 1}, {(1, 0): -4}),
    )
    result = discover_polynomial_invariants(field, max_degree=2)
    assert result.status == FOUND
    assert len(result.candidates) == 1
    terms = result.candidates[0].as_dict()
    assert set(terms) == {(2, 0), (0, 2)}
    assert terms[(2, 0)] / terms[(0, 2)] == 4
    assert verify_polynomial_invariant(field, result.candidates[0])


def test_dissipative_rc_decay_has_no_nonconstant_polynomial_invariant_through_degree_two():
    # V'=-3V. The result is deliberately scoped to polynomial degree <= 2.
    field = PolynomialVectorField(
        variables=("V",),
        components=({(1,): -3},),
    )
    result = discover_polynomial_invariants(field, max_degree=2)
    assert result.status == NO_INVARIANT_IN_BOUNDED_ANSATZ
    assert result.complete is True
    assert result.candidates == ()
    assert "degree 1..2" in result.scope


def test_logistic_population_model_has_no_nonconstant_polynomial_first_integral_through_degree_two():
    # N'=2N - N^2/5, which is not an autonomous conservative flow.
    field = PolynomialVectorField(
        variables=("N",),
        components=({(1,): 2, (2,): Fraction(-1, 5)},),
    )
    result = discover_polynomial_invariants(field, max_degree=2)
    assert result.status == NO_INVARIANT_IN_BOUNDED_ANSATZ
    assert result.complete is True


def test_independent_checker_rejects_a_perturbed_candidate():
    field = PolynomialVectorField(
        variables=("A", "B"),
        components=({(1, 0): -1}, {(1, 0): 1}),
    )
    good = discover_polynomial_invariants(field, max_degree=1).candidates[0]
    assert verify_polynomial_invariant(field, good)
    assert not verify_polynomial_invariant(field, {(1, 0): 1, (0, 1): 2})


def test_floating_point_coefficients_are_rejected_instead_of_promoted_to_exact_proofs():
    with pytest.raises(UMSDInputError, match="exact integers or fractions"):
        PolynomialVectorField(variables=("x",), components=({(1,): -0.5},))


def test_monomial_budget_exhaustion_is_unresolved_not_a_negative_result():
    field = PolynomialVectorField(
        variables=("x", "y", "z", "w"),
        components=({}, {}, {}, {}),
    )
    result = discover_polynomial_invariants(field, max_degree=4, max_monomials=20)
    assert result.status == UNRESOLVED_BUDGET
    assert result.complete is False
    assert result.candidates == ()


def test_malformed_vector_fields_and_budgets_are_rejected():
    with pytest.raises(UMSDInputError, match="one polynomial component"):
        PolynomialVectorField(variables=("x", "y"), components=({(1, 0): 1},))
    with pytest.raises(UMSDInputError, match="unique"):
        PolynomialVectorField(variables=("x", "x"), components=({}, {}))
    field = PolynomialVectorField(variables=("x",), components=({(1,): -1},))
    with pytest.raises(UMSDInputError, match="max_degree"):
        discover_polynomial_invariants(field, max_degree=0)


def test_degree_one_basis_scales_with_dimension_not_cartesian_product_size():
    # Sixty state variables with a linear field should require exactly sixty
    # monomials at degree one; basis generation must not enumerate 2**60 tuples.
    dimension = 60
    variables = tuple(f"x{i}" for i in range(dimension))
    components = []
    for index in range(dimension):
        powers = [0] * dimension
        powers[index] = 1
        components.append({tuple(powers): -1})
    field = PolynomialVectorField(variables=variables, components=tuple(components))
    result = discover_polynomial_invariants(
        field, max_degree=1, max_monomials=dimension, max_equations=dimension
    )
    assert result.status == NO_INVARIANT_IN_BOUNDED_ANSATZ
    assert result.monomial_count == dimension
    assert result.complete is True


def test_equation_budget_exhaustion_is_unresolved():
    field = PolynomialVectorField(
        variables=("x",),
        components=({(3,): 1},),
    )
    result = discover_polynomial_invariants(
        field, max_degree=2, max_monomials=2, max_equations=1
    )
    assert result.status == UNRESOLVED_BUDGET
    assert result.complete is False
    assert result.equation_count == 2


def test_predator_prey_logarithmic_first_integral_is_outside_polynomial_search_scope():
    # This Lotka-Volterra system has a logarithmic first integral, not a
    # polynomial one. A bounded polynomial search must state only that its
    # own ansatz was exhausted.
    field = PolynomialVectorField(
        variables=("prey", "predator"),
        components=(
            {(1, 0): 1, (1, 1): -1},
            {(0, 1): -1, (1, 1): 1},
        ),
    )
    result = discover_polynomial_invariants(field, max_degree=2)
    assert result.status == NO_INVARIANT_IN_BOUNDED_ANSATZ
    assert result.complete is True
    assert "degree 1..2" in result.scope
