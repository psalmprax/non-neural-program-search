"""End-to-end tests for derived coordinates, exact proofs and transfer."""

from dataclasses import replace
from fractions import Fraction
from itertools import product

import pytest

from scientia_x import (
    DiscoveryBudget, DiscoveryProblem, Evidence, OperationMemory, SealedHoldout, discover, replay,
)
from scientia_x import rdte

pytestmark = pytest.mark.fork_worker  # needs a single-threaded process; see conftest.py


def task(tag, points, f, names=("x", "z")):
    return DiscoveryProblem(tag, names, tuple(dict(zip(names, pt)) for pt in points),
                            tuple(f(*pt) for pt in points))


def sample(f, width=3):
    return [(pt, f(*pt)) for pt in rdte.design(width)]


def test_recover_exact_direction_and_check_kernel_independently():
    def law(a, b, c):
        return 2*(31*a - 5*b + 31*c)**3 - 1
    rows = sample(law)
    report = rdte.recover(rows)
    assert report["direction"] == [31, -5, 31]
    assert report["coefficients"] == ["-1", "0", "0", "2"]
    assert report["invariants"]["swaps"] == [[0, 2]]
    for dx in report["invariants"]["lifted_kernel"]:
        assert law(*dx) == law(0, 0, 0)
    evaluation = [((3, 5, 7), law(3, 5, 7))]
    assert rdte.verify(report, rows, evaluation) == "EVALUATION_MATCH"
    assert rdte.verify(report, rows, [((3, 5, 7), 0)]) == "EVALUATION_MISMATCH"
    with pytest.raises(ValueError, match="disjoint"):
        rdte.verify(report, rows, rows)
    report["invariants"]["swaps"] = []
    with pytest.raises(ValueError, match="invalid"):
        rdte.verify(report, rows, evaluation)


def test_constant_data_cannot_identify_a_coordinate():
    report = rdte.recover(sample(lambda *args: 2))
    assert report["status"] == "AMBIGUOUS" and report["direction"] is None


def test_reject_exponent_notation_before_fraction_parsing():
    rows = sample(lambda x, y, z: x+y+z)
    report = rdte.recover(rows)
    report["coefficients"][0] = "1e1000000000"
    with pytest.raises(ValueError, match="invalid"):
        rdte.verify(report, rows, [((7, 8, 9), 24)])


def test_axis_agreement_does_not_hide_mixed_obstruction():
    rows = sample(lambda a, b, c: (3*a - 7*b + c)**3 + a*b*c)
    assert rdte.recover(rows[:-2])["status"] == "UNSUPPORTED"
    report = rdte.recover(rows)
    assert report["status"] == "INCONSISTENT"
    witness = report["obstruction"]
    assert witness["point"] == [1, 1, 1]
    assert Fraction(witness["predicted"]) == witness["observed"] - 1


@pytest.mark.parametrize("p", [1, 2, 3])
def test_composed_powers_and_even_outer_sign_resolution(p):
    rows = sample(lambda x, z: (4*x**p-7*z**p)**2+11, 2)
    result = rdte.recover(rows, powers=[1, 2, 3])
    assert result["power"] == p and result["direction"] == [4, -7]
    assert result["invariants"]["sign_flips"] == (p == 2)


@pytest.mark.parametrize("p", [1, 2, 3])
def test_single_active_axis_distinguishes_lifts_without_extra_queries(p):
    probes = rdte.design(4)
    assert len(probes) == 15
    for axis in range(4):
        rows = []
        for point in probes:
            t = 7 * point[axis]**p
            rows.append((point, 3*t**3 + 7*t**2 + t - 5))
        report = rdte.recover(rows, powers=(1, 2, 3))
        assert report["status"] == "CONSISTENT" and report["power"] == p
        assert report["direction"] == [int(axis == i) for i in range(4)]


def test_ambiguous_mixed_data_and_resource_abstention():
    # The last axis never occurs with another axis in the remaining mixed row.
    rows = sample(lambda x, z, t: (x+2*z+3*t)**2)
    report = rdte.recover(rows[:-2] + [((1, 1, 0), 9)])
    assert report["status"] == "AMBIGUOUS" and report["direction"] is None
    assert rdte.recover(rows, budget=3)["status"] == "UNRESOLVED_BUDGET"
    assert rdte.recover(rows, max_bits=2)["status"] == "RESOURCE_LIMIT"
    with pytest.raises(ValueError):
        rdte.recover(rows, powers=[1, True])
    with pytest.raises(ValueError):
        rdte.recover(rows + [rows[0]])


def test_query_plan_protects_reserved_rows_and_replays_without_oracle():
    def f(x, z):
        return (3*x*x - 7*z*z)**3 + 2
    train = task("fresh", [(0, 0)], f)
    test = task("test", [(2, 4), (5, 3)], f)
    budget = DiscoveryBudget(max_queries=8)
    def run(test, budget, **kwargs):
        return discover(train, budget, Evidence(test), strategy="rdte",
                        oracle=lambda r: f(**r), **kwargs)
    result = run(test, budget)
    assert result.status == "VALIDATED" and result.queries == 8
    assert result.candidate["parameters"]["transformation"]["power"] == 2
    assert replay(train, Evidence(test), result.certificate, result.digest)
    for result, reason in [
        (run(test, replace(budget, max_queries=7)), "QUERY_LIMIT"),
        (run(test, replace(budget, max_coordinate=2)), "RESOURCE_LIMIT"),
        (run(task("test", [(1, 1)], f), budget), "RESERVED_INPUT"),
        (run(test, budget, options={"powers": [0]}), "INVALID_EVIDENCE"),
    ]:
        assert result.status == reason and result.queries == 0


