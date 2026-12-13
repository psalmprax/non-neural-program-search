from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest

from scientia_x.hidden_structure import assess, fit_transition, predict, replay
from scientia_x.witness_data import load
from scientia_x.witness_models import propose_response, response, suggest_measurement, transfer


def _case(fn):
    def point(x):
        return x, fn(x), .01
    return tuple(map(point, range(1, 42))), tuple(map(point, np.arange(2.5, 40, 2)))


def _peak(x):
    return 40 - abs(x-21)


@pytest.mark.parametrize("scale", [1, -3])
def test_location_and_replay(scale):
    training, test = _case(lambda x: 100+scale*_peak(x))
    trial = assess(training, test)
    assert trial["status"] == "VALIDATED"
    assert trial["proposal"]["knot"] == pytest.approx(21)
    assert trial["submission_count"] == 1
    assert replay(training, test, trial, trial["digest"])
    fake = deepcopy(trial)
    fake["proposal"]["knot"] = 20
    assert not replay(training, test, fake, trial["digest"])
    assert not replay(training, test, trial, "0"*64)
    assert not replay(training, test, trial, trial["digest"], fixed=15)


def test_shift_fails_frozen_unrescued_submission():
    training, test = _case(_peak)
    accepted = assess(training, test)
    shifted = [(t, y+80, s) for t, y, s in test]
    rejected = assess(training, shifted)
    assert rejected["status"] == "VALIDATION_FAILED"
    assert rejected["submission_count"] == 1
    assert accepted["frozen_digest"] == rejected["frozen_digest"]
    assert accepted["predictions"] == rejected["predictions"]
    assert not replay(training, shifted, accepted, accepted["digest"])


@pytest.mark.parametrize("fn", [lambda x: 1, lambda x: 2*x+1, lambda x: (x-17)**2,
                                lambda x: x + 500*(x == 13)])
def test_smooth_and_outlier_controls(fn):
    train, test = _case(fn)
    report = assess(train, test)
    assert report["status"] == "UNRESOLVED"
    assert report["submission_count"] == 0


def test_disjoint_interpolation_and_domain_bounds():
    train, test = _case(_peak)
    for invalid in [train[:5], test[:3], test[::-1], ((0, 3, .01), *test),
                    (*test, (42, 3, 0)), (*test, (42, float("inf"), .1))]:
        with pytest.raises(ValueError):
            assess(train, invalid)
    with pytest.raises(ValueError):
        fit_transition(train, mode="unknown")
    with pytest.raises(ValueError):
        fit_transition(train, fixed=float("nan"))
    with pytest.raises(ValueError):
        fit_transition(train, max_fits=True)
    with pytest.raises(ValueError):
        predict(fit_transition(train)["alternative"], [50.0])
    limited = assess(train, test, max_fits=100)
    assert limited["status"] == "UNRESOLVED_BUDGET"
    assert limited["cost"]["fits"] <= 100 and not limited["submission_count"]


def test_slope_mode_is_distinct_from_turning():
    train, test = _case(lambda x: x+5*max(0, x-21))
    assert assess(train, test)["status"] != "VALIDATED"
    slope = assess(train, test, mode="slope")
    assert slope["status"] == "VALIDATED"
    assert slope["proposal"]["knot"] == pytest.approx(21)


def test_real_transfer_has_a_single_frozen_training_record():
    data = load(Path(__file__).resolve().parents[1]/"data"/"rdte_iv")
    source, target = data["sample1"], data["sample3_scaled"]
    report = transfer(source, target)
    shifted = transfer(source, [(t, y+10, e) for t, y, e in target])
    assert report["frozen_digest"] == shifted["frozen_digest"]
    assert report["digest"] != shifted["digest"]
    assert report["improves_reciprocal"]
    assert report["proposal"]["selected"] == "suppressed"
    assert report["mae"]["interpolation"] < report["mae"]["suppressed"]
    with pytest.raises(ValueError, match="duplicate"):
        transfer(source, source)
    with pytest.raises(ValueError, match="duplicate"):
        transfer(source, [(t, y, e*2) for t, y, e in source])


def test_experiment_selection_prices_noise_and_cost():
    models = {k: dict(background=b, amplitude=1, theta=1, gap=0, knot=None, exponent=0)
              for k, b in zip("abc", (1, 3, 6))}
    prop = dict(range=(1, 10), models=models)
    chosen = suggest_measurement(prop, [(2, 1, 10), (6, 1, 1), (7, 4, .5)])
    assert chosen["temperature"] == 6 and chosen["utility"] == pytest.approx(4)
    for offers in ([], [(11, 1, 1)], [(1, 1, 0)], [(1, -1, 1)], [(1, np.nan, 1)]):
        with pytest.raises(ValueError):
            suggest_measurement(prop, offers)
    with pytest.raises(ValueError):
        response(models["a"], [-5])
    with pytest.raises(ValueError):
        propose_response(_case(_peak)[0][::-1])
