import shutil
import sys
import time
from itertools import product

import pytest

from scientia_x import (
    AcquisitionHistory, DiscoveryBudget, DiscoveryPortfolio, DiscoveryProblem,
    OperationMemory, PolynomialDiscovery, ResidualEngine, SealedHoldout,
)
from scientia_x import strategy_history as history

pytestmark = pytest.mark.fork_worker  # needs a single-threaded process; see conftest.py


def task(xs, f, key="case"):
    return DiscoveryProblem(key, ("x",), tuple({"x": x} for x in xs), tuple(map(f, xs)))


def test_separate_one_use_grading_and_conformal_order_statistic():
    training = task(range(12), lambda x: 2*x + 1)
    calibration = task(range(12, 21), lambda x: 2*x + 1 + x - 12)
    with SealedHoldout(task([23, 24], lambda x: 2*x + 1)) as grader:
        assert not hasattr(grader, "train_y")
        fit = DiscoveryPortfolio().solve(training, grader, calibration=calibration,
                                         tolerance=0.01, alpha=0.2)
        assert fit.status == "VALIDATED"
        assert fit.validation.commitment == grader.commitment
        assert fit.validation.rows == 2 and fit.validation.max_error < 0.01
        assert fit.radius == pytest.approx(7)
        assert fit.interval({"x": 25}) == pytest.approx((44, 58))
        with pytest.raises(ValueError, match="consumed"):
            grader.submit([47, 49], exact=True, timeout=1)


def test_rejection_spends_seal_without_releasing_candidate():
    train = task(range(5), lambda x: x*x)
    with SealedHoldout(task([6], lambda x: 12)) as grader:
        fit = DiscoveryPortfolio().solve(train, grader)
        assert fit.status == "VALIDATION_FAILED" and fit.predict is None
        assert fit.validation.max_error == 24
        assert DiscoveryPortfolio().solve(train, grader).status == "VALIDATION_FAILED"


def test_invalid_calibration_and_overlap():
    train = task([0], lambda _: 0)
    test = task([-1], lambda _: 0)
    for xs in ([1], range(10), range(-1, 10)):
        with pytest.raises(ValueError):
            DiscoveryPortfolio().solve(train, test, calibration=task(xs, lambda _: 0))
    result = DiscoveryPortfolio().solve(train, test, calibration=task(range(1, 11), lambda _: 0),
                                         oracle=lambda _: pytest.fail("reserved probe"))
    assert result.status == "RESERVED_INPUT"


@pytest.mark.skipif(sys.platform != "linux", reason="Linux worker")
def test_blocked_external_oracle_is_interrupted():
    start = time.monotonic()
    r = DiscoveryPortfolio().solve(
        task([0], lambda x: x), task([-1], lambda x: x),
        budget=DiscoveryBudget(max_seconds=0.2, isolate_oracle=True),
        oracle=lambda _: time.sleep(20))
    assert r.status == "TIME_LIMIT" and r.queries == 1
    assert time.monotonic() - start < 5


@pytest.mark.skipif(sys.platform != "linux", reason="Linux worker")
def test_isolated_verification_replay_and_resource_failure(tmp_path):
    task_x = task([0, 1], lambda x: x*x, "square")
    x = ("var", "x")
    ref = ("mul", x, x)
    path = tmp_path / "verified.db"
    memory = OperationMemory(path, verification_timeout=3)
    result = memory.solve(task_x, max_nodes=3, reference=ref)
    assert result.proof.status == "VERIFIED_EQUIVALENT" and result.observations
    assert OperationMemory(path, verification_timeout=3).operations == memory.operations
    limited = PolynomialDiscovery(verification_timeout=3, verification_memory_bytes=1024)
    failed = limited.solve(task_x, max_nodes=3, reference=ref)
    assert failed.status == "MEMORY_LIMIT" and not limited.operations
    assert failed.program is failed.proof is None


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("prlimit")
                    or not shutil.which("timeout"), reason="Linux metering")