def _curriculum():
    def f(x, z):
        return x + 3*z
    ref = ("add", ("var", "x"), ("mul", ("const", 3), ("var", "z")))
    for i in range(3):
        points = rdte.design(2) if not i else [(x, x-1) for x in range(-2, 5)]
        train = task(f"source-{i}", points, f)
        test = task("test", [(9, -3), (-7, 1)], f)
        yield train, Evidence(test, reference=ref)
        ref = ("add", ("mul", ref, ref), ("const", 2))
        f = lambda x, z, old=f: old(x, z)**2 + 2


def test_generations_require_proof_and_reopen_from_disk(tmp_path):
    path = tmp_path / "memory.sqlite"
    curriculum = tuple(_curriculum())
    first, second, third = curriculum
    memory = OperationMemory(path)
    train, evidence = first
    unproved = replace(evidence, reference=None)
    result = discover(train, DiscoveryBudget(), unproved, strategy="rdte")
    with pytest.raises(ValueError, match="proof"):
        rdte.remember(memory, train, unproved, result)
    assert not memory.operations
    rdte.learn_sequence(memory, [first])
    train, evidence = third
    blocked = discover(train, DiscoveryBudget(), evidence, strategy="rdte", library=memory)
    assert blocked.status != "VALIDATED"
    reports = rdte.learn_sequence(OperationMemory(path), [second, third])
    assert len(OperationMemory(path).source_info) == 3
    for (train, evidence), report in zip((second, third), reports):
        assert report.candidate["family"] == "composition"
        assert report.validation["proof"]
        assert replay(train, evidence, report.certificate, report.digest)
    with pytest.raises(ValueError, match="source IDs"):
        rdte.learn_sequence(OperationMemory(path), [first])


def test_false_identity_cannot_enter_memory(tmp_path):
    train, evidence = next(_curriculum())
    wrong = replace(evidence, reference=("const", 1))
    memory = OperationMemory(tmp_path / "mem.sqlite")
    result, = rdte.learn_sequence(memory, [(train, wrong)])
    assert result.status != "VALIDATED" and not memory.operations


def test_radical_keeps_distinct_primes_in_abc_triple():
    train = DiscoveryProblem("rad", ("x",), tuple({"x": x} for x in (1, 4, 12, 18, 1000)),
                             (1, 2, 6, 6, 10))
    test = DiscoveryProblem("abc", ("x",), ({"x": 1*80*81},), (2*3*5,))
    with SealedHoldout(test) as grader:
        result = discover(train, DiscoveryBudget(), Evidence(grader), strategy="prime_exponents")
    assert result.candidate["parameters"]["kind"] == "radical"
    assert result.validation["predictions"] == [30]
    assert replay(train, Evidence(test), result.certificate, result.digest)


def test_tensor_factorization_and_heldout_replay():
    def f(x, z):
        return (x+3)*(z-2) + x*x*z*z
    train = task("matrix", tuple(product(range(4), repeat=2)), f)
    evidence = Evidence(task("test", [(4, -3), (10, 5)], f))
    result = discover(train, DiscoveryBudget(), evidence, strategy="tensor_factorization")
    assert result.candidate["parameters"]["rank"] == 2
    assert replay(train, evidence, result.certificate, result.digest)
    limited = discover(train, DiscoveryBudget(), evidence, strategy="tensor_factorization",
                       options={"max_rank": 1})
    assert limited.status == "NO_FIT"


def test_rdte_facade_preserves_exact_solver_and_rejects_modified_proof(tmp_path):
    import json
    from scientia_x import api, _rdte_core

    for name in ('design', 'recover', 'verify', 'propose', 'check_candidate'):
        assert getattr(rdte, name) is getattr(_rdte_core, name)
    assert api.rdte is _rdte_core
    train, evidence = next(_curriculum())
    memory = OperationMemory(tmp_path / 'admission.sqlite')
    report = discover(train, DiscoveryBudget(), evidence, strategy='rdte')
    assert report.status == 'VALIDATED' and report.validation['proof']
    assert replay(train, evidence, report.certificate, report.digest)

    # Recomputing a digest cannot validate a modified proof receipt.
    changed = json.loads(report.certificate)
    changed['validation']['proof'] = '0' * 64
    invalid = replace(report, certificate=json.dumps(changed, sort_keys=True))
    assert invalid.digest != report.digest
    assert not replay(train, evidence, invalid.certificate, invalid.digest)
    with pytest.raises(ValueError, match='proof'):
        rdte.remember(memory, train, evidence, invalid)
    assert not memory.operations and not memory.source_info

    rdte.remember(memory, train, evidence, report)
    assert train.problem_id in memory.source_info
