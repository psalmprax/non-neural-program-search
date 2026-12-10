"""Independent exact Fourier-Motzkin oracle tests for STRUCT-006.

This intentionally does not reuse STRUCT-006 canonicalization or atom matching.
It checks equality of small rational polyhedra by bidirectional implication,
using exact Fourier-Motzkin elimination and strict complements for counterexamples.
"""
from fractions import Fraction

from umsd.constraint_preservation import (
    CONSTRAINT_DOMAIN_NOT_PRESERVED,
    CONSTRAINT_DOMAIN_PRESERVED,
    LinearConstraint,
    LinearConstraintSet,
    adjudicate_linear_constraint_preservation,
)
from umsd.invariants import PolynomialVectorField


# Each row represents a^T x <= b, or a^T x < b when strict is True.
Inequality = tuple[tuple[Fraction, ...], Fraction, bool]


def _zero_field(name):
    return PolynomialVectorField(variables=(name,), components=({},))


def _constraint(coefficients, relation, bound):
    return LinearConstraint(
        coefficients=tuple(coefficients),
        relation=relation,
        bound=bound,
    )


def _domain_rows(domain, matrix=None):
    """Convert a domain to rational <= rows, independently of production code."""
    rows = []
    n = len(domain.variables)
    for constraint in domain.constraints:
        coeff = tuple(Fraction(value) for value in constraint.coefficients)
        if matrix is not None:
            coeff = tuple(
                sum(coeff[i] * Fraction(matrix[i][j]) for i in range(n))
                for j in range(n)
            )
        bound = Fraction(constraint.bound)
        rows.append((coeff, bound, False))
        if constraint.relation == "EQ":
            rows.append((tuple(-value for value in coeff), -bound, False))
    return rows


def _prune_constant_rows(rows):
    kept = set()
    for coefficients, bound, strict in rows:
        if all(value == 0 for value in coefficients):
            if (strict and bound <= 0) or (not strict and bound < 0):
                return None
            # A true constant relation imposes no restriction.
            continue
        kept.add((tuple(coefficients), Fraction(bound), bool(strict)))
    return list(kept)


def _fourier_motzkin_feasible(rows, dimension, max_rows=20_000):
    """Exact feasibility for small systems of rational strict/non-strict rows."""
    current = _prune_constant_rows(rows)
    if current is None:
        return False

    for column in reversed(range(dimension)):
        positive, negative, zero = [], [], []
        for row in current:
            coefficient = row[0][column]
            if coefficient > 0:
                positive.append(row)
            elif coefficient < 0:
                negative.append(row)
            else:
                zero.append(row)

        projected = list(zero)
        for upper in positive:
            upper_coefficient = upper[0][column]
            for lower in negative:
                lower_coefficient = lower[0][column]
                # (-lower_coefficient)*upper + upper_coefficient*lower
                # eliminates this variable using only positive multipliers.
                multiplier_upper = -lower_coefficient
                multiplier_lower = upper_coefficient
                coefficients = tuple(
                    multiplier_upper * upper[0][j]
                    + multiplier_lower * lower[0][j]
                    for j in range(dimension)
                )
                bound = (
                    multiplier_upper * upper[1]
                    + multiplier_lower * lower[1]
                )
                strict = upper[2] or lower[2]
                projected.append((coefficients, bound, strict))

        if len(projected) > max_rows:
            raise AssertionError("independent test oracle exceeded its declared row budget")
        current = _prune_constant_rows(projected)
        if current is None:
            return False

    return True


def _subset(left_rows, right_rows, dimension):
    """Check left ⊆ right by testing each strict complement for feasibility."""
    for coefficients, bound, _strict in right_rows:
        complement = (
            tuple(-value for value in coefficients),
            -bound,
            True,
        )
        if _fourier_motzkin_feasible(
            [*left_rows, complement], dimension
        ):
            return False
    return True


def _polyhedra_equal(left_rows, right_rows, dimension):
    return _subset(left_rows, right_rows, dimension) and _subset(
        right_rows, left_rows, dimension
    )


def _compare(source_domain, target_domain, scale):
    source = _zero_field(source_domain.variables[0])
    target = _zero_field(target_domain.variables[0])
    transformation = ((Fraction(scale),),)
    production = adjudicate_linear_constraint_preservation(
        source,
        target,
        transformation,
        source_domain,
        target_domain,
    )
    transformed_source_rows = _domain_rows(source_domain, transformation)
    target_rows = _domain_rows(target_domain)
    oracle = _polyhedra_equal(transformed_source_rows, target_rows, 1)
    return production, oracle


def test_exact_oracle_confirms_preserved_scaled_halfspace():
    source_domain = LinearConstraintSet(
        ("x",), (_constraint((1,), "LE", 2),)
    )
    target_domain = LinearConstraintSet(
        ("y",), (_constraint((3,), "LE", 3),)
    )
    production, oracle = _compare(source_domain, target_domain, 2)
    assert oracle
    assert production.status == CONSTRAINT_DOMAIN_PRESERVED