def test_persistent_deeper_fit_replayed_and_measured(tmp_path):
    def sample(xs):
        rows = tuple(dict(x=x, z=z) for x, z in product(xs, repeat=2))
        return DiscoveryProblem("quartic", ("x", "z"), rows, tuple(r["x"]**4 for r in rows))

    train, test = sample(range(-2, 3)), sample([-3, 3])
    engine = ResidualEngine(tmp_path)
    assert engine.propose(train, work_limit=2).status == "LIMIT"
    assert engine.propose(train, work_limit=0).work_used == 0
    assert engine.propose(train, work_limit=10, wall_ms=0).status == "TIME_LIMIT"
    assert DiscoveryPortfolio().solve(train, test).status != "VALIDATED"
    for first in (True, False):
        r = DiscoveryPortfolio(residual_engine=ResidualEngine(tmp_path)).solve(train, test)
        assert r.status == "VALIDATED" and r.strategy == "metered"
        assert r.worker.wall_us > 0 and r.worker.peak_rss_kib > 0
        assert 0 <= r.worker.work_used <= 10000
        assert (r.worker.catalog_work > 0) == first
        assert r.predict({"x": -4, "z": 3}) == 256
    wrong = DiscoveryProblem("invalid", test.variable_names, test.train_x, (0,) * len(test.train_y))
    failed = DiscoveryPortfolio(residual_engine=engine).solve(train, wrong)
    assert failed.status == "VALIDATION_FAILED" and failed.worker.program is None


def test_paired_calibration_changes_selection_without_reusing_evaluation_labels():
    engine = DiscoveryPortfolio()
    policy = AcquisitionHistory(min_samples=2, price_us=1000, failure_us=100_000_000)
    budget = DiscoveryBudget(max_terms=1, max_degree=3)
    f = lambda x: 3*x**3 - 7
    test = task([-7, -5], f)
    for k in ("dev1", "dev2"):
        trials = policy.calibrate(engine, task([0], f, k), test, strategies=("sparse", "grid"),
                                  budget=budget, oracle=lambda r: f(r["x"]))
        assert [t.validated for t in trials] == [False, True]
    with pytest.raises(ValueError, match="calibration"):
        policy.decide("dev2", {"sparse": 2})
    with SealedHoldout(task([-8, -9], f)) as grader:
        result = engine.solve(task([0], f, "final"), grader, oracle=lambda r: f(r["x"]),
                              budget=budget, history=policy)
    assert result.decision.order[0] == "grid" and result.queries == 3
    assert result.status == "VALIDATED"


def test_diagnostic_only_purchased_when_gain_exceeds_cost(monkeypatch):
    state = {"flag": 0}
    probes = []

    def diagnostic():
        probes.append(1)
        return {"wall_us": 2 + 2*state["flag"], "cpu_us": 2}

    monkeypatch.setattr(history.diagnostic_probe, "probe", diagnostic)
    monkeypatch.setattr(history, "monotonic_ns", lambda: 10000)
    policy = AcquisitionHistory(min_samples=2, failure_us=10000, price_us=100)
    engine = DiscoveryPortfolio()
    for i in range(4):
        state["flag"] = i % 2
        f = (lambda x: 3*x**3 - 7) if i % 2 else (lambda x: 3*x**2)
        policy.calibrate(engine, task([0], f, str(i)), task([-5], f),
                         strategies=("grid", "sparse"), budget=DiscoveryBudget(max_degree=3, max_terms=1),
                         oracle=lambda r: f(r["x"]))
    assert len(probes) == 4
    for flag, winner in [(0, "sparse"), (1, "grid")]:
        state["flag"] = flag
        choice = policy.decide("new", {"grid": 3, "sparse": 2})
        assert choice.order[0] == winner and choice.probe_us > 0
    assert len(probes) == 6
    # When labels are free the grid dominates in both regimes.
    policy.price_us = 0
    assert policy.decide("new", {"grid": 3, "sparse": 2}).probe_us == 0
    assert len(probes) == 6
