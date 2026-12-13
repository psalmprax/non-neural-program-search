"""Replayable polynomial proofs and operation mining across independent tasks."""

from __future__ import annotations

from collections import defaultdict
from contextlib import closing, contextmanager
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import sqlite3
from threading import RLock

from .discovery import PolynomialDiscovery, _parameter_groups, _variables
from .proposers import Expression, expression_complexity


SCHEMA_VERSION = 2


@dataclass(frozen=True)
class SourceInfo:
    domain: str
    symmetric_roles: tuple[tuple[str, ...], ...]
    checker_id: str
    certificate_digest: str


@dataclass(frozen=True)
class TransferStats:
    successes: int = 0
    failures: int = 0
    runtime_us: int = 0
    queries: int = 0

    def priority(self):
        n = self.successes + self.failures
        # Laplace smoothing keeps unseen operations ahead of repeated failures.
        return (Fraction(self.failures + 1, n + 2), Fraction(self.runtime_us, n or 1),
                Fraction(self.queries, n or 1))


def _label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise ValueError("invalid operation memory label")
    return value


def _json(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def _digest(payload):
    return sha256(payload.encode()).hexdigest()


def _trial(source, task, family, success, runtime_us, queries):
    if (type(success) is not bool or _label(source) == _label(task)
            or any(type(n) is not int or not 0 <= n < 2**63 for n in (runtime_us, queries))):
        raise ValueError("invalid development trial")
    row = (source, task, _label(family), int(success), runtime_us, queries)
    return (*row, _digest(_json(row)))


def _bounded(expr, names):
    """Bound syntax, coefficient sizes and expansion before invoking the verifier."""
    remaining = 63

    def visit(node):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or not isinstance(node, (tuple, list)) or not node:
            raise ValueError("invalid or oversized operation")
        if len(node) == 2:
            kind, value = node
            if kind == "var" and value in names:
                return tuple(node), 1
            if kind == "const" and type(value) is int and value.bit_length() <= 256:
                return tuple(node), 1
        if len(node) == 3 and node[0] in ("add", "sub", "mul"):
            a, x = visit(node[1])
            b, y = visit(node[2])
            bound = x*y if node[0] == "mul" else x+y
            if bound <= 4096:
                return (node[0], a, b), bound
        raise ValueError("unsupported polynomial or expansion limit exceeded")

    return visit(expr)[0]


def _patterns(expr):
    """Name arguments by first occurrence and optionally lift one literal.

    The same argument replaces all occurrences of that literal. Substituting
    the original arguments reconstructs the source subtree exactly.
    """
    if len(expr) == 2:
        return
    yield from _patterns(expr[1])
    yield from _patterns(expr[2])
    if expression_complexity(expr) < 5 or not _variables(expr):
        return

    literals = set()

    def bind(node, lift, slots):
        if len(node) == 3:
            return node[0], bind(node[1], lift, slots), bind(node[2], lift, slots)
        if node[0] == "const":
            literals.add(node[1])
            if node[1] != lift:
                return node
        return "var", slots.setdefault(node, f"arg{len(slots)}")

    yield bind(expr, None, {}), None
    for literal in sorted(literals):
        yield bind(expr, literal, {}), literal


def _evidence(source, variables, program, reference, verify, domain):
    if (not isinstance(source, str) or not source.strip() or len(source) > 256
            or not isinstance(variables, (tuple, list)) or not 1 <= len(variables) <= 64
            or any(not isinstance(n, str) or not 1 <= len(n) <= 128 for n in variables)):
        raise ValueError("invalid source or variable names")
    program = _bounded(program, variables)
    reference = _bounded(reference, variables)
    if len(program) != 3 or not _variables(program):
        raise ValueError("expected a nontrivial operation")
    proof = verify(program, reference, variables)
    if proof.status != "VERIFIED_EQUIVALENT":
        raise ValueError("operation failed verification")
    roles = tuple(sorted(_variables(program)))
    symmetry = tuple(map(tuple, _parameter_groups(program, roles)))
    info = SourceInfo(_label(domain), symmetry, proof.checker_id, proof.certificate_digest)
    payload = _json([source, variables, program, reference, proof.certificate_digest,
                     domain, symmetry, proof.checker_id])
    return payload, _digest(payload), program, info


class OperationMemory(PolynomialDiscovery):
    """SQLite library for trusted local storage. Checksums detect corruption.

    A source ID identifies one immutable task. Reopening the file rechecks
    every proof and regenerates templates without trusting stored code.
    Only exact +, -, * identities within the admission bounds are persisted.
    """

    def __init__(self, path, *, verification_timeout=None, verification_memory_bytes=None,
                 family="default", max_bytes=8 * 1024**2):
        super().__init__(verification_timeout=verification_timeout,
                         verification_memory_bytes=verification_memory_bytes)
        if str(path) in ("", ":memory:"):
            raise ValueError("expected a persistent SQLite path")
        if type(max_bytes) is not int or not 4096 <= max_bytes <= 2**40:
            raise ValueError("invalid database byte limit")
        self.family = _label(family)
        self.max_bytes = max_bytes
        self._lock = RLock()
        self.path = path
        self._refresh()

    def record(self, problem_id: str, program: Expression, *, variables, reference: Expression,
               domain="unspecified"):
        """Recheck the supplied reference independently of any prior solver status."""
        payload, digest, _, _ = _evidence(problem_id, variables, program, reference,
                                          self._verify, domain)
        self._refresh((problem_id, payload, digest))

    def record_transfer(self, source_id, *, trial_id, family, success, runtime_us, queries,
                        split="development"):
        """Record a caller-confirmed development outcome, once per source and trial."""
        if split != "development":
            raise ValueError("only development outcomes can affect priority")
        self._refresh(trial=_trial(source_id, trial_id, family, success, runtime_us, queries))

    def transfer_stats(self, source_id, family):
        return self._stats.get((source_id, family), TransferStats())

    @contextmanager
    def _database(self):
        # The limit applies to the SQLite main file. The transient rollback
        # journal can also occupy space during a transaction.
        try:
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                pages = self.max_bytes // db.execute("PRAGMA page_size").fetchone()[0]
                if not pages or db.execute(f"PRAGMA max_page_count={pages}").fetchone()[0] > pages:
                    raise ValueError("database byte limit exceeded")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version not in (0, 1, SCHEMA_VERSION):
                    raise ValueError("unsupported operation memory version")
                if version != SCHEMA_VERSION:
                    db.execute("CREATE TABLE IF NOT EXISTS proofs "
                               "(source TEXT PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL)")
                    db.execute("CREATE TABLE transfers (source TEXT, task TEXT, family TEXT, "
                               "success INTEGER, runtime_us INTEGER, queries INTEGER, digest TEXT, "
                               "PRIMARY KEY(source, task)) WITHOUT ROWID")
                    db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
                yield db, version
        except sqlite3.Error as exc:
            if getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
                raise ValueError("database byte limit exceeded") from exc
            raise

    def _refresh(self, new=None, trial=None):
        with self._lock:
            self._reload(new, trial)

    def _reload(self, new, trial):
        sources, metadata, stats = {}, {}, {}
        support = defaultdict(dict)
        with self._database() as (db, version):
            migrations = []
            legacy = version < SCHEMA_VERSION
            if new:
                db.execute("INSERT OR IGNORE INTO proofs VALUES (?,?,?)", new)
                old, = db.execute("SELECT digest FROM proofs WHERE source=?", (new[0],)).fetchone()
                if old != new[2]:
                    raise ValueError("conflicting source ID")
            for source, payload, digest in db.execute("SELECT * FROM proofs ORDER BY source LIMIT 129"):
                if len(sources) == 128 or not isinstance(payload, str) or len(payload) > 65536:
                    raise ValueError("operation memory capacity exceeded")
                if _digest(payload) != digest:
                    raise ValueError("operation checksum mismatch")
                row = json.loads(payload)
                if not isinstance(row, list) or len(row) != (5 if legacy else 8) or row[0] != source:
                    raise ValueError("invalid proof record")
                checked, checksum, operation, info = _evidence(
                    *row[:4], self._verify, "unspecified" if legacy else row[5])
                if (legacy and row[4] != info.certificate_digest) or (not legacy and checked != payload):
                    raise ValueError("proof replay mismatch")
                if legacy:
                    migrations.append((checked, checksum, source))
                sources[source], metadata[source] = operation, info
                for template, literal in _patterns(operation):
                    support[template, literal is not None].setdefault(source, literal)

            if migrations:
                db.executemany("UPDATE proofs SET payload=?, digest=? WHERE source=?", migrations)
            if trial:
                db.execute("INSERT OR IGNORE INTO transfers VALUES (?,?,?,?,?,?,?)", trial)
                if db.execute("SELECT * FROM transfers WHERE source=? AND task=?",
                              trial[:2]).fetchone() != trial:
                    raise ValueError("conflicting transfer trial")
            for i, row in enumerate(db.execute("SELECT * FROM transfers LIMIT 4097")):
                source, task, family, ok, runtime, queries, _ = row
                if (i >= 4096 or source not in sources
                        or row != _trial(source, task, family, bool(ok), runtime, queries)):
                    raise ValueError("invalid transfer evidence or capacity exceeded")
                key = source, family
                prev = stats.get(key, TransferStats())
                stats[key] = TransferStats(prev.successes + ok, prev.failures + 1 - ok,
                                           prev.runtime_us + runtime, prev.queries + queries)

        self.inventions = {
            template: tuple(tasks) for (template, lifted), tasks in support.items()
            if len(tasks) >= 2 and (not lifted or len(set(tasks.values())) >= 2)
        }
        self._stats, self.source_info = stats, metadata
        # Publish one complete ordered snapshot. Do not assign success of
        # whole operations to newly mined partial patterns.
        snapshot = PolynomialDiscovery()
        for expr in self.inventions:
            snapshot._learn(expr)
        for source in sorted(sources, key=lambda s: self.transfer_stats(s, self.family).priority()):
            snapshot._learn(sources[source])
        self._operations = snapshot._operations

    def _instances(self, names):
        self._refresh()
        yield from super()._instances(names)

    def _run(self, method, problem, options):
        # Keep provisional discoveries separate until the write commits.
        self._refresh()
        engine = PolynomialDiscovery(verification_timeout=self.verification_timeout,
                                     verification_memory_bytes=self.verification_memory_bytes)
        engine._operations.update(self._operations)
        result = method(engine, problem, **options)
        if (result.status == "VERIFIED_EQUIVALENT" and len(result.program) == 3
                and _variables(result.program) and expression_complexity(result.program) <= 63):
            self.record(problem.problem_id, result.program, variables=problem.variable_names,
                        reference=options["reference"],
                        domain=problem.metadata.get("domain", "unspecified"))
        return result

    def solve(self, problem, **options):
        return self._run(PolynomialDiscovery.solve, problem, options)

    def solve_sparse(self, problem, **options):
        return self._run(PolynomialDiscovery.solve_sparse, problem, options)
