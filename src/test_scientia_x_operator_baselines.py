from itertools import product
from pathlib import Path
import runpy

import pytest

from scientia_x import DiscoveryProblem


BASE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/operator_baselines.py"))


def problem(points, law):
    names = tuple("abc"[:len(points[0])])
    return DiscoveryProblem("fit", names, tuple(dict(zip(names, p)) for p in points),
                            tuple(law(*p) for p in points))


def test_dense_reconstructs_large_integer_polynomials_exactly():
    def law(a, b, c):
        return 2**53 - 11 + a*b - 2*c*c

    training = problem(list(product(range(3), repeat=3)), law)
    assert BASE["dense"](training, (dict(c=3, a=-2, b=5),)) == [law(-2, 5, 3)]


def test_dense_abstains_on_nonunique_or_inconsistent_fits():
    collinear = problem([(i, i) for i in range(10)], lambda a, b: a+b)
    nonlinear = problem(list(product(range(4), repeat=2)), lambda a, b: a**3*b**3)
    for training in (collinear, nonlinear):
        assert BASE["dense"](training, (dict(a=3, b=4),)) is None


def test_dense_preserves_rational_coefficients_without_rounding():
    training = problem(list(product(range(0, 8, 2), range(3))), lambda a, b: a//2+b)
    assert BASE["dense"](training, (dict(a=8, b=-1),)) == [3]
    assert BASE["dense"](training, (dict(a=7, b=-1),)) is None


def test_finite_codebook_recovers_encoded_laws_and_rejects_gaps():
    def code(t):
        return t**5 - t**2 + 5*t - 3

    demo = problem([(2*i,) for i in range(10)], code)
    tables = BASE["compile_tables"]([demo])
    assert tables == [[code(i) for i in range(1025)]]
    points = list(product(range(5), range(4)))
    train = problem(points, lambda a, b: code(a*b+b))
    predict = BASE["lookup_dense"]
    assert predict(train, (dict(a=8, b=3), dict(a=31, b=32)), tables) == [code(27), code(1024)]
    assert predict(train, (dict(a=32, b=32),), tables) is None
    shifted = problem(points, lambda a, b: code(a*b+b)+1)
    assert predict(shifted, (dict(a=2, b=2),), tables) is None


def test_finite_codebook_rejects_ambiguous_decoding_and_bad_limits():
    demo = problem([(i,) for i in range(10)], lambda t: (t-4)**2)
    assert BASE["compile_tables"]([demo]) == []
    with pytest.raises(ValueError):
        BASE["compile_tables"]([], limit=1025)


def test_optional_gp_exact_fit_and_abstention():
    pytest.importorskip("gplearn")
    points = list(product(range(-2, 4), range(-1, 2)))
    inputs = (dict(b=-4, a=10),)
    assert BASE["gp"](problem(points, lambda a, b: a+b), inputs) == [6]
    # Identical inputs with different labels cannot be fit by any deterministic tree.
    conflicting = DiscoveryProblem("bad", ("a", "b"), (dict(a=1, b=3),)*2, (0, 1))
    assert BASE["gp"](conflicting, inputs) is None
