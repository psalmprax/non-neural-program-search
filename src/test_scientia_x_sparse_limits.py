import pytest

from scientia_x import DiscoveryProblem, PolynomialDiscovery


ZERO = DiscoveryProblem("zero", ("x",), ({"x": 0},), (0,))
PAIR = DiscoveryProblem("pair", ("x", "z"), ({"x": 0, "z": 0},), (0,))


@pytest.mark.parametrize("bounds", [{"max_coordinate": 3}, {"max_bits": 2}])
def test_probe_limits_are_checked_before_calling_oracle(bounds):
    seen = []

    def observe(row):
        seen.append(row)
        return 0

    result = PolynomialDiscovery().solve_sparse(PAIR, oracle=observe, **bounds)
    assert result.status == "RESOURCE_LIMIT" and result.truncated
    assert result.program is result.proof is None
    assert seen == [{"x": 1, "z": 1}, {"x": 2, "z": 3}]
    assert [o.point for o in result.observations] == [(1, 1), (2, 3)]


def test_oversized_measurement_is_charged_once_and_never_taught():
    search = PolynomialDiscovery()
    value = -(2**80)
    result = search.solve_sparse(ZERO, oracle=lambda r: value, max_bits=80,
                                 reference=("mul", ("const", value), ("var", "x")))
    assert result.status == "RESOURCE_LIMIT" and result.attempts == 0
    assert result.program is None and not search.operations
    sample, = result.observations
    assert sample.value == value and sample.point == (1,)


def test_fraction_numerators_are_bounded_even_when_all_samples_fit():
    # 2, 5, 13, 35 each fit in six bits. Elimination needs (5/2) * (-13).
    search = PolynomialDiscovery()
    target = ("add", ("var", "x"), ("var", "z"))

    def run(bits):
        return search.solve_sparse(PAIR, oracle=lambda r: r["x"] + r["z"],
                                   max_terms=2, max_bits=bits, reference=target)

    blocked = run(6)
    assert blocked.status == "RESOURCE_LIMIT" and not search.operations
    assert [o.value for o in blocked.observations] == [2, 5, 13, 35]
    assert run(7).status == "VERIFIED_EQUIVALENT"


def test_off_path_replay_and_initial_data_obey_bit_limits():
    search = PolynomialDiscovery()
    task = DiscoveryProblem("off-path", ("x",), ({"x": 15},), (1,))
    blocked = search.solve_sparse(task, max_bits=3, oracle=lambda _: pytest.fail())
    assert blocked.status == "RESOURCE_LIMIT" and not blocked.observations
    result = search.solve_sparse(task, max_bits=4, oracle=lambda r: r["x"]**2)
    assert result.status == "RESOURCE_LIMIT" and len(result.observations) == 2


def test_degree_ceiling_does_not_force_large_arithmetic_for_small_solution():
    result = PolynomialDiscovery().solve_sparse(
        ZERO, oracle=lambda r: r["x"], max_degree=64, max_bits=2, max_coordinate=2,
        reference=("var", "x"))
    assert result.status == "VERIFIED_EQUIVALENT"


@pytest.mark.parametrize("name", ["max_coordinate", "max_bits"])
@pytest.mark.parametrize("value", [True, -1, 0, 3.5])
def test_limits_must_be_positive_integers(name, value):
    with pytest.raises(ValueError):
        PolynomialDiscovery().solve_sparse(ZERO, **{name: value})
