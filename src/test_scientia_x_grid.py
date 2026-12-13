import pytest

from scientia_x._grid import points, recover
from scientia_x.proposers import evaluate_expression, expression_depth
from scientia_x.verification import verify_polynomial_equivalence


def test_centered_grid_and_preflight_caps():
    assert points(2, 2, cap=6) == ((-1, -1), (0, -1), (-1, 0), (1, -1), (0, 0), (-1, 1))
    assert points(1, 8, cap=9) == tuple((n,) for n in range(-4, 5))
    for w, d, cap in ((2, 2, 5), (64, 8, 256), (65, 1, 256), (1, 9, 20),
                      (1, 2, 257), (False, 1, 12)):
        with pytest.raises(ValueError):
            points(w, d, cap=cap)


def test_recover_mixed_powers_with_signed_coefficients():
    names = ("x", "z", "w")
    values = {(x, z, w): 7*x**2*z**2 - w + 11 for x, z, w in points(3, 4, cap=35)}
    values[(9, 10, 11)] = 0  # Off-grid evidence belongs to the caller.
    program = recover(names, 4, values, max_bits=32)
    xz = ("mul", ("var", "x"), ("var", "z"))
    reference = ("add", ("mul", ("const", 7), ("mul", xz, xz)),
                 ("sub", ("const", 11), ("var", "w")))
    proof = verify_polynomial_equivalence(program, reference, variables=names)
    assert proof.status == "VERIFIED_EQUIVALENT"


def test_bounded_depth_for_wide_and_high_degree_models():
    names = tuple(f"x{i}" for i in range(64))
    data = {x: 5 + sum(x) for x in points(64, 1, cap=65)}
    program = recover(names, 1, data, max_bits=8)
    assert expression_depth(program) <= 9
    assert evaluate_expression(program, dict.fromkeys(names, -3)) == 5 - 3*64
    data = {(x,): x**8 - 7*x**3 for x, in points(1, 8, cap=9)}
    program = recover(("x",), 8, data, max_bits=32)
    assert evaluate_expression(program, {"x": -7}) == (-7)**8 - 7*(-7)**3


def test_invalid_data_and_bit_limits():
    assert recover(("x",), 0, {(0,): 0}, max_bits=1) == ("const", 0)
    assert recover(("x",), 2, {(-1,): 0, (0,): 0, (1,): 1}, max_bits=2) is None
    assert recover(("x",), 1, {(0,): 1}, max_bits=1) is None
    assert recover(("x",), 0, {(0,): True}, max_bits=1) is None
    with pytest.raises(OverflowError, match="difference"):
        recover(("x",), 1, {(0,): -3, (1,): 3}, max_bits=2)
    with pytest.raises(OverflowError, match="label"):
        recover(("x",), 0, {(0,): 4}, max_bits=2)
    with pytest.raises(OverflowError, match="coordinate"):
        recover(("x",), 4, {}, max_bits=1)
    with pytest.raises(ValueError):
        recover(("x", "x"), 1, {}, max_bits=32)
