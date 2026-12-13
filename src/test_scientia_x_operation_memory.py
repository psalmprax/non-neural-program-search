from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import sqlite3

import pytest

from scientia_x import DiscoveryProblem, PolynomialDiscovery
from scientia_x.operation_memory import OperationMemory, SCHEMA_VERSION, TransferStats
from scientia_x.verification import verify_polynomial_equivalence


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


@pytest.mark.parametrize("version", [0, 1])
def test_legacy_proofs_migrate_only_after_full_replay(tmp_path, version):
    path = tmp_path / "memory.db"
    proof = verify_polynomial_equivalence(SQUARE, SQUARE, variables=("x",))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(f"PRAGMA user_version={version}")
        db.execute("CREATE TABLE proofs (source TEXT PRIMARY KEY, payload TEXT, digest TEXT)")
        for source, digest in (("a", proof.certificate_digest), ("b", "invalid")):
            data = json.dumps([source, ["x"], SQUARE, SQUARE, digest], separators=(",", ":"))
            db.execute("INSERT INTO proofs VALUES (?,?,?)",
                       (source, data, sha256(data.encode()).hexdigest()))
    with pytest.raises(ValueError, match="proof replay"):
        OperationMemory(path)
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("PRAGMA user_version").fetchone() == (version,)
        data, = db.execute("SELECT payload FROM proofs WHERE source='a'").fetchone()
        assert len(json.loads(data)) == 5
        db.execute("DELETE FROM proofs WHERE source='b'")
    info = OperationMemory(path).source_info["a"]
    assert info.domain == "unspecified" and info.certificate_digest == proof.certificate_digest
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION + 1}")
    with pytest.raises(ValueError, match="version"):
        OperationMemory(path)


def test_replay_recomputes_symmetry_before_reuse(tmp_path):
    path = tmp_path / "memory.db"
    engine = OperationMemory(path)
    product = ("mul", X, ("var", "y"))
    engine.record("area", product, variables=("x", "y"), reference=product, domain="geometry")
    info = OperationMemory(path).source_info["area"]
    assert info.domain == "geometry" and info.symmetric_roles == (("x", "y"),)
    assert info.checker_id and info.certificate_digest
    with closing(sqlite3.connect(path)) as db, db:
        row = json.loads(db.execute("SELECT payload FROM proofs").fetchone()[0])
        row[6] = [["x"], ["y"]]
        data = json.dumps(row, separators=(",", ":"))
        db.execute("UPDATE proofs SET payload=?, digest=?", (data, sha256(data.encode()).hexdigest()))
    with pytest.raises(ValueError, match="proof replay"):
        engine.solve(DiscoveryProblem("test", ("x",), ({"x": 1},), (1,)))


def test_development_trials_rank_by_family_and_cost(tmp_path):
    path = tmp_path / "memory.db"
    engine = OperationMemory(path, family="waves")
    for source, expr in (("a", SQUARE), ("b", ("add", X, X)), ("c", ("sub", X, ("const", 1)))):
        engine.record(source, expr, variables=("x",), reference=expr)
    for source, success, cost in (("a", False, 1), ("b", True, 44), ("c", True, 4)):
        for _ in range(2):
            engine.record_transfer(source, trial_id="sample", family="waves",
                                   success=success, runtime_us=cost, queries=2)
    assert engine.transfer_stats("a", "waves") == TransferStats(0, 1, 1, 2)
    assert engine.transfer_stats("b", "waves") == TransferStats(1, 0, 44, 2)
    assert [op[0] for op in OperationMemory(path, family="waves").operations] == ["sub", "add", "mul"]
    assert [op[0] for op in OperationMemory(path, family="other").operations] == ["mul", "add", "sub"]
    trial = dict(trial_id="sample", family="waves", success=True, runtime_us=1, queries=2)
    for overrides in (dict(split="holdout"), dict(trial_id="a"), dict(queries=-1),
                      dict(success=1), dict(runtime_us=2**63), dict(source_id="unknown"), {}):
        with pytest.raises(ValueError):
            engine.record_transfer(**({"source_id": "a", **trial} | overrides))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE transfers SET success=1 WHERE source='a'")
    with pytest.raises(ValueError, match="transfer evidence"):
        next(engine._instances(("x",)))


def test_concurrent_development_trials_and_file_limit(tmp_path):
    path = tmp_path / "memory.db"
    with pytest.raises(ValueError, match="byte limit"):
        OperationMemory(path, max_bytes=4096)
    assert path.stat().st_size <= 4096
    OperationMemory(path).record("square", SQUARE, variables=("x",), reference=SQUARE)

    def write(i):
        OperationMemory(path).record_transfer("square", trial_id=str(i), family="heat",
                                              success=bool(i % 2), runtime_us=i, queries=1)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(write, range(12)))
    assert OperationMemory(path).transfer_stats("square", "heat") == TransferStats(6, 6, 66, 12)
    with pytest.raises(ValueError, match="byte limit"):
        OperationMemory(path, max_bytes=4096)

    # Fill the current pages. A denied extension must leave the last committed
    # statistics intact both in memory and on disk.
    cap = path.stat().st_size
    limited = OperationMemory(path, max_bytes=cap)
    with pytest.raises(ValueError, match="byte limit"):
        for i in range(256):
            limited.record_transfer("square", trial_id=f"{i:0256}", family="heat",
                                    success=True, runtime_us=1, queries=0)
    assert path.stat().st_size == cap
    assert limited.transfer_stats("square", "heat").successes == 6 + i
    assert OperationMemory(path).transfer_stats("square", "heat").successes == 6 + i
