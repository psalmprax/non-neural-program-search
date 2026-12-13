from dataclasses import asdict, replace
import json
from math import sin
from statistics import median

import pytest

from scientia_x import science
from scientia_x.discovery import PolynomialDiscovery
from scientia_x.science import ScienceOptions, fit_science, prepare_science


def task(xs, f, units=None):
    return prepare_science("fit", ("x",), ({"x": x} for x in xs), map(f, xs), units=units)


def test_replay_robust_selection_and_extrapolation():
    fn = lambda x: 2 + 3*sin(1.5*x + 0.3)
    units = {"x": "1", "y": "V"}
    sample = task([i/10 for i in range(-40, 41)], lambda x: fn(x) + 10*(x == 0), units)
    opts = ScienceOptions(seed=91, units=units)
    model = fit_science(sample, opts)
    replay = fit_science(sample, ScienceOptions(**json.loads(json.dumps(asdict(opts)))))
    assert model.family == "sin" and model.cv_error < 0.005
    assert (model.formula, model.cv_error) == (replay.formula, replay.cv_error)
    row = {"x": 4.5}
    assert model.predict(row) == pytest.approx(fn(4.5), abs=0.005)
    assert model.scale(row) == replay.scale(row) > 0
    assert model.warnings(row) == ("EXTRAPOLATION:x",)
    assert model.warnings({"x": -4}) == ()


def test_scale_tracks_noise_using_training_residuals():
    sample = task(range(160), lambda x: 2*x + (-1)**x * (0.01 if x < 80 else 1))
    model = fit_science(sample, ScienceOptions(max_models=1))
    assert model.scale({"x": 134}) > 10 * model.scale({"x": 35}) > 0


def test_tiny_measurements_preserve_nonlinearity():
    sample = task([i/5 for i in range(-20, 21)], lambda x: 1e-24*sin(x))
    model = fit_science(sample)
    assert model.family == "sin"
    assert 0 < model.scale({"x": 0.1}) < 1e-30


def test_imputation_and_duplicate_grouping_are_fold_local(monkeypatch):
    xs = [1, 2, 4, 8, 8, 16, 32, None, float("nan"), 50]
    ys = [1, 2, 4, 8, 8, 16, 32, 7, 7, None]
    sample = prepare_science("masked", ("x",), ({"x": x} for x in xs), ys)
    assert len(sample.train_y) == 9
    assert sample.metadata["missing"] == ((7, "x"), (8, "x"))
    fit_models = science.fit_models
    seen = []

    def spy(data, *, max_models):
        pairs = [(r["x"], y) for r, y in zip(data.train_x, data.train_y)]
        seen.append(pairs)
        return fit_models(data, max_models=max_models)

    monkeypatch.setattr(science, "fit_models", spy)
    model = fit_science(sample, ScienceOptions(folds=3, max_models=1))
    assert len(seen) == 4
    expected = []
    for group in seen:
        assert sum(label == 8 for _, label in group) in (0, 2)
        imputed = [value for value, label in group if label == 7]
        if imputed:
            center = median(value for value, label in group if label != 7)
            assert imputed == [center, center]
            expected.append(center)
    assert len(set(expected)) > 1
    assert model.warnings({}) == ("IMPUTED:x",)
    assert model.predict({"x": None}) == model.predict({"x": 8})
    with pytest.raises(ValueError, match="complete"):
        model.check_units(sample)


def test_strict_units_and_dimensionless_arguments():
    units = {"x": "s", "y": "m"}
    sample = task([i/10 for i in range(-30, 30)], sin, units)
    model = fit_science(sample)
    assert model.family in ("polynomial", "rational")
    model.check_units(sample)
    for mismatch in ({"x": "ms", "y": "m"}, {"x": "s", "y": "ft"}, {}):
        other = replace(sample, metadata={"units": mismatch})
        with pytest.raises(ValueError, match="units"):
            model.check_units(other)
    with pytest.raises(ValueError, match="unit"):
        fit_science(sample, ScienceOptions(units={"x": "1", "y": "m"}))
    with pytest.raises(ValueError, match="unit"):
        fit_science(replace(sample, metadata={"units": {"x": "s"}}))


def test_mixed_units_preserve_dimensionless_signal():
    rows = [{"time": i, "angle": i/5} for i in range(-30, 31)]
    sample = prepare_science("mixed", ("time", "angle"), rows,
                             [sin(r["angle"]) for r in rows],
                             units={"time": "s", "angle": "1", "y": "V"})
    model = fit_science(sample)
    assert model.family == "sin" and "time" not in model.formula


def test_proved_projection_respects_dimensions_and_budget():
    def op(x):
        return x**3 + 7*x

    def wave(x):
        return 1.4*sin(op(x) + 0.3) - 0.2

    x = ("var", "x")
    ref = ("add", ("mul", ("mul", x, x), x), ("mul", ("const", 7), x))
    library = PolynomialDiscovery()
    result = library.solve_sparse(task([-2], op), oracle=lambda r: op(r["x"]),
                                  reference=ref, max_terms=2)
    assert result.status == "VERIFIED_EQUIVALENT"
    sample = task([i/40 for i in range(-20, 21)], wave)
    opts = ScienceOptions(units={"x": "1", "y": "V"})
    assert not fit_science(sample, opts, library=library).transferred
    fitted = fit_science(sample, opts, library=library, transfer_attempts=1)
    assert fitted.transferred and fitted.family == "sin" and fitted.cv_error < 1e-10
    assert fitted.predict({"x": 0.425}) == pytest.approx(wave(0.425))
    # x^3 + 7x adds unlike dimensions for a time-valued input.
    physical = replace(opts, units={"x": "s", "y": "V"})
    assert not fit_science(sample, physical, library=library, transfer_attempts=1).transferred


def test_abstain_without_independent_inputs_or_observed_values():
    assert fit_science(task([1]*40, sin)) is None
    sample = prepare_science("bad", ("x", "z"), [{"x": i} for i in range(10)], range(10))
    assert fit_science(sample) is None
    with pytest.raises(ValueError, match="finite"):
        task([float("inf")], lambda x: 0)
    with pytest.raises(ValueError, match="missing"):
        fit_science(replace(sample, metadata={"missing": [(999, "z")]}))


@pytest.mark.parametrize("opts", [{"seed": True}, {"folds": 1}, {"max_models": 0},
                                  {"units": [("x", "s"), ("x", "1")]}])
def test_bad_options(opts):
    with pytest.raises(ValueError):
        ScienceOptions(**opts)
