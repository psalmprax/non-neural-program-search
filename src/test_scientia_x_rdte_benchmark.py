from math import gcd
from pathlib import Path
import runpy

import pytest

from scientia_x import axiom_quotient as quotient


bench = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "bench_rdte.py"))


def test_design_and_seeded_controls():
    design, evaluation = bench["DESIGN"], bench["EVALUATION"]
    assert len(set(design)) == len(design) == 12
    assert len(set(evaluation)) == len(evaluation) == 20
    assert set(design).isdisjoint(evaluation)
    tasks = tuple(bench["_targets"](13981))
    assert tasks == tuple(bench["_targets"](13981))
    assert tasks != tuple(bench["_targets"](42))
    assert len(set(tasks)) == len(tasks) == 50
    for direction, coefficients in tasks:
        assert gcd(*direction) == 1 and direction not in quotient.DIRECTIONS
        assert coefficients[3] != 0
        regular = tuple(bench["_rows"](design, direction, coefficients, False))
        control = tuple(bench["_rows"](design, direction, coefficients, True))
        assert regular[:10] == control[:10]
        assert [c[1] - r[1] for c, r in zip(control[10:], regular[10:])] == [1, -6]


def test_known_coordinate_is_recoverable_by_catalogue_baseline():
    direction = (1, 2, -1)
    training, evaluation = [
        tuple(bench["_rows"](points, direction, (3, 2, 0, 1), False))
        for points in (bench["DESIGN"], bench["EVALUATION"])
    ]
    report = quotient.solve(training, "direct_ridge")
    assert report["direction"] == list(direction)
    assert quotient.verify(report, training, evaluation) == "EVALUATION_MATCH"


def test_rdte_recovers_unlisted_directions_on_another_seed():
    result = bench["run"](seed=42)
    assert result["catalogue_size"] == 49 and result["dense_terms"] == 20
    for name, arm in result["arms"].items():
        assert arm["cpu_us"] >= 0
        assert arm["matches"] == (50 if name == "rdte" else 0)
        assert arm["abstentions"] == (0 if name == "rdte" else 50)
        assert arm["control_abstentions"] == 50
        assert arm["mismatches"] == arm["control_matches"] == arm["control_mismatches"] == 0


def test_exhausted_trials_cannot_count_as_control_rejections(monkeypatch):
    def exhausted(rows, arm):
        return dict(status="UNRESOLVED_BUDGET", coefficients=None)

    monkeypatch.setattr(quotient, "solve", exhausted)
    with pytest.raises(RuntimeError, match="UNRESOLVED_BUDGET"):
        bench["run"]()
