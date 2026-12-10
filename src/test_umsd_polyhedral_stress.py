"""Adversarial coefficient-growth and independent witness checks for STRUCT-009."""
from fractions import Fraction

from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.invariants import PolynomialVectorField
from umsd.polyhedral_equivalence import (
    POLYHEDRA_EQUIVALENT,
    POLYHEDRA_NOT_EQUIVALENT,
    UNRESOLVED_ELIMINATION_BUDGET,
    verify_polyhedral_equivalence,
)


def zero_field(*names):
    return PolynomialVectorField(
        variables=tuple(names),
        components=tuple({} for _ in names),
    )


def con(coefficients, relation, bound):
    return LinearConstraint(tuple(coefficients), relation, bound)


def independently_satisfies(domain, field_variable_order, point):
    """Check original LE/EQ atoms directly; do not use UMSD row helpers."""
    values = {
        name: Fraction(value)
        for name, value in zip(field_variable_order, point)
    }
    for atom in domain.constraints:
        lhs = sum(
            Fraction(coefficient) * values[name]
            for coefficient, name in zip(atom.coefficients, domain.variables)
        )
        bound = Fraction(atom.bound)
        if atom.relation == "LE" and lhs > bound:
            return False
        if atom.relation == "EQ" and lhs != bound:
            return False
    return True


def mapped_source_state(matrix, target_state):
    """Compute x=A*y independently from the returned target-coordinate state."""
    return tuple(
        sum(Fraction(matrix[i][j]) * Fraction(target_state[j])
            for j in range(len(target_state)))
        for i in range(len(matrix))
    )


def _high_growth_domains():
    magnitude = 2**192 + 12345
    bound = 100 * magnitude + 7
    rows = (
        con((magnitude, magnitude + 1), "LE", bound),
        con((2 * magnitude + 3, -(magnitude + 2)), "LE", bound),
        con((-(magnitude + 3), 2 * magnitude + 5), "LE", bound),
        con((-(2 * magnitude + 7), -(magnitude + 11)), "LE", bound),
        con((3 * magnitude + 13, 2 * magnitude + 17), "LE", bound + 1),
        con((4 * magnitude + 19, -(3 * magnitude + 23)), "LE", bound + 1),
        con((-(3 * magnitude + 29), 4 * magnitude + 31), "LE", bound + 1),
        con((-(5 * magnitude + 37), -(2 * magnitude + 41)), "LE", bound + 1),
    )
    return (
        LinearConstraintSet(("x", "y"), rows),
        LinearConstraintSet(("u", "v"), rows),
    )


def test_large_integer_coefficients_and_fourier_motzkin_growth_remain_exact():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    source_domain, target_domain = _high_growth_domains()

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        max_generated_rows=10_000,
    )

    assert result.status == POLYHEDRA_EQUIVALENT
    assert result.complete
    assert result.generated_rows > 0
    assert result.generated_rows <= 10_000
    assert all(
        isinstance(value, Fraction)
        for row, bound in result.transformed_source_rows
        for value in (*row, bound)
    )
    assert all(
        abs(value.numerator).bit_length() > 128
        for row, bound in result.transformed_source_rows
        for value in (*row, bound)
        if value
    )


def test_adversarial_row_growth_abstains_before_pair_product_explosion():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    source_domain, target_domain = _high_growth_domains()

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        max_generated_rows=20,
    )

    assert result.status == UNRESOLVED_ELIMINATION_BUDGET
    assert not result.complete
    assert result.source_to_target_status == "UNRESOLVED"
    assert result.target_to_source_status == "UNRESOLVED"
    assert result.generated_rows <= 20
    assert result.source_to_target_counterexample is None
    assert result.target_to_source_counterexample is None


def test_independent_checker_revalidates_counterexample_after_nontrivial_map_and_reordered_variables():
    source = zero_field("x", "y")
    target = zero_field("u", "v")
    matrix = ((2, 1), (1, 1))  # x=2u+v, y=u+v

    source_domain = LinearConstraintSet(
        ("y", "x"),
        (
            con((0, -1), "LE", 0),  # x >= 0
            con((-1, 0), "LE", 0),  # y >= 0
            con((1, 1), "LE", 4),   # x+y <= 4
        ),
    )
    target_domain = LinearConstraintSet(
        ("v", "u"),
        (
            con((-1, -2), "LE", 0),  # x >= 0 after x=2u+v
            con((-1, -1), "LE", 0),  # y >= 0 after y=u+v
            con((2, 3), "LE", 4),    # x+y <= 4
            con((1, 2), "LE", 1),    # x <= 1: strictly tighter target
        ),
    )

    result = verify_polyhedral_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
    )

    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    witness = result.source_to_target_counterexample
    assert witness is not None
    assert witness.direction == "TRANSFORMED_SOURCE_NOT_SUBSET_OF_TARGET"
    assert witness.violated_row_index == 3
    assert all(isinstance(value, Fraction) for value in witness.point)

    source_state = mapped_source_state(matrix, witness.point)
    assert independently_satisfies(source_domain, ("x", "y"), source_state)
    assert not independently_satisfies(target_domain, ("u", "v"), witness.point)
    assert witness.source_domain_satisfied
    assert not witness.target_domain_satisfied

    violated_atom = target_domain.constraints[witness.violated_row_index]
    target_values = dict(zip(("u", "v"), witness.point))
    violated_lhs = sum(
        Fraction(coefficient) * target_values[name]
        for coefficient, name in zip(
            violated_atom.coefficients, target_domain.variables
        )
    )
    assert violated_lhs > Fraction(violated_atom.bound)


def test_huge_denominator_mutation_returns_exact_strict_counterexample():
    source = zero_field("x")
    target = zero_field("y")
    maximum = 2**180 + 17
    denominator = 2**113 + 9

    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((-1,), "LE", 0),
            con((1,), "LE", maximum),
        ),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((-1,), "LE", 0),
            con((denominator,), "LE", denominator * maximum - 1),
        ),
    )

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
    )

    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    witness = result.source_to_target_counterexample
    assert witness is not None
    value = witness.point[0]
    assert isinstance(value, Fraction)
    assert value > Fraction(denominator * maximum - 1, denominator)
    assert value <= maximum
    assert independently_satisfies(source_domain, ("x",), (value,))
    assert not independently_satisfies(target_domain, ("y",), (value,))
