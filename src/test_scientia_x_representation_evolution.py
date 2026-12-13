"""Governance, replay and continuation tests for the bounded RSI loop."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, replay
from scientia_x import representation_evolution as loop
from scientia_x.self_improvement import Generation, Task


dataset = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" /
                            "bench_representation_evolution.py"))["dataset"]


def test_reopen_and_continue_proved_lineage(tmp_path):
    rounds, audit = dataset(seed=71, generations=2)
    first = loop.evolve(rounds[:1], audit[4:5])
    assert len(first.policy.sources) == 1
    assert first.policy.choose(audit[6].training) == "prime_exponents"
    path = tmp_path / "policy.json"
    digest = first.save(path)
    with pytest.raises(FileExistsError):
        first.save(path)
    prior = loop.load(path, digest)
    assert first.policy == prior.policy
    assert loop.verify_evolution(prior.archive, digest, rounds[:1], audit[4:5])
    with pytest.raises(ValueError, match="reused task"):
        loop.evolve(rounds, audit, prior=prior)
    later = loop.evolve(rounds[1:], audit[:2], prior=prior)
    assert len(later.policy.sources) == 2
    assert json.loads(later.archive)["prior"] == digest
    assert later.policy.edits[1] == "mul"
    assert later.history[0]["ranking"]["trial_ratio"] > 1
    assert later.policy.choose(audit[5].training) == "tensor_factorization"
    task = audit[2]
    result = later.policy.solve(task.training, DiscoveryBudget(), task.evidence)
    assert result.status == "VALIDATED"
    assert replay(task.training, task.evidence, result.certificate, result.digest)
    assert loop.verify_evolution(later.archive, later.digest, rounds[1:], audit[:2], prior=prior)
    assert not loop.verify_evolution(later.archive, later.digest, rounds[1:], audit[:2])
    path.write_text(first.archive + " ")
    with pytest.raises(ValueError, match="digest"):
        loop.load(path, digest)


def test_tampering_with_proof_or_promotion_is_detected(tmp_path):
    rounds, audit = dataset(generations=1)
    result = loop.evolve(rounds, audit[4:5])
    report = json.loads(result.archive)
    report["history"][0]["promoted"] = False
    forged = json.dumps(report)
    assert not loop.verify_evolution(forged, sha256(forged.encode()).hexdigest(), rounds, audit[4:5])
    report["policy"]["sources"][0][3] = ["const", 0]
    forged = json.dumps(report)
    path = tmp_path / "forged.json"
    path.write_text(forged)
    with pytest.raises(ValueError, match="verification"):
        loop.load(path, sha256(forged.encode()).hexdigest())


def test_no_source_survives_a_failed_or_unproved_trial():
    rounds, audit = dataset(generations=1)
    original = rounds[0].development[0]
    for reference in (None, ("const", 0)):
        task = replace(original, evidence=replace(original.evidence, reference=reference))
        group = Generation((task,), rounds[0].promotion[:1])
        result = loop.evolve((group,), audit[:1])
        assert not result.history[0]["proposed_sources"]
        assert not result.history[0]["promoted"] and result.policy == loop.Policy()


def test_no_learning_from_audit_or_unpromoted_sources():
    rounds, audit = dataset(generations=1)
    # Both policies solve the same raw product. Do not retain the proposed map.
    group = Generation(rounds[0].development[:1], audit[8:9])
    result = loop.evolve((group,), audit[4:5])
    assert result.history[0]["proposed_sources"] and not result.policy.sources
    assert result.audit["final"]["solved"] == 0


def test_experiment_governance(monkeypatch):
    rounds, audit = dataset(generations=1)
    dev = rounds[0].development[0]
    with pytest.raises(ValueError, match="development-only"):
        loop.evolve(rounds, (dev,))
    reused = replace(audit[0], training=replace(audit[0].training, problem_id="disguised"))
    with pytest.raises(ValueError, match="overlapping"):
        loop.evolve(rounds, (audit[0], reused))
    with pytest.raises(ValueError, match="1024"):
        loop.evolve(rounds, audit*40)
    monkeypatch.setattr(loop, "replay", lambda *a, **k: False)
    with pytest.raises(RuntimeError, match="independent replay"):
        loop.evolve(rounds, audit[:1])


def test_failure_cannot_be_credited_as_a_speedup():
    def score(statuses, attempts):
        return loop._summary([dict(task=str(i), strategy="rdte", status=s, coordinate_trials=attempts)
                              for i, s in enumerate(statuses)])
    ok, fail = "VALIDATED", "NO_FIT"
    old = score([ok, fail, fail], 10)
    assert not loop._promote(loop._compare(old, score([fail, ok, ok], 1)))
    assert not loop._promote(loop._compare(old, score([ok, fail, fail], 10)))
    assert loop._promote(loop._compare(old, score([ok, fail, fail], 8)))
    assert loop._promote(loop._compare(old, score([ok, ok, fail], 15)))


def _positive_task(start, f):
    def split(k):
        rows = tuple({"x": x, "z": x % 5 + 2} for x in range(k, k+10))
        return DiscoveryProblem(str(k), ("x", "z"), rows, tuple(f(r["x"], r["z"]) for r in rows))
    return Task(split(start), Evidence(split(start+10)))


def test_losing_one_previous_solution_blocks_a_net_positive_challenger():
    from math import gcd

    learn, gain, more = (_positive_task(n, gcd) for n in (20, 40, 60))
    # The specialist fits 2*z on the training line z=x+1. RDTE finds
    # x+z+1, the law that survives off that line. A failed submission
    # must never trigger a second candidate or bypass the regression gate.
    def line(start, offset):
        rows = tuple({"x": x, "z": x+offset} for x in range(start, start+10))
        return DiscoveryProblem(str(start), ("x", "z"), rows, tuple(r["x"]+r["z"]+1 for r in rows))
    keep = Task(line(80, 1), Evidence(line(90, 2)))
    audit = _positive_task(100, gcd)
    run = loop.evolve([Generation((learn,), (gain, more, keep))], [audit])
    pair = run.history[0]["promotion"]
    assert (pair["wins"], pair["losses"]) == (2, 1)
    assert not run.history[0]["promoted"] and run.policy == loop.Policy()
    # If the loss appears only on final audit, keep the evidence and block
    # continuation without selecting a replacement using those labels.
    run = loop.evolve([Generation((learn,), (gain, more))], [keep])
    assert run.history[0]["promoted"] and run.audit["losses"] == 1
    with pytest.raises(ValueError, match="audit regression"):
        _ = run.policy


def test_infrastructure_error_aborts_instead_of_counting_as_a_win(monkeypatch):
    rounds, audit = dataset(generations=1)
    from types import SimpleNamespace
    monkeypatch.setattr(loop, "_solve", lambda *args: SimpleNamespace(queries=0, status="TIME_LIMIT"))
    with pytest.raises(RuntimeError, match="TIME_LIMIT"):
        loop.evolve(rounds, audit)


def test_specialist_no_fit_uses_only_training_evidence():
    from scientia_x import SealedHoldout

    policy = loop.Policy(routes=(("positive", "prime_exponents"),))
    task = _positive_task(80, lambda x, z: (x+z)**2 + 5)
    assert policy.choose(task.training) == "prime_exponents"
    with SealedHoldout(task.evidence.holdout) as grader:
        result = policy.solve(task.training, DiscoveryBudget(), Evidence(grader))
    assert result.status == "VALIDATED" and result.queries == 0
    assert result.trace[0] == ("prime_exponents", "NO_FIT")
    assert result.candidate["strategy"] == "rdte"
    assert result.candidate["work_bound"] <= DiscoveryBudget().domain_work//2
    assert replay(task.training, task.evidence, result.certificate, result.digest)
    small = policy.solve(task.training, DiscoveryBudget(domain_work=1), task.evidence)
    assert small.trace[0] == ("prime_exponents", "NO_BUDGET")
    assert small.status == "UNRESOLVED_BUDGET"
