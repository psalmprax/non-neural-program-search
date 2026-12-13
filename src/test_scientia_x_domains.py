from itertools import product
import json

import pytest

from scientia_x.domains import fit_domain
from scientia_x.proposers import DiscoveryProblem


def task(names, xs, f):
    xs = tuple(xs)
    return DiscoveryProblem("data", names, tuple(dict(zip(names, x)) for x in xs),
                            tuple(f(*x) for x in xs))


def univariate(xs, f):
    return task(("x",), ((x,) for x in xs), f)


def test_rational_recovers_fractional_samples_and_rejects_poles():
    problem = univariate(range(6), lambda x: (2*x + 1)/(3 + x))
    model = fit_domain(problem, "rational", budget=1)
    assert model.family == "rational" and model.formula and model.work_used == 1
    assert model.predict({"x": 8}) == 17/11
    assert json.loads(json.dumps(model.parameters))["coefficients"] == ["1", "2", "3", "1"]
    model.parameters["coefficients"].clear()
    assert model == fit_domain(problem, "rational", budget=1)
    with pytest.raises(ValueError, match="pole"):
        model.predict({"x": -3})
    assert fit_domain(univariate(range(4), lambda x: 2), "rational", budget=1) is None


def test_recurrence_requires_identifiable_lags():
    lags = ((0, 1), (1, 1), (1, 2), (2, 3))
    problem = task(("a", "b"), lags, lambda a, b: a + b)
    model = fit_domain(problem, "recurrence", budget=1)
    assert model.predict({"a": 13, "b": 21}) == 34
    aliased = task(("a", "b"), [(i, i) for i in range(5)], lambda a, b: a + b)
    assert fit_domain(aliased, "recurrence", budget=1) is None


def test_ode_recovers_logistic_derivative_with_two_attempts():
    data = univariate(range(-1, 7), lambda x: x*(4 - x))
    assert fit_domain(data, "ode", budget=1) is None
    model = fit_domain(data, "ode", budget=2)
    assert model.work_used == 2 and model.predict({"x": 0.5}) == 1.75
    assert fit_domain(univariate(range(6), lambda x: x**3), "ode", budget=3) is None


def test_piecewise_recovers_discontinuity_from_unsorted_rows():
    problem = univariate(reversed(range(-4, 5)), lambda x: -2*x + 5 if x < 0 else 3*x + 4)
    model = fit_domain(problem, "piecewise", budget=5)
    assert model.parameters["cut"] == "0"
    assert [model.predict({"x": v}) for v in (-7, 0, 5)] == [19, 4, 19]
    assert fit_domain(univariate(range(8), lambda x: x*x), "piecewise", budget=8) is None


def test_modular_combines_noninvertible_differences():
    def recover(xs):
        problem = univariate(xs, lambda x: (5*x + 3) % 6)
        return fit_domain(problem, "modular", budget=1, options={"modulus": 6})
    assert recover([0, 2, 3]).predict({"x": -1}) == 4
    assert recover([0, 2, 4]) is None
    assert recover([0, 1, 2.5]) is None


def test_bitvector_rotation_requires_unique_solution_and_valid_words():
    def problem(xs):
        return univariate(xs, lambda x: (((x << 3) | (x >> 5)) & 255) ^ 91)
    data = problem([0, 1, 7, 128, 255])
    assert fit_domain(data, "bitvector", budget=7) is None
    model = fit_domain(data, "bitvector", budget=8)
    assert model.predict({"x": 64}) == 89
    with pytest.raises(ValueError):
        model.predict({"x": 256})
    assert fit_domain(problem([0, 255]), "bitvector", budget=8) is None
    assert fit_domain(problem([-1, 0, 1]), "bitvector", budget=8) is None


def test_inequality_separates_and_abstains_on_xor():
    problem = task(("a", "b"), product(range(-2, 5), repeat=2), lambda a, b: int(a+b <= 2))
    model = fit_domain(problem, "inequality", budget=8)
    assert model.predict({"a": -7, "b": 9}) == 1
    assert model.predict({"a": 9, "b": -6}) == 0
    xor = task(("a", "b"), product(range(2), repeat=2), lambda a, b: a ^ b)
    assert fit_domain(xor, "inequality", budget=8) is None


@pytest.mark.parametrize("sense, index", [("min", 1), ("max", 2)])
def test_optimization_counts_all_feasible_evaluations(sense, index):
    problem = task(("x", "z"), product(range(3), repeat=2), lambda x, z: (x-2)**2 + (z+1)**2)
    feasible = [{"x": 2, "z": 2}, {"x": 2, "z": 0}, {"x": -8, "z": 0}]
    opts = {"feasible": feasible, "sense": sense}
    assert fit_domain(problem, "optimization", budget=3, options=opts) is None
    model = fit_domain(problem, "optimization", budget=4, options=opts)
    assert model.parameters["optimum"] == feasible[index]
    assert model.predict({"x": 2, "z": -1}) == 0 and model.work_used == 4
    with pytest.raises(ValueError):
        fit_domain(problem, "optimization", budget=4)


def test_sparse_tensor_respects_axis_partition_and_sparsity():
    names = ("x0", "x1", "z0", "z1")
    rows = ((i, 1-i, j, 1-j) for i, j in product(range(2), repeat=2))
    problem = task(names, rows, lambda a, b, c, d: 3*a*d - 2*b*c)
    opts = {"blocks": [names[:2], names[2:]]}
    model = fit_domain(problem, "tensor", budget=10, options=opts)
    assert model.predict(dict(zip(names, (2, 3, 4, 5)))) == 6
    assert model.parameters["terms"] == [[0, 3], [1, 2]]
    assert fit_domain(problem, "tensor", budget=10, options={**opts, "max_terms": 1}) is None
    with pytest.raises(ValueError):
        fit_domain(problem, "tensor", budget=10, options={"blocks": [names[:2], names[:2]]})


def test_reject_invalid_grammars_and_limits():
    data = univariate(range(5), lambda x: x)
    with pytest.raises(ValueError):
        fit_domain(data, "unknown", budget=1)
    with pytest.raises(ValueError):
        fit_domain(data, "modular", budget=1, options={"modulus": True})
    with pytest.raises(ValueError):
        fit_domain(data, "ode", budget=1, options={"foo": None})
    with pytest.raises(ValueError):
        fit_domain(data, "recurrence", budget=0)
    with pytest.raises(ValueError):
        fit_domain(univariate(range(257), lambda x: x), "ode", budget=1)
    assert fit_domain(univariate([0, 1, 2**53], lambda x: x), "ode", budget=1) is None
