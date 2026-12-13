from types import SimpleNamespace

import pytest

from scientia_x import AcquisitionHistory, DiscoveryProblem
from scientia_x import strategy_history


def task(name, full):
    points = [(0, 0), (0, 1), (1, 0), (1, 1)] if full else [(i, i) for i in range(4)]
    return DiscoveryProblem(name, ("x", "z"), tuple(dict(x=x, z=z) for x, z in points),
                            tuple(x + z for x, z in points))


class Portfolio:
    def solve(self, problem, development, *, strategies, **kwargs):
        worker = None
        if strategies == ("metered",):
            worker = SimpleNamespace(cpu_us=2000, peak_rss_kib=4096)
        is_grid = problem.train_x[1]["x"] == 0
        passed = worker or strategies == (("grid" if is_grid else "sparse"),)
        return SimpleNamespace(status="VALIDATED" if passed else "NO_FIT", queries=0, worker=worker)


@pytest.fixture(autouse=True)
def deterministic(monkeypatch):
    monkeypatch.setattr(strategy_history, "monotonic_ns", lambda: 1000)
    monkeypatch.setattr(strategy_history, "thread_time_ns", lambda: 1000)
    monkeypatch.setattr(strategy_history, "_peak_kib", lambda: 0)
    monkeypatch.setattr(strategy_history.diagnostic_probe, "probe", lambda: dict(cpu_us=1, wall_us=1))


def test_geometry_cohort_requires_enough_paired_trials_and_uses_no_final_labels():
    history = AcquisitionHistory(min_samples=2)
    counts = dict(sparse=0, grid=0)
    target = task("fresh", True)
    for i in range(5):
        history.calibrate(Portfolio(), task(str(i), i >= 3), None, strategies=counts, budget=None)
        if i == 3:
            fallback = history.decide("fresh", counts, problem=target)
            assert not fallback.matched_geometry and fallback.sample_count == 4
            assert fallback.order[0] == "sparse"
    choice = history.decide("fresh", counts, problem=target)
    assert choice.order[0] == "grid" and choice.matched_geometry and choice.sample_count == 2
    assert history.decide("fresh", counts).order[0] == "sparse"
    with pytest.raises(ValueError):
        history.decide("fresh", counts, problem=task("1", True))


def test_resource_prices_and_uncertainty_can_trigger_abstention():
    history = AcquisitionHistory(min_samples=2, failure_us=1000, cpu_us_per_ms=100,
                                 memory_us_per_mib=100)
    for i in range(2):
        trials = history.calibrate(Portfolio(), task(str(i), True), None,
                                   strategies=("metered", "grid"), budget=None)
        assert trials[0].cpu_us == 2000 and trials[0].peak_rss_kib == 4096
    counts = {"metered": 0, "grid": 0}
    decision = history.decide("fresh", counts)
    assert decision.order == ("grid", "metered")
    assert dict(decision.losses_us) == {"metered": 851, "grid": 251}
    history.risk_us = 1000
    choice = history.decide("fresh", counts)
    assert choice.order == ("grid",)
    assert dict(choice.losses_us)["grid"] == pytest.approx(251 + 1000*(0.25*0.75/5)**0.5)
    history.risk_us = 5000
    assert not history.decide("fresh", counts).order


def test_legacy_rows_fall_back_to_pooled_decision():
    history = AcquisitionHistory(min_samples=2)
    for i in range(2):
        history._data[str(i)] = (0, 1, {"grid": strategy_history.Trial("grid", True, 2, 0)})
    choice = history.decide("new", {"grid": 0}, problem=task("new", True))
    assert choice.order == ("grid",) and not choice.matched_geometry
    assert choice.sample_count == 2


def test_cpu_price_also_applies_to_optional_diagnostic(monkeypatch):
    history = AcquisitionHistory(min_samples=2, failure_us=1000)
    probes = []

    def probe():
        probes.append(1)
        return dict(cpu_us=10, wall_us=10 if len(probes) % 2 else 20)

    monkeypatch.setattr(strategy_history.diagnostic_probe, "probe", probe)
    counts = dict(sparse=0, grid=0)
    for i in range(4):
        history.calibrate(Portfolio(), task(str(i), i % 2 == 0), None,
                          strategies=counts, budget=None)
    assert history.decide("fresh", counts).probe_us == 10
    history.cpu_us_per_ms = 50_000
    assert history.decide("fresh", counts).probe_us == 0
    assert len(probes) == 5


@pytest.mark.parametrize("price", ["cpu_us_per_ms", "memory_us_per_mib", "risk_us"])
def test_invalid_resource_prices(price):
    with pytest.raises(ValueError):
        AcquisitionHistory(**{price: -1})
