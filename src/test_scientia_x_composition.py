"""Regression checks for bounded, training-only scientific feature search."""

from dataclasses import replace
from hashlib import sha256
import json
from math import exp, sin
from random import Random

import pytest

from scientia_x import (
    DiscoveryBudget, DiscoveryProblem, Evidence, ScienceOptions, discover, fit_science, replay,
)
from scientia_x import science


def samples(f, names=("x",), seed=213):
    rng = Random(seed)

    def sample(n):
        xs = tuple({name: rng.uniform(-2, 2) for name in names} for _ in range(n))
        return DiscoveryProblem("fit", names, xs, tuple(f(**row) for row in xs))

    return sample(48), Evidence(sample(20), tolerance=1e-8)


@pytest.mark.parametrize("f", [
    lambda x: sin(x*x), lambda x: exp(-x*x), lambda x: x**4, abs,
    lambda x: exp(sin(x*x)), lambda x: sin(exp(-x*x)),
])
def test_cold_recovery_with_no_oracle_or_source_library(f):
    train, evidence = samples(lambda x: 2*f(x) - 0.75)
    budget = DiscoveryBudget(max_queries=0)
    report = discover(train, budget, evidence, options={"folds": 3})
    assert report.status == "VALIDATED" and report.queries == 0
    assert report.candidate["family"] == "composition"
    params = report.candidate["parameters"]
    assert params["terms"] and not params["transferred"]
    assert 0 < params["features_screened"] <= 4 * ScienceOptions().max_features
    assert replay(train, evidence, report.certificate, report.digest)


@pytest.mark.parametrize("f, count", [
    (lambda x, z: sin(x*z) + abs(x-z), 2),
    (lambda x, z: 2*x + 3*sin(x) + 4*exp(z), 3),
    (lambda x, z: exp(-x*x) + abs(x) + 0.4*x, 3),
    (lambda x, z: sin(x*x + 0.32) + 0.5*z, 3),
])
def test_joint_refit_handles_correlated_components(f, count):
    train, evidence = samples(f, ("x", "z"))
    model = fit_science(train, ScienceOptions(folds=3))
    assert len(model.terms) == count
    test = evidence.holdout
    assert [model.predict(row) for row in test.train_x] == pytest.approx(test.train_y, abs=1e-8)


def test_adaptive_expansion_and_caps():
    simple, _ = samples(lambda x: abs(x))
    nested, evidence = samples(lambda x: exp(sin(x*x)))
    opts = ScienceOptions(folds=3)
    easy = fit_science(simple, opts)
    hard = fit_science(nested, opts)
    assert 0 < easy.features_screened < hard.features_screened <= 4*opts.max_features
    for changes in (dict(invent=False), dict(max_depth=1), dict(max_features=3)):
        report = discover(nested, DiscoveryBudget(), evidence, options=replace(opts, **changes))
        assert report.status == "VALIDATION_FAILED" and not report.candidate
    disabled = fit_science(nested, replace(opts, max_models=1))
    assert disabled.features_screened == 0 and not disabled.terms
    tiny = fit_science(nested, replace(opts, max_features=2))
    assert tiny.features_screened <= 8
    report = discover(nested, DiscoveryBudget(verifier_work=100), evidence)
    assert report.status == "VERIFIER_LIMIT" and not report.certificate


def test_screening_is_fold_local_and_respects_units(monkeypatch):
    train, _ = samples(lambda x, z: sin(x*x) + z, ("x", "z"))
    observed = []
    original = science.compose

    def capture(data, names, **kwargs):
        observed.append((names, data.train_y))
        return original(data, names, **kwargs)

    monkeypatch.setattr(science, "compose", capture)
    opts = ScienceOptions(folds=3, units={"x": "1", "z": "m", "y": "s"})
    fit_science(train, opts)
    assert [names for names, _ in observed] == [("x",)] * 4
    assert observed[-1][1] == train.train_y
    assert all(len(ys) == 32 for _, ys in observed[:-1])
    assert all(sum(y in ys for _, ys in observed[:-1]) == 2 for y in train.train_y)


def test_nonfinite_projections_are_discarded():
    xs = tuple({"x": x} for x in range(-1000, 1000, 25))
    sample = DiscoveryProblem("large", ("x",), xs, tuple(abs(r["x"]) for r in xs))
    model = fit_science(sample)
    assert model.predict({"x": -123.0}) == pytest.approx(123.0)


def test_legacy_science_receipt_replays_with_original_schedule():
    train, evidence = samples(lambda x: sin(x))
    report = discover(train, DiscoveryBudget(), evidence, options={"invent": False})
    record = json.loads(report.certificate)
    record["schema"] = 1
    del record["options"]["invent"]
    old = json.dumps(record)
    assert replay(train, evidence, old, sha256(old.encode()).hexdigest())


@pytest.mark.parametrize("changes", [
    {"invent": 1}, {"max_features": True}, {"max_features": 0}, {"max_features": 1025},
    {"max_depth": 0}, {"max_depth": 6}, {"ranking": "unknown"},
])
def test_invalid_bounds(changes):
    with pytest.raises(ValueError):
        ScienceOptions(**changes)


@pytest.mark.parametrize("seed", [4, 6, 8, 9])
def test_nonlinear_projection_survives_weak_correlation(seed):
    rng = Random(seed)
    xs = [dict(x=rng.uniform(-1.9, 1.9), z=rng.uniform(-1.9, 1.9)) for _ in range(60)]
    ys = [sin((r["x"] - r["z"])**2) for r in xs]
    train = DiscoveryProblem("nonlinear", ("x", "z"), xs[:40], ys[:40])
    fit = fit_science(train, ScienceOptions(folds=3))
    assert fit.cv_error < 1e-10
    assert [fit.predict(row) for row in xs[40:]] == pytest.approx(ys[40:], abs=1e-8)


def test_second_version_replays_linear_feature_priority():
    train, evidence = samples(lambda x: exp(sin(x*x)))
    report = discover(train, DiscoveryBudget(), evidence, options={"ranking": "linear"})
    record = json.loads(report.certificate)
    record["schema"] = 2
    del record["options"]["ranking"]
    old = json.dumps(record)
    assert replay(train, evidence, old, sha256(old.encode()).hexdigest())
