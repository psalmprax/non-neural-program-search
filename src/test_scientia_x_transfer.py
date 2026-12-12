from math import comb

from scientia_x import DiscoveryProblem, PolynomialDiscovery


def _learn_product():
    search = PolynomialDiscovery()
    task = DiscoveryProblem("volume", ("x", "z", "w"), ({"x": 2, "z": 3, "w": 5},), (30,))
    volume = ("mul", ("var", "x"), ("mul", ("var", "z"), ("var", "w")))
    assert search.solve(task, reference=volume).status == "VERIFIED_EQUIVALENT"
    return search


def test_symmetric_transfer_uses_one_binding_per_subset():
    search = _learn_product()
    names = tuple(f"x{i}" for i in range(18))
    task = DiscoveryProblem("volume", names, (dict.fromkeys(names, 3),), (27,))
    result = search.solve(task, max_nodes=1)
    assert result.remaining == comb(18, 3)
    assert result.attempts == result.remaining + len(names) + 3
    assert not result.truncated


def test_large_library_expansion_leaves_room_for_primitive_search():
    search = _learn_product()
    names = tuple(f"x{i}" for i in range(18))
    task = DiscoveryProblem("double", names, (dict.fromkeys(names, 3),), (6,))
    target = ("add", ("var", "x0"), ("var", "x0"))
    baseline = PolynomialDiscovery().solve(task, max_nodes=3, reference=target)
    budget = 2 * baseline.attempts
    result = search.solve(task, max_nodes=3, reference=target, budget=budget)
    assert result.status == baseline.status == "VERIFIED_EQUIVALENT"
    assert result.truncated and result.attempts == budget


def test_asymmetric_roles_survive_partial_symmetry():
    search = PolynomialDiscovery()
    names = ("x", "z", "w")
    task = DiscoveryProblem("product-offset", names, (dict(zip(names, (5, 7, 11))),), (46,))
    target = ("add", ("mul", ("var", "x"), ("var", "z")), ("var", "w"))
    assert search.solve(task, reference=target).status == "VERIFIED_EQUIVALENT"
    transfer = DiscoveryProblem("equal", names, (dict.fromkeys(names, 3),), (12,))
    result = search.solve(transfer, max_nodes=1)
    assert result.attempts == 9
    assert result.remaining == 3
    assert not result.truncated
