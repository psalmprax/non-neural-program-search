"""Deterministic independent cross-checks for STRUCT-009 polyhedral equivalence."""
from fractions import Fraction
from random import Random

from test_umsd_constraint_preservation_oracle import (
    _domain_rows as oracle_domain_rows,
    _polyhedra_equal as oracle_polyhedra_equal,
)
from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.farkas_preservation import FARKAS_DOMAIN_PRESERVED
from umsd.farkas_search import (
    FARKAS_PROPOSALS_FOUND,
    NO_FARKAS_CERTIFICATE_FOUND,
    search_farkas_domain_equivalence,
)
from umsd.invariants import PolynomialVectorField
from umsd.polyhedral_equivalence import (
    POLYHEDRA_EQUIVALENT,
    POLYHEDRA_NOT_EQUIVALENT,
    verify_polyhedral_equivalence,
)


IDENTITY_2 = ((1, 0), (0, 1))


def zero_field(*names):
    return PolynomialVectorField(
        variables=tuple(names),
        components=tuple({} for _ in names),
    )


def con(coefficients, relation, bound):
    return LinearConstraint(tuple(coefficients), relation, bound)


def _domain_satisfied(domain, point):
    values = dict(zip(domain.variables, point))
    for constraint in domain.constraints:
        lhs = sum(
            coefficient * values[name]
            for coefficient, name in zip(
                constraint.coefficients, domain.variables
            )
        )
        if constraint.relation == "LE" and lhs > constraint.bound:
            return False
        if constraint.relation == "EQ" and lhs != constraint.bound:
            return False
    return True


def test_seeded_rational_polyhedra_match_independent_oracle_and_farkas():
    """Random rational rows plus conic-combination redundancies must agree."""
    rng = Random(20261210)
    source = zero_field("x", "y")
    target = zero_field("u", "v")

    for _trial in range(12):
        base_rows = []
        while len(base_rows) < 3:
            coefficients = (rng.randint(-2, 2), rng.randint(-2, 2))
            if coefficients == (0, 0):
                continue
            bound = Fraction(rng.randint(0, 4), rng.choice((1, 2)))
            base_rows.append(con(coefficients, "LE", bound))

        # Each additional target row is an exact nonnegative combination
        # of source rows, so it cannot shrink the polyhedron.
        a, b, c = base_rows
        extra_one = con(
            tuple(a.coefficients[i] + b.coefficients[i] for i in range(2)),
            "LE",
            a.bound + b.bound,
        )
        extra_two = con(
            tuple(a.coefficients[i] + 2 * c.coefficients[i] for i in range(2)),
            "LE",
            a.bound + 2 * c.bound,
        )

        source_domain = LinearConstraintSet(("x", "y"), tuple(base_rows))
        target_domain = LinearConstraintSet(
            ("u", "v"), tuple(base_rows) + (extra_one, extra_two)
        )

        result = verify_polyhedral_equivalence(
            source,
            target,
            IDENTITY_2,
            source_domain,
            target_domain,
            max_generated_rows=20_000,
        )
        oracle_equal = oracle_polyhedra_equal(
            oracle_domain_rows(source_domain),
            oracle_domain_rows(target_domain),
            2,
        )
        assert oracle_equal
        assert result.status == POLYHEDRA_EQUIVALENT
        assert result.source_to_target_status == "INCLUDED"
        assert result.target_to_source_status == "INCLUDED"
        assert result.complete

        # The same nonempty domains must also admit bidirectional Farkas
        # proof objects. The origin is a common exact feasible point because
        # every generated bound is nonnegative.
        proposal = search_farkas_domain_equivalence(
            source,
            target,
            IDENTITY_2,
            source_domain,
            target_domain,
            common_feasible_point=(0, 0),
            max_candidate_subsets=250,
        )
        assert proposal.status == FARKAS_PROPOSALS_FOUND
        assert proposal.verification is not None
        assert proposal.verification.status == FARKAS_DOMAIN_PRESERVED
        assert proposal.candidate_subsets_total == 201
        assert proposal.complete


def test_tightened_bound_produces_strict_rational_counterexample_and_blocks_farkas_pass():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((-1,), "LE", 0),  # x >= 0
            con((1,), "LE", 1),   # x <= 1
        ),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((-1,), "LE", 0),  # y >= 0
            con((2,), "LE", 1),   # y <= 1/2: mutated tighter bound
        ),
    )

    result = verify_polyhedral_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
    )
    oracle_equal = oracle_polyhedra_equal(
        oracle_domain_rows(source_domain),
        oracle_domain_rows(target_domain),
        1,
    )
    assert not oracle_equal
    assert result.status == POLYHEDRA_NOT_EQUIVALENT

    # The complement of 2y <= 1 is 2y > 1. A boundary point y=1/2
    # must not be accepted as a counterexample.
    counterexample = result.source_to_target_counterexample
    assert counterexample is not None
    assert counterexample.point[0] > Fraction(1, 2)
    assert counterexample.point[0] <= 1
    assert counterexample.source_domain_satisfied
    assert not counterexample.target_domain_satisfied
    assert _domain_satisfied(source_domain, counterexample.point)
    assert not _domain_satisfied(target_domain, counterexample.point)

    proposal = search_farkas_domain_equivalence(
        source,
        target,
        ((1,),),
        source_domain,
        target_domain,
        common_feasible_point=(0,),
        max_candidate_subsets=100,
    )
    assert proposal.status == NO_FARKAS_CERTIFICATE_FOUND
    assert proposal.certificate is None
    assert not proposal.complete


def test_two_dimensional_counterexample_is_rechecked_against_both_original_domains():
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
            con((2, 1), "LE", Fraction(1, 2)),
        ),
    )

    result = verify_polyhedral_equivalence(
        source,
        target,
        IDENTITY_2,
        source_domain,
        target_domain,
    )
    assert result.status == POLYHEDRA_NOT_EQUIVALENT
    counterexample = result.source_to_target_counterexample
    assert counterexample is not None
    assert all(isinstance(value, Fraction) for value in counterexample.point)
    assert _domain_satisfied(source_domain, counterexample.point)
    assert not _domain_satisfied(target_domain, counterexample.point)
    assert (
        2 * counterexample.point[0] + counterexample.point[1]
        > Fraction(1, 2)
    )


def test_different_empty_domains_remain_equal_in_production_and_reference_oracles():
    source = zero_field("x")
    target = zero_field("y")
    source_domain = LinearConstraintSet(
        ("x",),
        (
            con((1,), "LE", 0),
            con((-1,), "LE", -1),
        ),
    )
    target_domain = LinearConstraintSet(
        ("y",),
        (
            con((1,), "LE", 2),
            con((-1,), "LE", -3),
        ),
    )

    result = verify_polyhedral_equivalence(
        source, target, ((1,),), source_domain, target_domain
    )
    oracle_equal = oracle_polyhedra_equal(
        oracle_domain_rows(source_domain),
        oracle_domain_rows(target_domain),
        1,
    )
    assert oracle_equal
    assert result.status == POLYHEDRA_EQUIVALENT
    assert result.source_to_target_status == "INCLUDED"
    assert result.target_to_source_status == "INCLUDED"
