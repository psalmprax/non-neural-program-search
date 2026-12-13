"""Arithmetic maps must agree with the observations in the integer domain."""

import json
from dataclasses import replace
from math import gcd, lcm

import pytest

from scientia_x._rdte_arithmetic import fit_arithmetic, verify_arithmetic
from scientia_x.proposers import DiscoveryProblem


def sample(xs, fn):
    names = ("x", "z")[:len(xs[0])]
    return DiscoveryProblem("arithmetic", names, tuple(dict(zip(names, x)) for x in xs),
                            tuple(fn(*x) for x in xs))


def test_coefficients_across_changing_prime_support_and_heldout_primes():
    def function(x, z):
        return 84 * x**3 * z**2

    train = sample([(6, 12), (9, 8), (14, 3), (2, 5), (3, 10)], function)
    model = fit_arithmetic(train, budget=4096)
    assert model.family == "prime_exponents"
    params = json.loads(json.dumps(model.parameters))
    assert params == dict(names=["x", "z"], kind="monomial", coefficient=84, exponents=[3, 2])
    assert verify_arithmetic(train, params)
    assert model.predict({"x": 17, "z": 19}) == function(17, 19)
    assert not verify_arithmetic(train, dict(params, coefficient=42))
    assert not verify_arithmetic(train, dict(params, exponents=[3, 1]))
    assert not verify_arithmetic(train, dict(params, exponents=[3, True]))
    assert not verify_arithmetic(train, params, options={"max_exponent": 2})
    altered = replace(train, train_y=train.train_y[:-1] + (train.train_y[-1] + 1,))
    assert not verify_arithmetic(altered, params)
    assert fit_arithmetic(altered, budget=4096) is None
    reordered = replace(train, train_x=train.train_x[::-1], train_y=train.train_y[::-1])
    assert fit_arithmetic(reordered, budget=model.work_used) == model
    assert fit_arithmetic(train, budget=model.work_used - 1) is None


@pytest.mark.parametrize("kind,fn", [("gcd", gcd), ("lcm", lcm)])
def test_extrema_of_valuations(kind, fn):
    train = sample([(12, 18), (6, 4), (9, 5), (25, 15)], fn)
    model = fit_arithmetic(train, budget=500)
    assert model.parameters["kind"] == kind
    assert verify_arithmetic(train, model.parameters)
    assert model.predict({"z": 2**3 * 7, "x": 2**2 * 11}) == fn(56, 44)
    assert not verify_arithmetic(train, dict(model.parameters, kind="radical"))


@pytest.mark.parametrize("kind,ys,expected", [
    ("radical", [1, 2, 6, 6, 10], 77),
    ("squarefree_part", [1, 1, 3, 2, 10], 11),
])
def test_unary_maps_have_independent_integer_checks(kind, ys, expected):
    train = sample([(1,), (4,), (12,), (18,), (1000,)], lambda x: x)
    train = replace(train, train_y=ys)
    model = fit_arithmetic(train, budget=500)
    assert model.parameters["kind"] == kind
    assert verify_arithmetic(train, model.parameters)
    assert model.predict({"x": 7**2 * 11}) == expected
    # A non-squarefree prediction can still divide the input.
    assert not verify_arithmetic(replace(train, train_y=[1, 4, *ys[2:]]), model.parameters)
    with pytest.raises(ValueError, match="exhausted"):
        model.predict({"x": 2**31 - 1})


def test_ambiguous_inconsistent_and_noninteger_data_abstain():
    for train in (
        sample([(x, x) for x in range(1, 5)], lambda x, z: x*z),
        sample([(1,), (8,), (27,)], lambda x: {1: 1, 8: 2, 27: 3}[x]),
        sample([(2,), (4,), (6,)], lambda x: x/2),
        sample([(1,), (2,), (3,)], lambda x: 6/x),
        sample([(1,), (2,), (3,)], lambda x: x+0.5),
        sample([(0,), (2,), (3,)], lambda x: 1),
        sample([(1,), (2,), (3,)], lambda x: -x),
        sample([(1,), (2**53,)], lambda x: x),
    ):
        assert fit_arithmetic(train, budget=4096) is None


def test_factor_and_exponent_caps_fail_closed():
    train = sample([(1,), (2,)], lambda x: x**52)
    model = fit_arithmetic(train, budget=4096)
    assert model.predict({"x": 2}) == 2**52
    for row in ({"x": 3}, {"x": 1.2}, {"x": True}, {"x": 0}, {"x": -2}, {}, {"x": 2, "z": 3}):
        with pytest.raises(ValueError):
            model.predict(row)
    for options in ({"max_bits": 52}, {"max_exponent": 51}):
        assert fit_arithmetic(train, budget=4096, options=options) is None
    prime = sample([(1,), (2**31 - 1,)], lambda x: x)
    assert fit_arithmetic(prime, budget=10**9) is None
    assert fit_arithmetic(train, budget=1) is None
    for changes in ({"budget": True}, {"budget": 0}, {"options": {"max_bits": 54}},
                    {"options": {"max_exponent": True}}, {"options": {"unknown": 2}}):
        with pytest.raises(ValueError):
            fit_arithmetic(train, **{"budget": 100, **changes})
