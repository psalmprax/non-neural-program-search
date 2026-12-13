import json
from itertools import product

import pytest

from scientia_x._rdte_tensor import fit_tensor, verify_tensor
from scientia_x.proposers import DiscoveryProblem


def task(axes, f, *, points=None):
    names = tuple("x" + str(i) for i in range(len(axes)))
    grid = tuple(product(*axes)) if points is None else tuple(points)
    return DiscoveryProblem("grid", names, tuple(dict(zip(names, x)) for x in grid),
                            tuple(f(*x) for x in grid))


def fit(problem, **options):
    return fit_tensor(problem, budget=4096, options=options)


def test_matrix_exact_product_from_nonuniform_grid_and_reversed_order():
    axes = ((0, -2, 1, 4), (0, 3, 5))
    data = task(axes, lambda x, z: x*z)
    model = fit(data)
    assert model.family == "tensor_factorization" and model.formula
    assert model.parameters["rank"] == 1
    assert model.predict({"x0": 13, "x1": -7}) == -91
    assert fit_tensor(data, budget=model.work_used, options={}) == model
    assert fit_tensor(data, budget=model.work_used-1, options={}) is None
    reordered = task(axes, lambda x, z: x*z, points=reversed(tuple(product(*axes))))
    assert fit(reordered) == model
    assert verify_tensor(data, json.loads(json.dumps(model.parameters)))


def test_rank_two_matrix_and_fractional_polynomial_factors():
    def f(x, z):
        return x*(x-1)*(z+3)//2 + (3*x+2)*(z*z-2)
    data = task((range(-2, 3), (-3, -1, 2, 4)), f)
    model = fit(data)
    assert model.parameters["rank"] == 2 and "/" in model.formula
    assert model.predict({"x0": 5, "x1": 6}) == f(5, 6)
    assert verify_tensor(data, model.parameters)
    assert fit(data, max_rank=1) is None
    assert fit(data, max_degree=1) is None


def test_minor_proves_rank_and_verifier_rejects_tampering():
    data = task((range(4), range(4)), lambda a, b: int(a == b))
    assert fit(data) is None
    model = fit(data, max_rank=4)
    assert verify_tensor(data, model.parameters, options={"max_rank": 4})
    params = model.parameters
    params["pivots"][0] = params["pivots"][1]
    assert not verify_tensor(data, params, options={"max_rank": 4})
    params = model.parameters
    params["factors"][0][0][0] = "37/12"
    assert not verify_tensor(data, params, options={"max_rank": 4})
    params["factors"][0][0][0] = "1e999999999"
    assert not verify_tensor(data, params, options={"max_rank": 4})


def test_higher_order_rank_one_and_zero():
    axes = (range(-1, 3), (0, 3, 4), (-3, 1, 6))
    data = task(axes, lambda a, b, c: (a+1)*b*(c*c-2))
    model = fit(data)
    assert model.parameters["rank"] == 1 and verify_tensor(data, model.parameters)
    assert model.predict({"x0": 6, "x1": 9, "x2": 5}) == 7*9*23
    assert fit(task(axes, lambda a, b, c: a*b + c)) is None
    zeros = task(axes, lambda *x: 0)
    zero = fit(zeros)
    assert zero.parameters["rank"] == 0 and zero.formula == "0"
    assert verify_tensor(zeros, zero.parameters)
    assert not verify_tensor(data, zero.parameters)


def test_incomplete_inconsistent_and_nonintegral_are_rejected():
    axes = (range(3), range(3))
    points = tuple(product(*axes))
    f = lambda x, z: x*z
    assert fit(task(axes, f, points=points[:-1])) is None
    duplicate = task(axes, f, points=points + ((1, 1),))
    inconsistent = DiscoveryProblem("bad", duplicate.variable_names, duplicate.train_x,
                                    duplicate.train_y[:-1] + (2,))
    assert fit(inconsistent) is None
    assert fit(task(axes, lambda x, z: x*z/2)) is None
    assert fit(task(((0, 1.5), range(3)), f)) is None
    assert fit(task((range(1), range(3)), f)) is None
    assert fit(task((range(17), range(2)), f)) is None
    assert fit(task((range(7),)*3, lambda a, b, c: a*b*c)) is None
    assert fit(task(axes, f), max_bits=2) is None


@pytest.mark.parametrize("opts", [{"max_rank": 5}, {"max_degree": True}, {"max_bits": 2049},
                                  {"max_degree": -1}, {"unknown": 1}])
def test_limits_are_strict(opts):
    problem = task((range(3), range(3)), lambda x, z: x*z)
    with pytest.raises(ValueError):
        fit(problem, **opts)
    with pytest.raises(ValueError):
        fit_tensor(problem, budget=0, options={})
    assert not verify_tensor(problem, {}, options=opts)
