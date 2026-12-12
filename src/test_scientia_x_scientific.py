from math import exp, sin

import pytest

from scientia_x._scientific import fit_models
from scientia_x.proposers import DiscoveryProblem


def task(fn, xs):
    return DiscoveryProblem("fit", ("x",), tuple({"x": x} for x in xs),
                            tuple(fn(x) for x in xs))


@pytest.mark.parametrize("family,fn", [
    ("rational", lambda x: (5*x + 3) / (7 + 2*x)),
    ("rational", lambda x: 2 + 4 / (1 + x*x)),
    ("sin", lambda x: 2 + 3*sin(1.5*x + 0.3)),
    ("exp", lambda x: 1.5 - 2*exp(-0.5*x)),
    ("polynomial", lambda x: 1.5 + 3*x - x*x),
])
def test_noisy_families_interpolate_and_extrapolate(family, fn):
    problem = task(lambda x: fn(x) + 0.002*sin(100*x), [i/10 for i in range(-20, 21)])
    models = [m for m in fit_models(problem, max_models=16) if m and m.family == family]
    # Choose the candidate on training data before evaluating held-out coordinates.
    best = min(models, key=lambda m: sum((m.predict(r) - y)**2
                                         for r, y in zip(problem.train_x, problem.train_y)))
    assert best.complexity > 1 and "x" in best.formula
    for x in [-2.2, -0.75, 0.07, 1.09, 2.2]:
        assert best.predict({"x": x}) == pytest.approx(fn(x), abs=0.005)


def test_quadratic_interactions_and_unit_offsets():
    rows = tuple({"a": 1e9 + i, "b": j} for i in range(4) for j in range(5))
    labels = tuple((r["a"] - 1e9)*r["b"] + 3 for r in rows)
    problem = DiscoveryProblem("area", ("a", "b"), rows, labels)
    affine, quadratic = fit_models(problem, max_models=2)
    assert affine.complexity == 3 and quadratic.complexity == 6
    assert quadratic.predict({"a": 1e9 - 10, "b": 7}) == pytest.approx(-67)


def test_reweighting_resists_single_gross_outlier():
    problem = task(lambda x: 2*x + 1 + (100 if x == 3 else 0), range(-15, 16))
    affine, = fit_models(problem, max_models=1)
    assert affine.predict({"x": 17}) == pytest.approx(35, abs=0.01)


def test_detects_poles_between_samples_and_near_prediction():
    xs = [-3, -2, -1, 0, 1, 2, 3]
    crossing = task(lambda x: 1 / (x - 0.5), xs)
    assert list(fit_models(crossing, max_models=3))[2] is None
    double = task(lambda x: 1 / (x - 0.5)**2, xs)
    assert list(fit_models(double, max_models=6))[5] is None
    outside = task(lambda x: 1 / (x - 4), xs)
    rational = list(fit_models(outside, max_models=3))[2]
    with pytest.raises(ValueError):
        rational.predict({"x": 4})


def test_invalid_and_unidentifiable_fits_count_toward_budget():
    problem = task(lambda x: x, [1, 1, 1, 1, 1])
    assert list(fit_models(problem, max_models=6)) == [None] * 6
    assert list(fit_models(problem, max_models=0)) == []
    with pytest.raises(ValueError):
        list(fit_models(problem, max_models=True))
    overflow = task(lambda x: x, [800, 801, 802, 803, 804])
    assert list(fit_models(overflow, max_models=5))[4] is None
    with pytest.raises(ValueError):
        list(fit_models(task(lambda x: x, range(4097)), max_models=1))
    names = tuple(f"x{i}" for i in range(65))
    problem = DiscoveryProblem("wide", names, (dict.fromkeys(names, 1),), (1,))
    with pytest.raises(ValueError):
        list(fit_models(problem, max_models=1))
