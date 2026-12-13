"""Exact inverse synthesis, transfer constraints and frozen evidence."""

from dataclasses import replace
from hashlib import sha256
import json

import pytest

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay


SIGNED = [(-11, -3), (-9, 2), (-7, -1), (3, -1), (-2, -3),
          (5, 4), (-5, -2), (7, -5), (8, 0), (11, 6)]
PEEL = {"procedures": [[["peel", 0], ["affine", 1]]], "expand": False}


def task(f, points=SIGNED, reference=None):
    def split(key, rows):
        return DiscoveryProblem(key, ("x", "z"), tuple(dict(x=x, z=z) for x, z in rows),
                                tuple(f(x, z) for x, z in rows))

    return split("fit", points), Evidence(split("held", [(4, 9), (-12, -8), (0, 7)]),
                                          reference=reference)


def solve(train, evidence, options=None, **limits):
    return discover(train, DiscoveryBudget(max_queries=0, **limits), evidence,
                    strategy="inverse", options=options)


def test_synthesizes_new_signed_factor_and_replays_its_procedure():
    x, z = ("var", "x"), ("var", "z")
    factor = ("add", ("mul", z, z), x)
    affine = ("sub", ("const", 3), ("mul", ("const", 4), z))
    reference = ("sub", ("mul", affine, factor), ("const", 7))
    train, evidence = task(lambda x, z: (x + z*z)*(3 - 4*z) - 7, reference=reference)
    assert solve(train, evidence, {"nodes": 3, "depth": 1}).status == "NO_FIT"
    result = solve(train, evidence, {"nodes": 5, "depth": 1})
    assert result.status == "VALIDATED" and result.validation["proof"] and not result.queries
    params = result.candidate["parameters"]
    assert params["procedure"] == [["peel", ["add", 0, ["mul", 1, 1]]], ["affine", 1]]
    assert params["coefficients"] == [-7, -4, 3] and params["reused_steps"] == 0
    assert replay(train, evidence, result.certificate, result.digest)
    # Rehash the forgery to exercise reconstruction beyond the outer digest.
    for key, wrong in (("coefficients", [-7, -4, 4]), ("procedure", PEEL["procedures"][0])):
        record = json.loads(result.certificate)
        record["candidate"]["parameters"][key] = wrong
        raw = json.dumps(record)
        assert not replay(train, evidence, raw, sha256(raw.encode()).hexdigest())


def test_replay_rederives_transfer_credit_and_exact_search_work():
    train, evidence = task(lambda x, z: x*(z+5) - 3)
    result = solve(train, evidence, PEEL)
    assert result.candidate["parameters"]["reused_steps"] == 2
    assert replay(train, evidence, result.certificate, result.digest)
    for changed in (0, 1, 999):
        record = json.loads(result.certificate)
        record["candidate"]["parameters"]["reused_steps"] = changed
        raw = json.dumps(record)
        assert not replay(train, evidence, raw, sha256(raw.encode()).hexdigest())
    for delta in (-1, 1):
        record = json.loads(result.certificate)
        record["candidate"]["work_bound"] += delta
        # Forge matching search and verifier totals while preserving the AST.
        record["trace"][0][1] += delta
        record["validation"]["work"] += delta * len(train.train_x)
        raw = json.dumps(record)
        assert not replay(train, evidence, raw, sha256(raw.encode()).hexdigest())


def test_non_coprime_signed_factors_require_a_unique_bounded_remainder():
    points = list(zip((6, -10, 15, -6, 10, -15), range(6)))
    train, evidence = task(lambda x, z: x*(2*z + 1) - 5, points)
    # The joint modulus is 30. Both -5 and 25 are within the default radius.
    assert solve(train, evidence, PEEL).status == "NO_FIT"
    narrow = dict(PEEL, radius=14)
    result = solve(train, evidence, narrow)
    assert result.status == "VALIDATED" and result.candidate["parameters"]["coefficients"] == [-5, 2, 1]
    assert ("inverse_transfers", 1) in result.trace
    assert solve(train, evidence, narrow, transfer_attempts=0).status == "NO_FIT"
    bad = replace(train, train_y=(*train.train_y[:-1], train.train_y[-1]+1))
    assert solve(bad, evidence, narrow).status == "NO_FIT"


def test_zero_rows_fix_shift_but_cannot_replace_four_informative_rows():
    points = [(0, z) for z in range(-6, 6)] + [(-3, 1), (2, 0), (5, -2), (-4, -1)]
    rule = lambda x, z: x*(7 - 3*z) + 11
    assert solve(*task(rule, points[:-1]), PEEL).status == "NO_FIT"
    train, evidence = task(rule, points)
    result = solve(train, evidence, PEEL)
    assert result.status == "VALIDATED" and result.candidate["parameters"]["coefficients"] == [11, -3, 7]
    conflict = replace(train, train_y=(11, 12, *train.train_y[2:]))
    assert solve(conflict, evidence, PEEL).status == "NO_FIT"


def test_sqrt_must_be_exact_and_shifted_holdout_cannot_repair_it():
    train, evidence = task(lambda x, z: (3*z + 17)**2)
    only = {"procedures": [[["sqrt"], ["affine", 1]]], "expand": False}
    result = solve(train, evidence, only)
    assert result.status == "VALIDATED" and result.candidate["parameters"]["reused_steps"] == 2
    for y in (-1, 65):
        assert solve(replace(train, train_y=(y, *train.train_y[1:])), evidence, only).status == "NO_FIT"
    shifted = replace(evidence.holdout, train_y=tuple(y+1 for y in evidence.holdout.train_y))
    rejected = solve(train, Evidence(shifted), only)
    assert rejected.status == "VALIDATION_FAILED" and rejected.certificate is None


def test_search_resource_limits_and_fixed_dataset():
    train, evidence = task(lambda x, z: 2*x + 5)
    tiny = solve(train, evidence, domain_work=1)
    assert tiny.status == "UNRESOLVED_BUDGET" and ("inverse_work", 1) in tiny.trace
    assert solve(train, evidence, max_coordinate=5).status == "RESOURCE_LIMIT"
    assert solve(train, evidence, max_bits=3).status == "RESOURCE_LIMIT"
    assert solve(train, evidence, verifier_work=1).status == "VERIFIER_LIMIT"
    with pytest.raises(ValueError, match="fixed dataset"):
        discover(train, DiscoveryBudget(), evidence, strategy="inverse", oracle=lambda row: 0)


@pytest.mark.parametrize("recipe", [
    [], [["affine", True]], [["affine", 2]], [["sqrt"]],
    [["peel", ["div", 0, 1]], ["affine", 1]], [["sqrt"]]*5 + [["affine", 0]],
])
def test_malformed_transfers_are_rejected_before_free_search(recipe):
    result = solve(*task(lambda x, z: 2*x + 5), {"procedures": [recipe]})
    assert result.status == "INVALID_EVIDENCE" and result.certificate is None
