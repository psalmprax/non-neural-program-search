"""Exact symbolic PDE grammar tests; no numerical solver or model weights required."""
from fractions import Fraction

import pytest

from umsd import DifferentialPolynomial as DP
from umsd import PDEInputError, PDESystem, partial, scalar_field


def test_advection_diffusion_operator_is_represented_exactly():
    variables = ("t", "x")
    residual = (
        partial("u", variables, "t")
        + 2 * partial("u", variables, "x")
        - 3 * partial("u", variables, "x", "x")
    )
    system = PDESystem(
        variables, ("u",), (residual,), time_variable="t",
        label="constant-coefficient-advection-diffusion",
    )
    assert system.equations[0] == residual
    assert residual.max_derivative_order() == 2
    assert system.digest == PDESystem(
        variables, ("u",), (residual,), time_variable="t",
        label="constant-coefficient-advection-diffusion",
    ).digest


def test_reaction_diffusion_logistic_reaction_is_polynomial_in_the_field():
    variables = ("t", "x")
    u = scalar_field("u", variables)
    residual = (
        partial("u", variables, "t")
        - Fraction(1, 2) * partial("u", variables, "x", "x")
        - Fraction(3, 4) * u * (1 - u)
    )
    system = PDESystem(
        variables, ("u",), (residual,), time_variable="t",
        label="logistic-reaction-diffusion",
    )
    assert residual.max_derivative_order() == 2
    assert len(residual.terms) == 4
    assert system.to_payload()["schema"] == "umsd.pde-system.v1"


def test_gray_scott_two_field_reaction_diffusion_system_is_well_typed():
    variables = ("t", "x", "y")
    u = scalar_field("u", variables)
    v = scalar_field("v", variables)
    lap_u = partial("u", variables, "x", "x") + partial("u", variables, "y", "y")
    lap_v = partial("v", variables, "x", "x") + partial("v", variables, "y", "y")
    feed, kill, du, dv = Fraction(1, 20), Fraction(1, 10), Fraction(1, 2), Fraction(1, 4)
    reaction = u * v * v
    eq_u = partial("u", variables, "t") - du * lap_u + reaction - feed * (1 - u)
    eq_v = partial("v", variables, "t") - dv * lap_v - reaction + (feed + kill) * v
    system = PDESystem(variables, ("u", "v"), (eq_u, eq_v), time_variable="t", label="gray-scott")
    assert len(system.equations) == 2
    assert {field for equation in system.equations for field, _ in equation.jet_variables} == {"u", "v"}
    assert all(eq.max_derivative_order() == 2 for eq in system.equations)


def test_total_derivative_applies_product_rule_and_commuting_partials():
    variables = ("t", "x", "y")
    u = scalar_field("u", variables)
    v = scalar_field("v", variables)
    product = u * v
    dx = product.differentiate("x", variables)
    expected = partial("u", variables, "x") * v + u * partial("v", variables, "x")
    assert dx == expected
    dxy = dx.differentiate("y", variables)
    dyx = product.differentiate("y", variables).differentiate("x", variables)
    assert dxy == dyx


def test_total_derivative_commutes_with_constant_coefficient_advection_diffusion_operator():
    variables = ("t", "x", "y")
    operator_u = (
        partial("u", variables, "t")
        + 2 * partial("u", variables, "x")
        - partial("u", variables, "y", "y")
    )
    derivative_of_operator = operator_u.differentiate("x", variables)
    operator_of_derivative = (
        partial("u", variables, "t", "x")
        + 2 * partial("u", variables, "x", "x")
        - partial("u", variables, "y", "y", "x")
    )
    assert derivative_of_operator == operator_of_derivative


def test_equation_identity_uses_exact_rational_normal_form():
    variables = ("t", "x")
    u = scalar_field("u", variables)
    lhs = (
        Fraction(1, 2) * partial("u", variables, "x")
        + Fraction(1, 2) * partial("u", variables, "x")
    )
    rhs = partial("u", variables, "x")
    system = PDESystem(variables, ("u",), (partial("u", variables, "t"),), time_variable="t")
    assert system.verify_equation_identity(lhs, rhs)
    assert not system.verify_equation_identity(lhs, u)


def test_pde_schema_rejects_unknown_fields_and_wrong_derivative_dimension():
    with pytest.raises(PDEInputError, match="undeclared field"):
        PDESystem(("t", "x"), ("u",), (partial("v", ("t", "x"), "t"),), time_variable="t")
    with pytest.raises(PDEInputError, match="wrong derivative dimension"):
        bad = DP.derivative("u", (0, 1, 0))
        PDESystem(("t", "x"), ("u",), (bad,), time_variable="t")


def test_exact_coefficients_only_and_zero_polynomials_normalise():
    with pytest.raises(PDEInputError, match="exact integers or fractions"):
        DP.from_terms({(("u", (0, 0)),): 0.25})
    a = partial("u", ("t", "x"), "x")
    assert (a - a).is_zero


def test_zero_equation_system_and_ambiguous_time_variable_are_rejected():
    with pytest.raises(PDEInputError, match="one or more"):
        PDESystem(("t", "x"), ("u",), (), time_variable="t")
    with pytest.raises(PDEInputError, match="time_variable"):
        PDESystem(("t", "x"), ("u",), (partial("u", ("t", "x"), "t"),), time_variable="z")


def test_two_dimensional_advection_diffusion_operator_matches_hym092_equation_shape():
    variables = ("t", "x", "y")
    bx, by, diffusivity = Fraction(2, 3), Fraction(-1, 5), Fraction(7, 4)
    residual = (
        partial("u", variables, "t")
        + bx * partial("u", variables, "x")
        + by * partial("u", variables, "y")
        - diffusivity * (partial("u", variables, "x", "x") + partial("u", variables, "y", "y"))
    )
    system = PDESystem(variables, ("u",), (residual,), time_variable="t", label="2d-advection-diffusion")
    assert system.equations[0] == residual
    assert system.equations[0].max_derivative_order() == 2
    assert {field for field, _ in system.equations[0].jet_variables} == {"u"}


def test_system_declarations_reject_bare_strings_instead_of_splitting_characters():
    expression = partial("u", ("t", "x"), "t")
    with pytest.raises(PDEInputError, match="sequence of names"):
        PDESystem("tx", ("u",), (expression,))
    with pytest.raises(PDEInputError, match="sequence of names"):
        PDESystem(("t", "x"), "u", (expression,))
    with pytest.raises(PDEInputError, match="sequence, even for a single equation"):
        PDESystem(("t", "x"), ("u",), expression)


def test_leibniz_rule_counts_repeated_identical_factors_with_multiplicity():
    variables = ("t", "x")
    u = scalar_field("u", variables)
    ux = partial("u", variables, "x")
    assert (u * u).differentiate("x", variables) == 2 * u * ux


def test_identity_checker_rejects_jets_outside_the_pde_system_schema():
    variables = ("t", "x")
    system = PDESystem(variables, ("u",), (partial("u", variables, "t"),), time_variable="t")
    with pytest.raises(PDEInputError, match="undeclared field"):
        system.verify_equation_identity(partial("v", variables, "x"), partial("v", variables, "x"))
    with pytest.raises(PDEInputError, match="wrong derivative dimension"):
        system.verify_equation_identity(DP.derivative("u", (0, 1, 0)), DP.derivative("u", (0, 1, 0)))
