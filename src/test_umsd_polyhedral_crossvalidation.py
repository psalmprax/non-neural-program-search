"""Historical mixed-domain differential fixtures, checked against current exact Z3 LRA."""
from fractions import Fraction
import random

from z3 import Not, Real, Solver, sat, unsat

from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.farkas_preservation import (
    FARKAS_DOMAIN_PRESERVED,
    FarkasDomainEquivalenceCertificate,
    FarkasImplicationCertificate,
    FarkasInclusionCertificate,
    verify_farkas_domain_equivalence,
)
from umsd.invariants import PolynomialVectorField
from umsd.polyhedral_equivalence import (
    POLYHEDRA_EQUIVALENT,
    POLYHEDRA_NOT_EQUIVALENT,
    verify_polyhedral_equivalence,
)
from test_umsd_constraint_preservation_oracle import (
    _domain_rows as independent_domain_rows,
    _rows_formula,
)


def independent_polyhedra_equal(left_rows, right_rows, dimension):
    """Treat an unknown reference-oracle decision as a test failure, not inequality."""
    coordinates = [Real(f"_historical_crossvalidation_{i}") for i in range(dimension)]
    left, right = (_rows_formula(rows, coordinates) for rows in (left_rows, right_rows))
    decisions = []
    for source, target in ((left, right), (right, left)):
        solver = Solver()
        solver.add(source, Not(target))
        decision = solver.check()
        assert decision in (sat, unsat), solver.reason_unknown()
        decisions.append(decision)
    return all(decision == unsat for decision in decisions)


def zero_field(*names):
    return PolynomialVectorField(
        variables=tuple(names),
        components=tuple({} for _ in names),
    )


def con(coefficients, relation, bound):
    return LinearConstraint(tuple(coefficients), relation, bound)


def _satisfies(domain, point):
    for constraint in domain.constraints:
        value = sum(
            coefficient * coordinate
            for coefficient, coordinate in zip(constraint.coefficients, point)
        )
        if constraint.relation == "LE" and value > constraint.bound:
            return False
        if constraint.relation == "EQ" and value != constraint.bound:
            return False
    return True


def _random_domain(variables, rng):
    dimension = len(variables)
    constraints = []
    for _ in range(rng.randint(1, 4)):
        coefficients = tuple(rng.randint(-2, 2) for _ in range(dimension))
        if not any(coefficients):
            coefficients = (1,) + (0,) * (dimension - 1)
        relation = rng.choice(("LE", "LE", "EQ"))
        bound = rng.randint(-2, 3)
        constraints.append(con(coefficients, relation, bound))
    return LinearConstraintSet(tuple(variables), tuple(constraints))


def test_deterministic_rational_polyhedra_match_independent_z3_oracle():
    """Compare production Fourier–Motzkin to exact Z3 LRA on 40 fixed mixed-domain pairs."""
    rng = random.Random(20261210)
    for case_index in range(40):
        dimension = 1 + (case_index % 3)
        source_names = tuple(f"x{i}" for i in range(dimension))
        target_names = tuple(f"y{i}" for i in range(dimension))
        source_field = zero_field(*source_names)
        target_field = zero_field(*target_names)
        source_domain = _random_domain(source_names, rng)
        target_domain = _random_domain(target_names, rng)

        oracle_source = independent_domain_rows(source_domain)
        oracle_target = independent_domain_rows(target_domain)
        oracle_equal = independent_polyhedra_equal(
            oracle_source, oracle_target, dimension
        )

        result = verify_polyhedral_equivalence(
            source_field,
            target_field,
            tuple(
                tuple(Fraction(int(row == column)) for column in range(dimension))
                for row in range(dimension)
            ),
            source_domain,
            target_domain,
            max_generated_rows=100_000,
        )
        if oracle_equal:
            assert result.status == POLYHEDRA_EQUIVALENT, (
                case_index,
                source_domain,
                target_domain,
                result,
            )
            assert result.source_to_target_status == "INCLUDED"
            assert result.target_to_source_status == "INCLUDED"
        else:
            assert result.status == POLYHEDRA_NOT_EQUIVALENT, (
                case_index,
                source_domain,
                target_domain,
                result,
            )
            witnesses = (
                result.source_to_target_counterexample,
                result.target_to_source_counterexample,
            )
            counterexamples = [item for item in witnesses if item is not None]
            assert counterexamples
            for counterexample in counterexamples:
                assert all(isinstance(value, Fraction) for value in counterexample.point)
                assert counterexample.source_domain_satisfied == _satisfies(
                    source_domain, counterexample.point
                )
                assert counterexample.target_domain_satisfied == _satisfies(
                    target_domain, counterexample.point
                )
                coefficients, bound = counterexample.violated_row
                assert sum(
                    coefficient * coordinate
                    for coefficient, coordinate in zip(coefficients, counterexample.point)
                ) > bound


def test_fme_and_farkas_verifiers_agree_on_redundant_triangle():
    source_field = zero_field("x", "y")
    target_field = zero_field("u", "v")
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
            con((1, 0), "LE", 1),
            con((0, 1), "LE", 1),
        ),
    )

    forward = FarkasInclusionCertificate(
        (
            FarkasImplicationCertificate((1, 0, 0)),
            FarkasImplicationCertificate((0, 1, 0)),
            FarkasImplicationCertificate((0, 0, 1)),
            FarkasImplicationCertificate((0, 1, 1)),
            FarkasImplicationCertificate((1, 0, 1)),
        )
    )
    reverse = FarkasInclusionCertificate(
        (
            FarkasImplicationCertificate((1, 0, 0, 0, 0)),
            FarkasImplicationCertificate((0, 1, 0, 0, 0)),
            FarkasImplicationCertificate((0, 0, 1, 0, 0)),
        )
    )
    certificate = FarkasDomainEquivalenceCertificate(
        source_to_target=forward,
        target_to_source=reverse,
        common_feasible_point=(0, 0),
    )

    farkas = verify_farkas_domain_equivalence(
        source_field,
        target_field,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
        certificate,
    )
    fourier_motzkin = verify_polyhedral_equivalence(
        source_field,
        target_field,
        ((1, 0), (0, 1)),
        source_domain,
        target_domain,
    )

    assert farkas.status == FARKAS_DOMAIN_PRESERVED
    assert fourier_motzkin.status == POLYHEDRA_EQUIVALENT


def test_fme_counterexample_matches_independent_z3_oracle_for_a_mutated_domain():
    source_field = zero_field("x")
    target_field = zero_field("y")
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
            con((1,), "LE", Fraction(1, 2)),
            con((-1,), "LE", 1),
        ),
    )
    oracle_equal = independent_polyhedra_equal(
        independent_domain_rows(source_domain),
        independent_domain_rows(target_domain),
        1,
    )
    result = verify_polyhedral_equivalence(
        source_field,
        target_field,
        ((1,),),
        source_domain,
        target_domain,
    )
    assert not oracle_equal
    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    counterexample = result.source_to_target_counterexample
    assert counterexample is not None
    assert counterexample.point[0] > Fraction(1, 2)
    assert counterexample.point[0] <= 1
