from contextlib import closing
from hashlib import sha256
import json
import sqlite3

import pytest

from scientia_x import DiscoveryProblem, PolynomialDiscovery
from scientia_x.operation_memory import OperationMemory


X = ("var", "x")
SQUARE = ("mul", X, X)


def test_save_only_proofs_and_restore_into_search(tmp_path):
    path = tmp_path / "memory.db"
    engine = OperationMemory(path)
    task = DiscoveryProblem("gain", ("x",), ({"x": 0},), (0,))
    target = ("mul", ("const", 7), SQUARE)
    result = engine.solve_sparse(task, oracle=lambda r: 7*r["x"]**2)
    assert result.status == "CONSISTENT" and not OperationMemory(path).operations
    assert engine.solve_sparse(task, oracle=lambda r: 7*r["x"]**2,
                               reference=target).status == "VERIFIED_EQUIVALENT"
    fresh = OperationMemory(path)
    assert fresh.operations == engine.operations
    test = DiscoveryProblem("new", ("u",), ({"u": -3},), (63,))
    u = ("var", "u")
    result = fresh.solve(test, reference=("mul", ("mul", u, u), ("const", 7)), max_nodes=1)
    assert result.status == "VERIFIED_EQUIVALENT" and result.evaluate({"u": 6}) == 252


def test_invent_shared_offset_from_distinct_subexpressions(tmp_path):
    path = tmp_path / "memory.db"
    engine = OperationMemory(path)
    for name, shift, scale in (("x", 3, 5), ("u", 11, 7)):
        variable = ("var", name)
        square = ("mul", variable, variable)
        operation = ("mul", ("add", square, ("const", shift)), ("const", scale))
        reference = ("add", ("mul", ("const", scale), square), ("const", shift*scale))
        for _ in range(2):
            engine.record(name, operation, variables=(name,), reference=reference)
        if name == "x":
            assert not engine.inventions
    a = ("var", "arg0")
    template = ("add", ("mul", a, a), ("var", "arg1"))
    warm = OperationMemory(path)
    assert warm.inventions[template] == ("u", "x")
    task = DiscoveryProblem("gain", ("pressure", "bias"),
                            ({"pressure": 4, "bias": -2},), (14,))
    assert PolynomialDiscovery().solve(task, max_nodes=1).status == "NO_FIT"
    result = warm.solve(task, max_nodes=1)
    assert result.status == "CONSISTENT"
    assert result.evaluate({"pressure": -9, "bias": -20}) == 61


def test_bad_proof_conflict_and_unsupported_rejected_atomically(tmp_path):
    path = tmp_path / "memory.db"
    engine = OperationMemory(path)
    engine.record("square", SQUARE, variables=("x",), reference=SQUARE)
    for program, reference in (
        (SQUARE, X), (("div", SQUARE, X), X), (("mul", SQUARE, X), ("mul", X, SQUARE)),
        (("mul", X, ("const", 2**256)), SQUARE)
    ):
        with pytest.raises(ValueError):
            engine.record("square", program, variables=("x",), reference=reference)
    assert len(engine.operations) == 1
    assert OperationMemory(path).operations == engine.operations


@pytest.mark.parametrize("rehash", [True, False])
def test_corrupt_rows_are_never_loaded(tmp_path, rehash):
    path = tmp_path / "memory.db"
    OperationMemory(path).record("square", SQUARE, variables=("x",), reference=SQUARE)
    with closing(sqlite3.connect(path)) as db, db:
        data, = db.execute("SELECT payload FROM proofs").fetchone()
        row = json.loads(data)
        row[3] = X
        data = json.dumps(row, separators=(",", ":"))
        digest = sha256(data.encode()).hexdigest() if rehash else "corrupted"
        db.execute("UPDATE proofs SET payload=?, digest=?", (data, digest))
    with pytest.raises(ValueError, match="verification|checksum"):
        OperationMemory(path)
