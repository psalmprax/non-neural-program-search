from dataclasses import replace
from hashlib import sha256
from itertools import product
import json
import random
import time
from types import SimpleNamespace

import pytest

from scientia_x import (
    DiscoveryBudget, DiscoveryProblem, Evidence, ResidualEngine, SealedHoldout, StrategyRegistry, discover, replay,
)

pytestmark = pytest.mark.fork_worker  # needs a single-threaded process; see conftest.py


def task(xs, f=lambda x: x*x):
    return DiscoveryProblem("demo", ("x",), tuple(dict(x=x) for x in xs), tuple(map(f, xs)))


BUDGET = DiscoveryBudget()
SQUARE = ("mul", ("var", "x"), ("var", "x"))


def test_counterexample_is_reused_before_one_use_grading():
    train, test = task([0, 1]), task([5, 6])
    with SealedHoldout(test) as grader:
        result = discover(train, BUDGET, Evidence(grader, reference=SQUARE))
        assert result.status == "VALIDATED" and result.queries == 0
        assert result.counterexamples == (((2,), 4),)
        assert ("residual", "REFUTED") in result.trace
        assert result.validation["proof"]
        with pytest.raises(ValueError, match="consumed"):
            grader.submit([25, 36], exact=True, timeout=1)
    evidence = Evidence(test, reference=SQUARE)
    assert replay(train, evidence, result.certificate, result.digest)
    assert not replay(train, Evidence(test), result.certificate, result.digest)
    assert not replay(train, replace(evidence, holdout=task([5, 6], lambda x: x)),
                      result.certificate, result.digest)
    refuted = discover(train, replace(BUDGET, max_refinements=0), evidence)
    assert refuted.status == "REFUTED" and refuted.candidate is None
    blocked = discover(train, BUDGET, Evidence(task([2]), reference=SQUARE))
    assert blocked.status == "REFUTED" and not blocked.counterexamples


def test_certificate_mutation_and_wrong_label_commitment():
    train = task(range(5))
    evidence = Evidence(task([7, 8]))
    r = discover(train, BUDGET, evidence)
    assert replay(train, evidence, r.certificate, r.digest)
    for position in random.Random(37).sample(range(len(r.certificate)), 64):
        mutated = r.certificate[:position] + "!" + r.certificate[position+1:]
        assert not replay(train, evidence, mutated, r.digest)
    for field in ("opening", "receipt", "schema", "candidate", "validation", "binding"):
        payload = json.loads(r.certificate)
        payload[field] = None
        modified = json.dumps(payload)
        assert not replay(train, evidence, modified, sha256(modified.encode()).hexdigest())


@pytest.mark.parametrize("seed", range(6))
def test_grid_random_integer_polynomial(seed):
    a, b, c = random.Random(seed).sample(range(-32, 32), 3)
    def f(x):
        return a*x*x + b*x + c
    train, evidence = task([-1, 0, 1], f), Evidence(task([-50, 23], f))
    report = discover(train, replace(BUDGET, max_degree=2), evidence, strategy="grid")
    assert report.status == "VALIDATED" and report.validation["predictions"] == [f(-50), f(23)]
    assert replay(train, evidence, report.certificate, report.digest)


def test_separate_proof_validation_and_training_rejection():
    train = task(range(6))
    with pytest.raises(ValueError, match="overlapping"):
        discover(train, BUDGET, Evidence(task([5])))
    bad = discover(train, BUDGET, Evidence(task([10], lambda x: x)))
    assert bad.status == "VALIDATION_FAILED" and not bad.candidate and not bad.certificate
    positive = Evidence(task([10]))
    for limits, status in [({"verifier_work": 1}, "VERIFIER_LIMIT"),
                           ({"memory_bytes": 1}, "MEMORY_LIMIT"),
                           ({"output_bytes": 10}, "RESULT_LIMIT")]:
        result = discover(train, replace(BUDGET, **limits), positive)
        assert result.status == status and not result.candidate


def test_measured_oracle_queries_survive_timeout_and_replay():
    train, evidence = task([0]), Evidence(task([9]))
    def stalled(_):
        time.sleep(10)
    r = discover(train, replace(BUDGET, max_seconds=0.4), evidence,
                 strategy="sparse", oracle=stalled)
    assert r.status == "TIME_LIMIT" and r.queries == 1
    r = discover(train, BUDGET, evidence, strategy="sparse", oracle=lambda row: row["x"]**2)
    assert r.queries == 8 and r.status == "VALIDATED"
    assert r.peak_kib > 0 and r.cpu_us > 0 and r.wall_us > 0
    assert replay(train, evidence, r.certificate, r.digest)


def test_domain_and_registered_fitter_share_verification():
    def rational(x):
        return (2*x + 1)/(3 + x)
    train = task(range(6), rational)
    evidence = Evidence(task([7, 8], rational))
    r = discover(train, BUDGET, evidence, strategy="rational")
    assert r.candidate["family"] == "rational" and not r.validation["proof"]
    assert replay(train, evidence, r.certificate, r.digest)
    pole = discover(train, BUDGET, Evidence(task([-3])), strategy="rational")
    assert pole.status == "INVALID_EVIDENCE"

    registry = StrategyRegistry()
    def fit(problem, *, budget, options):
        return SimpleNamespace(predict=lambda row: row["x"]**2, family="test", formula="x^2",
                               parameters={}, work_used=1)
    registry.register("squared", fit)
    with pytest.raises(ValueError):
        registry.register("squared", fit)
    with pytest.raises(ValueError):
        registry.register("grid", fit)
    train, evidence = task(range(6)), Evidence(task([7, 8]))
    r = discover(train, BUDGET, evidence, strategy="squared", registry=registry)
    assert replay(train, evidence, r.certificate, r.digest, registry=registry)
    assert not replay(train, evidence, r.certificate, r.digest)
    wrong = discover(task(range(6), lambda x: x), BUDGET, evidence, strategy="squared", registry=registry)
    assert wrong.status == "INCONSISTENT_DATA"


def test_product_expansion_is_charged_before_verification():
    product_expr = ("var", "x")
    for _ in range(24):
        product_expr = ("mul", product_expr, ("add", ("var", "x"), ("const", 1)))
    r = discover(task(range(5)), BUDGET, Evidence(task([10]), reference=product_expr))
    assert r.status == "VERIFIER_LIMIT" and not r.certificate


def test_grader_keeps_integer_differences_exact_in_mixed_mode():
    with SealedHoldout(task([1], lambda x: 2**53)) as grader:
        receipt = grader.submit([2**53 + 1], exact=False, timeout=1)
    assert receipt.max_error == 1


def test_persistent_worker_certificate_replays_without_store(tmp_path):
    def quartic(xs):
        rows = tuple(dict(x=x, z=z) for x, z in product(xs, repeat=2))
        return DiscoveryProblem("quartic", ("x", "z"), rows, tuple(r["x"]**4 for r in rows))

    train, evidence = quartic(range(-2, 3)), Evidence(quartic([-3, 3]))
    report = discover(train, BUDGET, evidence, strategy="metered",
                      residual_engine=ResidualEngine(tmp_path))
    assert report.status == "VALIDATED"
    assert 0 < report.candidate["worker"]["work_used"] <= BUDGET.metered_work
    assert replay(train, evidence, report.certificate, report.digest)
