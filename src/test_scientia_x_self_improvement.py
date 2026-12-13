"""Ensure that ranking evolution cannot change its own acceptance tests."""

from dataclasses import replace
from hashlib import sha256
import json
from math import sin
from random import Random

import pytest

from scientia_x import DiscoveryProblem, Evidence, ScienceOptions
from scientia_x import self_improvement as loop
from scientia_x._ranking import HYBRID, validate_rule


def _task(seed):
    rng = Random(seed)
    xs = [dict(x=rng.uniform(-1.9, 1.9), z=rng.uniform(-1.9, 1.9)) for _ in range(60)]
    ys = [sin((r["x"] - r["z"])**2) for r in xs]
    train = DiscoveryProblem(f"train-{seed}", ("x", "z"), xs[:40], ys[:40])
    test = DiscoveryProblem(f"test-{seed}", ("x", "z"), xs[40:], ys[40:])
    return loop.Task(train, Evidence(test, tolerance=1e-8))


def test_known_improvement_is_promoted_and_replayed():
    # Positive control. The seed offers hybrid to a deliberately weak linear
    # parent on three distinct tasks known to require nonlinear priority.
    rounds = [loop.Generation((_task(4),), (_task(6),))]
    audit = (_task(8),)
    result = loop.evolve(rounds, audit, options=ScienceOptions(folds=3, ranking="linear"),
                         seed=47, proposals=1)
    assert result.rule == HYBRID and result.history[0]["promoted"]
    assert result.audit["wins"] == 1 and not result.audit["losses"]
    assert result.trials == 6 and result.wall_us > 0 and result.cpu_us > 0
    assert loop.verify_evolution(result.to_json(), result.digest, rounds, audit)
    assert not loop.verify_evolution(result.to_json(), "wrong", rounds, audit)
    payload = json.loads(result.to_json())
    payload["history"][0]["promoted"] = False
    tampered = json.dumps(payload)
    assert not loop.verify_evolution(tampered, sha256(tampered.encode()).hexdigest(), rounds, audit)


def test_refuse_recycled_labels_or_inputs_and_excessive_work():
    t = _task(1)
    rounds = [loop.Generation((t,), (_task(2),))]
    with pytest.raises(ValueError, match="reused"):
        loop.evolve(rounds, (t,))
    duplicate = replace(t, training=replace(t.training, problem_id="renamed"))
    with pytest.raises(ValueError, match="overlap"):
        loop.evolve(rounds, (duplicate,))
    with pytest.raises(ValueError, match="1024"):
        loop.evolve(rounds, (t,)*513)
    with pytest.raises(ValueError, match="generations"):
        loop.evolve(rounds*11, (t,))
    with pytest.raises(ValueError, match="invention"):
        loop.evolve(rounds, (_task(3),), options=ScienceOptions(invent=False))


def test_promotion_loss_blocks_development_win_and_audit_cannot_rescue_it(monkeypatch):
    rounds = [loop.Generation((_task(1),), (_task(2),))]
    seen = []

    def evaluate(tasks, rule, budget, options):
        key = tasks[0].training.problem_id
        seen.append((key, rule))
        solved = (rule == HYBRID) == (key == "train-2")
        return dict(total=1, solved=int(solved), failed=() if solved else (key,), screened=10)

    monkeypatch.setattr(loop, "_evaluate", evaluate)
    result = loop.evolve(rounds, (_task(3),), proposals=2)
    assert result.rule == HYBRID and result.history[0]["promotion"]["losses"] == 1
    assert seen[-2:] == [("train-3", HYBRID)]*2
    assert len(seen) == result.trials == 7


def test_mutations_are_bounded_and_adaptation_changes_exploitation():
    for parent in (("linear",), HYBRID, (*HYBRID, "rank", "mean", "simple", "mul")):
        for _, proposal in loop._edits(parent):
            assert validate_rule(proposal) == proposal and proposal != parent
    fixed = loop._propose(HYBRID, {}, 3, Random(0))
    credits = {"signal": (5, 5)}
    learned = loop._propose(HYBRID, credits, 3, Random(0))
    assert learned[0] == fixed[0]
    assert learned != fixed and all(e == "signal" for e, _ in learned[1:])


def test_failed_replay_and_resource_exhaustion_abort_experiment(monkeypatch):
    rounds = [loop.Generation((_task(1),), (_task(2),))]
    monkeypatch.setattr(loop, "replay", lambda *args: False)
    with pytest.raises(RuntimeError, match="replay failed"):
        loop.evolve(rounds, (_task(3),), options=ScienceOptions(folds=3))
    with pytest.raises(RuntimeError, match="MEMORY_LIMIT"):
        loop.evolve(rounds, (_task(3),), budget=loop.DiscoveryBudget(memory_bytes=1))


def test_only_like_for_like_screening_savings_count():
    old = dict(screened=100, failed=("a",))
    assert loop._better(loop._pair(old, dict(screened=95, failed=("a",))))
    assert not loop._better(loop._pair(old, dict(screened=96, failed=("a",))))
    assert not loop._better(loop._pair(old, dict(screened=10, failed=("b",))))


def test_generations_inherit_promoted_rule_but_only_development_updates_credits(monkeypatch):
    rounds = [loop.Generation((_task(i),), (_task(i + 1),)) for i in (0, 2)]
    policies = []

    def propose(parent, credits, count, rng):
        policies.append((parent, dict(credits)))
        return [("signal", ("rank",) if parent == HYBRID else ("simple",))]

    def evaluate(tasks, rule, budget, options):
        key = tasks[0].training.problem_id
        hit = rule == ("rank",) or (key == "train-3" and rule == ("simple",))
        return dict(total=1, solved=int(hit), failed=() if hit else (key,), screened=10)

    monkeypatch.setattr(loop, "_evaluate", evaluate)
    monkeypatch.setattr(loop, "_propose", propose)
    result = loop.evolve(rounds, (_task(4),), proposals=1)
    assert policies == [(HYBRID, {}), (("rank",), {"signal": (1, 1)})]
    assert [r["promoted"] for r in result.history] == [True, False]
    assert result.history[-1]["credits"] == {"signal": (1, 2)}
    assert result.rule == ("rank",) and result.audit["wins"] == 1
    policies.clear()
    fixed = loop.evolve(rounds, (_task(4),), proposals=1, adaptive=False)
    assert fixed.trials == result.trials and all(not credits for _, credits in policies)