def test_exact_oracle_confirms_sign_flip_domain_orientation():
    source_domain = LinearConstraintSet(
        ("x",), (_constraint((-1,), "LE", 0),)  # x >= 0
    )
    target_domain = LinearConstraintSet(
        ("y",), (_constraint((1,), "LE", 0),)  # y <= 0
    )
    production, oracle = _compare(source_domain, target_domain, -1)
    assert oracle
    assert production.status == CONSTRAINT_DOMAIN_PRESERVED


def test_exact_oracle_rejects_sign_flip_false_match():
    source_domain = LinearConstraintSet(
        ("x",), (_constraint((-1,), "LE", 0),)  # x >= 0
    )
    target_domain = LinearConstraintSet(
        ("y",), (_constraint((-1,), "LE", 0),)  # y >= 0, wrong side
    )
    production, oracle = _compare(source_domain, target_domain, -1)
    assert not oracle
    assert production.status == CONSTRAINT_DOMAIN_NOT_PRESERVED


def test_exact_oracle_handles_equalities_as_two_halfspaces():
    source_domain = LinearConstraintSet(
        ("x",), (_constraint((1,), "EQ", 2),)
    )
    target_domain = LinearConstraintSet(
        ("y",), (_constraint((-3,), "EQ", -3),)
    )
    production, oracle = _compare(source_domain, target_domain, 2)
    assert oracle
    assert production.status == CONSTRAINT_DOMAIN_PRESERVED


def test_oracle_exposes_documented_conservative_rejection_of_redundant_atom():
    source_domain = LinearConstraintSet(
        ("x",), (_constraint((1,), "LE", 1),)
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            _constraint((1,), "LE", 1),
            _constraint((1,), "LE", 2),  # redundant given y <= 1
        ),
    )
    production, oracle = _compare(source_domain, target_domain, 1)
    assert oracle  # the two polyhedra are exactly equal
    assert production.status == CONSTRAINT_DOMAIN_NOT_PRESERVED


def test_oracle_rejects_distinct_nonempty_intervals():
    source_domain = LinearConstraintSet(
        ("x",),
        (
            _constraint((1,), "LE", 1),
            _constraint((-1,), "LE", 1),
        ),
    )  # -1 <= x <= 1
    target_domain = LinearConstraintSet(
        ("y",),
        (
            _constraint((1,), "LE", 2),
            _constraint((-1,), "LE", 1),
        ),
    )  # -1 <= y <= 2
    production, oracle = _compare(source_domain, target_domain, 1)
    assert not oracle
    assert production.status == CONSTRAINT_DOMAIN_NOT_PRESERVED


def test_oracle_detects_equivalent_empty_domains_with_different_atoms():
    source_domain = LinearConstraintSet(
        ("x",),
        (
            _constraint((1,), "LE", 0),
            _constraint((-1,), "LE", -1),
        ),
    )  # x <= 0 and x >= 1: empty
    target_domain = LinearConstraintSet(
        ("y",),
        (
            _constraint((1,), "LE", 2),
            _constraint((-1,), "LE", -3),
        ),
    )  # y <= 2 and y >= 3: empty
    production, oracle = _compare(source_domain, target_domain, 1)
    assert oracle
    assert production.status == CONSTRAINT_DOMAIN_NOT_PRESERVED



def test_two_dimensional_oracle_proves_constraint_combination_redundancy():
    source = PolynomialVectorField(
        variables=("x", "y"),
        components=({}, {}),
    )
    target = PolynomialVectorField(
        variables=("u", "v"),
        components=({}, {}),
    )
    identity = ((Fraction(1), Fraction(0)), (Fraction(0), Fraction(1)))
    source_domain = LinearConstraintSet(
        ("x", "y"),
        (
            _constraint((-1, 0), "LE", 0),  # x >= 0
            _constraint((0, -1), "LE", 0),  # y >= 0
            _constraint((1, 1), "LE", 1),  # x + y <= 1
        ),
    )
    target_domain = LinearConstraintSet(
        ("u", "v"),
        (
            _constraint((-1, 0), "LE", 0),  # u >= 0
            _constraint((0, -1), "LE", 0),  # v >= 0
            _constraint((1, 1), "LE", 1),  # u + v <= 1
            _constraint((1, 0), "LE", 1),  # redundant: follows from v >= 0
            _constraint((0, 1), "LE", 1),  # redundant: follows from u >= 0
        ),
    )
    production = adjudicate_linear_constraint_preservation(
        source,
        target,
        identity,
        source_domain,
        target_domain,
    )
    oracle = _polyhedra_equal(
        _domain_rows(source_domain, identity),
        _domain_rows(target_domain),
        2,
    )
    assert oracle
    assert production.status == CONSTRAINT_DOMAIN_NOT_PRESERVED
