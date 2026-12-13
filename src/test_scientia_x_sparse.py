from itertools import product
from math import prod
from random import Random

import pytest

from scientia_x import DiscoveryProblem, PolynomialDiscovery


X = ("var", "x")
ZERO = DiscoveryProblem("zero", ("x",), ({"x": 0},), (0,))


def test_cached_probe_and_early_proof_teach_a_composable_operation():
    search = PolynomialDiscovery()
    problem = DiscoveryProblem("sensor", ("x",), ({"x": 1},), (7,))
    target = ("mul", ("const", 7), ("mul", X, X))
    result = search.solve_sparse(problem, oracle=lambda r: 7*r["x"]**2,
                                 reference=target, max_queries=1)
    assert result.proof.status == "VERIFIED_EQUIVALENT"
    assert [o.point for o in result.observations] == [(2,)]
    assert result.evaluate({"x": 10**20}) == 7*10**40
    task = DiscoveryProblem("rate", ("v", "t"), ({"v": 3, "t": 2},), (126,))
    v = ("var", "v")
    rate = ("mul", ("var", "t"), ("mul", ("const", 7), ("mul", v, v)))
    assert search.solve(task, reference=rate, max_nodes=3).proof.status == "VERIFIED_EQUIVALENT"


def test_an_early_alias_is_refuted_and_the_higher_order_model_recovers():
    # The first two probes give exactly zero. The true answer is x² - 3x + 2.
    task = DiscoveryProblem("alias", ("x",), ({"x": 1}, {"x": 2}), (0, 0))
    target = ("mul", ("sub", X, ("const", 1)), ("sub", X, ("const", 2)))
    search = PolynomialDiscovery()

    def oracle(row):
        return (row["x"] - 1) * (row["x"] - 2)

    r = search.solve_sparse(task, oracle=oracle, max_terms=3, max_queries=4)
    assert r.status == "CONSISTENT" and r.evaluate({"x": -2}) == 12
    assert r.proof is None and not search.operations
    r = search.solve_sparse(task, oracle=oracle, max_terms=3, max_queries=4, reference=target)
    assert r.status == "VERIFIED_EQUIVALENT"
    assert r.observations[0].kind == "counterexample"
    assert r.observations[0].point == (0,) and r.observations[0].value == 2
    assert len(r.observations) == 5


def test_exact_recovery_in_high_dimension_without_a_reference():
    names = tuple(f"x{i}" for i in range(32))
    task = DiscoveryProblem("sparse", names, (dict.fromkeys(names, 0),), (-11,))

    def oracle(r):
        return 17*r["x31"]**19*r["x0"] - 29*r["x12"]**12 + r["x18"] - 11

    search = PolynomialDiscovery()
    result = search.solve_sparse(task, oracle=oracle, max_degree=20)
    assert result.status == "CONSISTENT" and not search.operations
    assert len(result.observations) == 8
    assert result.observations[-1].value > 2**53
    row = dict(zip(names, range(-19, 13)))
    assert result.evaluate(row) == oracle(row)


def test_random_signed_polynomials_on_independent_grid():
    rng = Random(1977)
    names = ("b", "a", "c")
    powers = list(product(range(3), repeat=3))
    for size in range(1, 7):
        for _ in range(5):
            terms = [(rng.choice((-7, -1, 2, 5)), p) for p in rng.sample(powers, size)]

            def oracle(row):
                return sum(c * prod(row[n]**e for n, e in zip(names, p)) for c, p in terms)

            seed = dict.fromkeys(names, 0)
            problem = DiscoveryProblem("signed", names, (seed,), (oracle(seed),))
            result = PolynomialDiscovery().solve_sparse(
                problem, oracle=oracle, max_terms=6, max_queries=12)
            assert result.status == "CONSISTENT"
            for point in product((-3, 0, 2), repeat=3):
                row = dict(zip(names, point))
                assert result.evaluate(row) == oracle(row)


def test_budgets_and_incomplete_evidence_never_certify():
    search = PolynomialDiscovery()
    r = search.solve_sparse(ZERO, oracle=lambda r: r["x"], max_queries=3)
    assert r.truncated and r.status == "QUERY_LIMIT" and r.program is None
    assert len(r.observations) == 3
    assert search.solve_sparse(ZERO, reference=X).status == "INSUFFICIENT_DATA"
    assert search.solve_sparse(ZERO, oracle=lambda r: r["x"]**4, max_degree=3).status == "NO_FIT"
    conflict = DiscoveryProblem("conflict", ("x",), ({"x": 1}, {"x": 1}), (0, 1))
    assert search.solve_sparse(conflict).status == "INCONSISTENT_DATA"
    assert not search.operations
    with pytest.raises(ValueError):
        r.evaluate({"x": 1})
    with pytest.raises(ValueError):
        search.solve_sparse(ZERO, oracle=lambda _: 1.0)
    for limits in ({"max_queries": -1}, {"max_terms": True}, {"max_degree": 65}):
        with pytest.raises(ValueError):
            search.solve_sparse(ZERO, **limits)


def test_off_path_evidence_and_unrecognized_prime_factors_are_checked():
    search = PolynomialDiscovery()
    bad = DiscoveryProblem("bad", ("x",), ({"x": 1}, {"x": 2}, {"x": 3}), (1, 2, 5))
    assert search.solve_sparse(bad, max_terms=1).status == "NO_FIT"
    unknown = DiscoveryProblem("unknown", ("x",), ({"x": 1}, {"x": 2}), (1, 3))
    assert search.solve_sparse(unknown, max_terms=1).status == "NO_FIT"
    zero = search.solve_sparse(ZERO, oracle=lambda _: 0, max_degree=0)
    assert zero.status == "CONSISTENT" and zero.evaluate({"x": 3}) == 0


def test_exact_execution_preserves_low_bits_through_cancellation():
    row = {"x": 100000001, "z": 8000000000000000}
    expected = row["x"]**2 - row["z"]
    task = DiscoveryProblem("cancellation", ("x", "z"), (row,), (expected,))
    target = ("sub", ("mul", X, X), ("var", "z"))
    verified = PolynomialDiscovery().solve(task, reference=target)
    assert verified.status == "VERIFIED_EQUIVALENT"
    assert verified.evaluate(task.train_x[0]) == expected
