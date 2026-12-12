import math

import pytest

from scientia_x import DiscoveryBudget, DiscoveryPortfolio, DiscoveryProblem, ProbePolicy
from scientia_x import portfolio


def task(xs, f):
    return DiscoveryProblem("f", ("x",), tuple({"x": x} for x in xs), tuple(map(f, xs)))


def cubic(x):
    return 7*x**3 - 13


SEED = task([0], cubic)
TEST = task([-7, -4, 7], cubic)


def test_declared_cost_and_cached_rows_change_acquisition_decision():
    # One cached point leaves three probes. Expected avoided failure costs 50.
    cached = task([1], cubic)
    budget = DiscoveryBudget(max_terms=2, max_queries=3)
    calls = []

    def measure(row):
        calls.append(row["x"])
        return cubic(row["x"])

    def run(price):
        return DiscoveryPortfolio().solve(
            cached, TEST, oracle=measure, budget=budget, policy=ProbePolicy(price, 100, 1, 1))

    assert run(17).status == "DECLINED_COST"
    assert not calls
    result = run(16)
    assert result.status == "VALIDATED" and result.strategy == "sparse"
    assert calls == [2, 4, 8] and result.queries == 3
    assert result.predict({"x": -10}) == cubic(-10)


def test_select_complete_low_coordinate_plan_before_paying():
    budget = DiscoveryBudget(max_degree=3, max_coordinate=2, max_queries=3)
    run = DiscoveryPortfolio().solve(SEED, TEST, oracle=lambda r: cubic(r["x"]), budget=budget)
    assert run.status == "VALIDATED" and run.strategy == "grid"
    assert run.probes == ((-1,), (1,), (2,))
    assert run.max_error == 0


def test_over_budget_or_reserved_design_is_never_started():
    search = DiscoveryPortfolio()

    def surprise(_):
        pytest.fail("no measurement authorized")

    blocked = search.solve(SEED, TEST, oracle=surprise, budget=DiscoveryBudget(max_queries=7))
    assert blocked.status == "QUERY_LIMIT"
    reserved = search.solve(SEED, task([4], cubic), oracle=surprise)
    assert reserved.status == "RESERVED_INPUT"
    with pytest.raises(ValueError, match="overlap"):
        search.solve(SEED, SEED, oracle=surprise)


def test_exact_holdout_failure_is_final_and_never_taught():
    search = DiscoveryPortfolio()
    result = search.solve(SEED, task([-1], lambda x: 42), oracle=lambda r: cubic(r["x"]),
                          budget=DiscoveryBudget(max_terms=2, max_degree=5))
    assert result.status == "VALIDATION_FAILED" and result.queries == 4
    assert result.program is result.predict is None and not search.library.operations


def test_integer_label_overflow_charges_once_and_abstains():
    r = DiscoveryPortfolio().solve(SEED, TEST, oracle=lambda _: 2**40,
                                   budget=DiscoveryBudget(max_bits=32))
    assert r.status == "RESOURCE_LIMIT" and r.queries == 1 and r.predict is None


def test_cooperative_deadline_stops_after_first_slow_oracle(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(portfolio, "monotonic", lambda: clock[0])

    def slow(row):
        clock[0] += 11
        return cubic(row["x"])

    r = DiscoveryPortfolio().solve(SEED, TEST, oracle=slow)
    assert r.status == "TIME_LIMIT" and r.queries == 1


def test_noisy_candidate_is_frozen_before_validation(monkeypatch):
    fits = []
    original = portfolio.fit_models

    def counted(data, **options):
        fits.append(data)
        yield from original(data, **options)

    monkeypatch.setattr(portfolio, "fit_models", counted)
    training = task([x/10 for x in range(-20, 21)], math.sin)
    result = DiscoveryPortfolio().solve(training, task([0.05, 0.15], math.exp), tolerance=0.01)
    assert result.status == "VALIDATION_FAILED" and fits == [training]
    assert result.predict is None


def test_large_width_does_not_spend_every_fit_on_rational_candidates():
    names = tuple(f"x{i}" for i in range(18))

    def rows(xs):
        return DiscoveryProblem("wave", names, tuple(dict.fromkeys(names, x) for x in xs),
                                tuple(math.sin(x) for x in xs))

    result = DiscoveryPortfolio().solve(rows(range(-6, 7)), rows([-0.5, 0.5]),
                                        tolerance=0.001, budget=DiscoveryBudget(max_models=5))
    assert result.family == "sin" and result.status == "VALIDATED"


@pytest.mark.parametrize("kwargs", [{"max_bits": False}, {"max_seconds": float("nan")},
                                    {"max_queries": -1}, {"max_degree": 65}])
def test_invalid_budgets(kwargs):
    with pytest.raises(ValueError):
        DiscoveryBudget(**kwargs)
