"""Paired transfer, arbitration and frozen grading regressions."""

from pathlib import Path
import runpy

import pytest

from scientia_x import DiscoveryBudget
from scientia_x.representation_evolution import Policy


bench = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" /
                           "bench_rdte_arbitration.py"))


@pytest.mark.parametrize("seed", bench["SEEDS"])
def test_fresh_unlabelled_tasks(seed):
    seen = set()
    cases = list(bench["cases"](seed))
    assert len(cases) == 14
    for kind, task in cases:
        assert task.evidence.reference is None
        for split, expected in ((task.training, 12), (task.evidence.holdout, 10)):
            points = {(r["x"], r["z"]) for r in split.train_x}
            assert len(points) == expected and seen.isdisjoint(points)
            seen.update(points)
            if kind == "transfer":
                assert all(15 <= abs(x) <= 49 and 17 <= z <= 48 for x, z in points)


def test_learned_guard_recovers_losses_before_grading():
    result = bench["run"]((16382,))
    assert result["budget"]["max_queries"] == 0
    arms = result["arms"]
    assert arms["initial"]["solved"] == 10 and arms["unguarded"]["solved"] == 7
    assert arms["guarded"]["solved"] == 12
    assert arms["unguarded"]["losses"] == 4
    assert arms["guarded"]["wins"] == 2 and arms["guarded"]["losses"] == 0
    for arm in arms.values():
        assert arm["queries"] == 0 and arm["total"] == 12
        assert arm["replayed"] == arm["solved"] + arm["grid_solved"]
        assert arm["shift_rejected"] == 1
    rows = result["rows"]
    signed = next(r for r in rows if "signed-gcd" in r["task"])
    assert signed["guard_trace"] == ["signed_divisors"]
    rescued = [r for r in rows if r["unguarded"] == "NO_FIT" and r["kind"] == "transfer"]
    assert len(rescued) == 4
    assert all(r["guard_trace"] == ["prime_exponents", "rdte"] and r["guarded"] == "VALIDATED"
               for r in rescued)
    grid, shift = rows[-2:]
    assert grid["guard_trace"] == ["tensor_factorization", "rdte"]
    assert grid["unguarded"] == "NO_FIT" and grid["guarded"] == "VALIDATED"
    assert shift["guard_trace"] == ["prime_exponents"]
    assert shift["guarded"] == "VALIDATION_FAILED"


def test_incomplete_replay_is_fatal(monkeypatch):
    trial = bench["_trial"]
    monkeypatch.setitem(trial.__globals__, "replay", lambda *args, **kwargs: False)
    _, task = next(bench["cases"](19576))
    with pytest.raises(RuntimeError, match="validation replay failed"):
        trial("initial", Policy(), task, DiscoveryBudget(max_queries=0))
