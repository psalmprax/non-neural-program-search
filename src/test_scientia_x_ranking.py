"""Bounded ranking algebra and replay through the public scientific API."""

from dataclasses import asdict
import json
from math import sin
from random import Random

import numpy as np
import pytest

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, ScienceOptions, discover, replay
from scientia_x._composition import _Feature, _direction
from scientia_x._ranking import HYBRID, OPERATORS, SIGNALS, priority_key, validate_rule


@pytest.mark.parametrize("rule", [
    [], "rank", None, True, [1], ["unknown"], [["linear"]], ["max"],
    ["smooth", "mean", "rank"], ["linear", "simple"],
    ["linear", "rank", "max", "simple", "mean", "rank", "mul", "smooth", "max"],
])
def test_bad_ranking_programs(rule):
    with pytest.raises(ValueError):
        validate_rule(rule)
    with pytest.raises(ValueError):
        ScienceOptions(ranking=rule)


def test_options_detach_mutable_inputs_and_round_trip():
    formula = list(HYBRID)
    opts = ScienceOptions(ranking=formula)
    formula.clear()
    assert opts.ranking == HYBRID
    assert ScienceOptions(**json.loads(json.dumps(asdict(opts)))) == opts


def feature(xs, size=1):
    values = np.asarray(xs, dtype=float)
    return _Feature(("var", "x"), values, _direction(values), size)


def test_bounded_signals_and_postfix_order():
    x = feature([-2, -1, 0, 1, 2], 4)
    target = _direction(x.values**2)

    def score(*rule):
        return priority_key(rule, target)(x)[0]

    assert all(0 <= score(s) <= 1 for s in SIGNALS)
    assert score("linear") == pytest.approx(0)
    assert score("quadratic") == pytest.approx(1)
    assert score("simple") == 0.25
    assert score("concentration") == pytest.approx(0.34)
    for op, value in zip(OPERATORS, (1, 0.25, 0.625, 0.25), strict=True):
        assert score("simple", "quadratic", op) == pytest.approx(value)
    assert score("simple", "linear", "quadratic", "mean", "mul") == pytest.approx(0.125)
    tied = feature([0, 0, 2, 2, 3])
    ranks = feature([0, 1, 2, 3, 4]).direction
    assert priority_key(("rank",), ranks)(tied)[0] == pytest.approx(0.9)


def test_hybrid_preserves_exact_scores_and_stable_ties():
    x = feature([-2, -1, 1, 2])
    target = feature([1, 3, 2, 4]).direction
    pool = [x, feature(x.values, size=3), feature(x.values**2)]
    linear = priority_key("linear", target)
    hybrid = priority_key("hybrid", target)
    formula = priority_key(HYBRID, target)
    for f in pool:
        r = abs(float(f.direction @ target))
        delta = np.diff(target[np.argsort(f.direction, kind="stable")])
        assert linear(f) == r
        assert hybrid(f) == formula(f) == (max(r*r, 1 - 0.5*float(delta @ delta)), r)
    assert sorted(pool[:2], key=formula, reverse=True)[0] is x


def test_discovery_replays_custom_json_rule():
    rng = Random(23)

    def sample(n):
        xs = tuple({"x": rng.uniform(-2, 2)} for _ in range(n))
        return DiscoveryProblem("fit", ("x",), xs, tuple(sin(r["x"]**2) for r in xs))

    train, evidence = sample(48), Evidence(sample(16), tolerance=1e-8)
    rule = ["rank", "quadratic", "max", "smooth", "simple", "mean", "max"]
    report = discover(train, DiscoveryBudget(), evidence, options={"folds": 3, "ranking": rule})
    assert report.status == "VALIDATED" and report.candidate["family"] == "composition"
    assert json.loads(report.certificate)["options"]["ranking"] == rule
    assert replay(train, evidence, report.certificate, report.digest)
