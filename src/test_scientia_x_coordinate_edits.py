from dataclasses import replace
from itertools import repeat

import pytest

from scientia_x import (
    DiscoveryBudget, DiscoveryProblem, Evidence, OperationMemory, discover, replay,
)
from scientia_x._coordinate_edits import EDITS, variants
from scientia_x.discovery import _execute

pytestmark = pytest.mark.fork_worker  # needs a single-threaded process; see conftest.py


X, Y, Z = (("var", n) for n in "xyz")
NAMES = ("x", "y")


def test_proven_operation_is_edited_alongside_novel_raw_coordinates(tmp_path):
    memory = OperationMemory(tmp_path / "source.sqlite")
    t = ("var", "t")
    square = ("mul", t, t)
    memory.record("square", square, variables=("t",), reference=("add", square, ("const", 0)))
    xx, yy = ("mul", X, X), ("mul", Y, Y)
    assert list(variants(NAMES, memory, "identity", 8)) == [xx, yy]
    assert list(variants(NAMES, memory, "mul", 3)) == [
        ("mul", xx, X), ("mul", X, Y), ("mul", xx, Y)]
    first = next(variants(NAMES, memory, "cube_add", 1))
    assert _execute(first, {"x": 2, "y": 5}) == 2**6 + 2
    assert len(memory.operations) == 1


def test_novel_multiplication_and_noncommutative_edits():
    assert list(variants(NAMES, None, "identity", 1)) == []
    assert list(variants(NAMES, None, "mul", 8)) == [("mul", X, Y)]
    assert list(variants(NAMES, None, "sub", 8)) == [("sub", X, Y), ("sub", Y, X)]
    for edit, power in (("square_add", 2), ("cube_add", 3)):
        results = list(variants(NAMES, None, edit, 8))
        assert [_execute(expr, {"x": 2, "y": 5}) for expr in results] == [
            2**power + 5, 5**power + 2]


def test_aliased_symmetric_products_are_emitted_once(tmp_path):
    memory = OperationMemory(tmp_path / "source.sqlite")
    product = ("mul", X, Y)
    memory.record("product", product, variables=NAMES, reference=("mul", Y, X))
    candidates = list(variants((*NAMES, "z"), memory, "mul", 64))
    # Three raw pairs, six products with a repeated variable, one xyz.
    assert len(candidates) == 10
    assert ("mul", product, Z) in candidates
    assert ("mul", ("mul", Y, Z), X) not in candidates


def test_oversize_compositions_and_repeated_bindings_are_bounded():
    class Library:
        visits = 0

        def _instances(self, names):
            term = X
            for _ in range(5):
                term = ("mul", term, term)  # 63 nodes
            for op in repeat(term):
                self.visits += 1
                assert self.visits <= 4
                yield op

    for edit in EDITS:
        library = Library()
        results = list(variants(NAMES, library, edit, 4))
        assert library.visits == 4
        if edit == "identity":
            assert len(results) == 1
        else:
            assert results == list(variants(NAMES, None, edit, 4))


@pytest.mark.parametrize("names, edit, limit", [
    ((), "add", 1), (("x", "x"), "add", 1), ((" ",), "add", 1),
    (tuple(map(str, range(17))), "mul", 1), (NAMES, "unknown", 1),
    (NAMES, "identity", 0), (NAMES, "mul", 257), (NAMES, "add", True),
])
def test_invalid_coordinate_request(names, edit, limit):
    with pytest.raises(ValueError):
        list(variants(names, None, edit, limit))


@pytest.fixture
def nonlinear_task(tmp_path):
    memory = OperationMemory(tmp_path / "source.sqlite")
    square = ("mul", X, X)
    memory.record("square", square, variables=("x",), reference=square)

    def sample(key, points):
        return DiscoveryProblem(key, NAMES, tuple(dict(x=x, y=y) for x, y in points),
                                tuple(x**4*y**2 + 5 for x, y in points), target_name="f")

    # Equal x and equal xy pairs eliminate x³ and xy before x²y succeeds.
    train = sample("train", [(1, 2), (1, 3), (2, 1), (2, 2), (3, 1), (-1, 4)])
    test = sample("test", [(4, -2), (-3, 3)])
    ref = ("add", ("mul", ("mul", square, square), ("mul", Y, Y)), ("const", 5))
    return train, Evidence(test, reference=ref), memory


def test_coordinate_edit_proves_nonlinear_identity_and_replays_without_library(nonlinear_task):
    train, evidence, memory = nonlinear_task
    budget = DiscoveryBudget(max_queries=0, transfer_attempts=3)
    baseline = discover(train, budget, evidence, strategy="rdte", library=memory)
    assert baseline.status == "NO_FIT" and baseline.candidate is None
    result = discover(train, budget, evidence, strategy="rdte", library=memory,
                      options={"edits": ["mul"]})
    assert result.status == "VALIDATED" and result.validation["proof"]
    assert result.candidate["parameters"]["edit"] == "mul"
    assert ("coordinate_trials", 3) in result.trace and result.queries == 0
    assert replay(train, evidence, result.certificate, result.digest)
    assert not replay(train, replace(evidence, reference=None), result.certificate, result.digest)


def test_edit_cap_invalid_order_and_holdout_rejection(nonlinear_task):
    train, evidence, memory = nonlinear_task

    def run(edits, attempts=3, final=evidence):
        return discover(train, DiscoveryBudget(transfer_attempts=attempts), final,
                        strategy="rdte", options={"edits": edits}, library=memory)

    for cap in (0, 2):
        short = run(["mul"], cap)
        assert short.status == "NO_FIT" and ("coordinate_trials", cap) in short.trace
    for bad in (["unknown"], ["mul", "mul"], "mul"):
        assert run(bad).status == "INVALID_EVIDENCE"
    wrong = replace(evidence.holdout, train_y=(0, 0))
    rejected = run(["mul"], final=Evidence(wrong))
    assert rejected.status == "VALIDATION_FAILED"
    assert rejected.candidate is None and rejected.certificate is None
