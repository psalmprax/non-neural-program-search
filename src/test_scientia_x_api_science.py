"""Exercise training, isolated verification, grading and replay as a caller."""

from dataclasses import replace
from math import sin

import pytest

pytestmark = pytest.mark.fork_worker

from scientia_x import (
    DiscoveryBudget, Evidence, PolynomialDiscovery, ScienceOptions, SealedHoldout,
    discover, fit_science, prepare_science, replay,
)


def sample(name, xs, function, units=None):
    rows = [{"x": x} for x in xs]
    return prepare_science(name, ("x",), rows, [function(x) for x in xs], units=units)


def test_normalized_intervals_use_only_calibration_labels_and_replay():
    train = sample("fit", range(160), lambda x: 2*x + (-1)**x * (0.01 if x < 80 else 1))
    cal = sample("cal", [8*i + 0.25 for i in range(19)],
                 lambda x: 2*x + (0.03 if x < 80 else 2))
    test = sample("test", [37.5, 160.5], lambda x: 2*x)
    options = ScienceOptions(max_models=1)
    evidence = Evidence(test, tolerance=0.2, calibration=cal, alpha=0.1)
    with SealedHoldout(test) as sealed:
        result = discover(train, DiscoveryBudget(), replace(evidence, holdout=sealed),
                          options=options)
    assert result.status == "VALIDATED"
    assert result.candidate["strategy"] == "science"
    assert result.validation["warnings"] == ["EXTRAPOLATION:x"]
    model = fit_science(train, options)
    # ceil(20 * 0.9) is the 18th order statistic.
    q = sorted(abs(model.predict(r) - y) / model.scale(r)
               for r, y in zip(cal.train_x, cal.train_y))[17]
    intervals = result.validation["intervals"]
    for row, bounds in zip(test.train_x, intervals, strict=True):
        center, width = model.predict(row), q * model.scale(row)
        assert bounds == pytest.approx([center - width, center + width])
    assert intervals[1][1] - intervals[1][0] > 10 * (intervals[0][1] - intervals[0][0])
    assert replay(train, evidence, result.certificate, result.digest)
    changed = replace(cal, train_y=(100,) + cal.train_y[1:])
    assert not replay(train, replace(evidence, calibration=changed),
                      result.certificate, result.digest)


def test_verified_operation_transfer_requires_the_library_at_replay():
    lib = PolynomialDiscovery()
    x = ("var", "x")
    seed = sample("source", [0], lambda t: t*t)
    proof = lib.solve_sparse(seed, oracle=lambda r: r["x"]**2,
                             reference=("mul", x, x), max_terms=1)
    assert proof.status == "VERIFIED_EQUIVALENT"

    def wave(t):
        return 2*sin(t*t + 0.25) - 0.5

    train = sample("wave", [i/10 for i in range(-30, 31)], wave)
    evidence = Evidence(sample("test", [-3.2, 0.25, 1.65], wave), tolerance=1e-8)
    result = discover(train, DiscoveryBudget(), evidence, library=lib)
    assert result.status == "VALIDATED" and result.queries == 0
    assert result.candidate["family"] == "sin"
    assert result.candidate["parameters"]["transferred"]
    assert replay(train, evidence, result.certificate, result.digest, library=lib)
    assert not replay(train, evidence, result.certificate, result.digest)


def test_masked_input_is_distinct_from_zero_and_science_only():
    units = {"x": "s", "y": "m"}
    train = prepare_science("fit", ("x",), [{"x": i} for i in range(1, 14)] + [{}],
                            [2*i + 1 for i in range(1, 14)] + [15], units=units)
    test = sample("test", [0], lambda x: 2*x + 1, units)
    evidence = Evidence(test, tolerance=1e-8)
    budget = DiscoveryBudget(max_models=1)
    result = discover(train, budget, evidence, strategy="science")
    assert result.status == "VALIDATED"
    assert result.validation["predictions"] == pytest.approx([1])
    assert replay(train, evidence, result.certificate, result.digest)
    assert discover(train, budget, evidence, strategy="residual").status == "INVALID_EVIDENCE"


@pytest.mark.parametrize("split", ["holdout", "calibration"])
def test_changed_units_on_either_reserved_split_are_rejected(split):
    units = {"x": "s", "y": "V"}
    train = sample("train", range(15), float, units)
    evidence = Evidence(sample("test", [15], float, units), tolerance=0.001,
                        calibration=sample("cal", range(16, 26), float, units))
    incompatible = replace(getattr(evidence, split), metadata={"units": {"x": "ms", "y": "V"}})
    invalid = replace(evidence, **{split: incompatible})
    result = discover(train, DiscoveryBudget(max_models=1), invalid)
    assert result.status == "INVALID_EVIDENCE" and result.certificate is None
