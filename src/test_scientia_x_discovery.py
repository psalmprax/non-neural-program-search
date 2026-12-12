import pytest

from scientia_x import DiscoveryProblem, PolynomialDiscovery
from scientia_x.proposers import evaluate_expression


X = ("var", "x")
ONE = ("const", 1)
SQUARE = ("mul", X, X)
BINARY = DiscoveryProblem("binary", ("x",), ({"x": 0}, {"x": 1}), (0, 1))


@pytest.mark.parametrize("pool", [None, ({"x": 1}, {"x": 2}, {"x": 0})])
def test_one_query_distinguishes_square_from_identity(pool):
    search = PolynomialDiscovery()
    initial = search.solve(BINARY, max_nodes=3)
    assert initial.status == "AMBIGUOUS"
    assert initial.remaining == 2 and initial.equivalent_pruned > 0
    calls = []

    def measure(row):
        calls.append(row)
        return row["x"]**2

    result = search.solve(BINARY, oracle=measure, experiments=pool, max_nodes=3)
    assert calls == [{"x": 2}]
    assert result.observations[0].eliminated == 1
    assert result.status == "CONSISTENT" and result.program == SQUARE
    assert result.proof is None and not search.operations


def test_uninformative_experiments_cost_no_queries():
    result = PolynomialDiscovery().solve(
        BINARY, experiments=BINARY.train_x, oracle=lambda _: pytest.fail("redundant query"))
    assert result.status == "AMBIGUOUS" and not result.observations


def test_counterexample_refines_wrong_first_fit():
    search = PolynomialDiscovery()
    limited = search.solve(BINARY, reference=SQUARE, max_counterexamples=0)
    assert limited.status == "COUNTEREXAMPLE_LIMIT" and not search.operations
    solved = search.solve(BINARY, reference=SQUARE, max_nodes=3)
    assert solved.proof.status == "VERIFIED_EQUIVALENT"
    witness, = solved.observations
    assert (witness.kind, witness.point, witness.value) == ("counterexample", (2,), 4)
    assert witness.eliminated == 1 and solved.program == SQUARE


def test_mixed_term_requires_joint_witness():
    problem = DiscoveryProblem("area", ("w", "h"), ({"w": 0, "h": 0},), (0,))
    area = ("mul", ("var", "w"), ("var", "h"))
    result = PolynomialDiscovery().solve(problem, reference=area, max_nodes=3)
    assert result.status == "VERIFIED_EQUIVALENT"
    assert all(o.eliminated and o.value == o.point[0]*o.point[1] for o in result.observations)
    assert any(all(o.point) for o in result.observations)


def test_invented_calibration_operation_transfers_to_weighted_cost():
    search = PolynomialDiscovery()
    calibration = DiscoveryProblem("sensor", ("x",), ({"x": 2}, {"x": -2}), (5, 5))
    source = search.solve(calibration, reference=("add", SQUARE, ONE))
    assert source.status == "VERIFIED_EQUIVALENT" and len(search.operations) == 1

    task = DiscoveryProblem("cost", ("price", "load"), ({"price": 3, "load": 2},), (15,))
    load = ("var", "load")
    target = ("mul", ("var", "price"), ("add", ONE, ("mul", load, load)))
    assert PolynomialDiscovery().solve(task, max_nodes=3).status == "NO_FIT"
    result = search.solve(task, reference=target, max_nodes=3)
    assert result.proof.status == "VERIFIED_EQUIVALENT"
    assert evaluate_expression(result.program, {"price": 7, "load": -4}) == 119


def test_limits_and_unsupported_references_never_teach():
    search = PolynomialDiscovery()
    assert search.solve(BINARY, reference=("div", ONE, X)).status == "UNRESOLVED"
    result = search.solve(BINARY, budget=1, reference=SQUARE)
    assert result.truncated and result.attempts == 1 and result.status == "BUDGET_EXHAUSTED"
    assert not search.operations
    with pytest.raises(ValueError):
        search.solve(BINARY, max_queries=-1)
    with pytest.raises(ValueError):
        search.solve(BINARY, oracle=lambda _: 2.5)
