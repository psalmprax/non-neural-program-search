"""Replayable polynomial proofs and operation mining across independent tasks."""

from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from hashlib import sha256
import json
import sqlite3

from .discovery import PolynomialDiscovery, _variables
from .proposers import Expression, expression_complexity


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


def _evidence(source, variables, program, reference, verify):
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
    payload = json.dumps([source, variables, program, reference, proof.certificate_digest],
                         separators=(",", ":"), ensure_ascii=False)
    return payload, sha256(payload.encode()).hexdigest(), program


class OperationMemory(PolynomialDiscovery):
    """SQLite library for trusted local storage. Checksums detect corruption.

    A source ID identifies one immutable task. Reopening the file rechecks
    every proof and regenerates templates without trusting stored code.
    Only exact +, -, * identities within the admission bounds are persisted.
    """

    def __init__(self, path, *, verification_timeout=None, verification_memory_bytes=None):
        super().__init__(verification_timeout=verification_timeout,
                         verification_memory_bytes=verification_memory_bytes)
        if str(path) in ("", ":memory:"):
            raise ValueError("expected a persistent SQLite path")
        self.path = path
        self._refresh()

    def record(self, problem_id: str, program: Expression, *, variables, reference: Expression):
        """Recheck the supplied reference independently of any prior solver status."""
        payload, digest, _ = _evidence(problem_id, variables, program, reference, self._verify)
        self._refresh((problem_id, payload, digest))

    def _refresh(self, new=None):
        sources = {}
        support = defaultdict(dict)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS proofs "
                       "(source TEXT PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL)")
            if new:
                db.execute("INSERT OR IGNORE INTO proofs VALUES (?,?,?)", new)
                old, = db.execute("SELECT digest FROM proofs WHERE source=?", (new[0],)).fetchone()
                if old != new[2]:
                    raise ValueError("conflicting source ID")
            for source, payload, digest in db.execute("SELECT * FROM proofs ORDER BY source LIMIT 129"):
                if len(sources) == 128 or len(payload) > 65536:
                    raise ValueError("operation memory capacity exceeded")
                if not isinstance(payload, str) or sha256(payload.encode()).hexdigest() != digest:
                    raise ValueError("operation checksum mismatch")
                task, names, program, reference, _ = json.loads(payload)
                checked, _, operation = _evidence(task, names, program, reference, self._verify)
                if task != source or checked != payload:
                    raise ValueError("proof replay mismatch")
                sources[source] = operation
                for template, literal in _patterns(operation):
                    support[template, literal is not None].setdefault(source, literal)

        self.inventions = {
            template: tuple(tasks) for (template, lifted), tasks in support.items()
            if len(tasks) >= 2 and (not lifted or len(set(tasks.values())) >= 2)
        }
        self._operations.clear()
        for expr in (*self.inventions, *sources.values()):
            self._learn(expr)

    def _run(self, method, problem, options):
        # Keep provisional discoveries separate until the write commits.
        engine = PolynomialDiscovery(verification_timeout=self.verification_timeout,
                                     verification_memory_bytes=self.verification_memory_bytes)
        engine._operations.update(self._operations)
        result = method(engine, problem, **options)
        if (result.status == "VERIFIED_EQUIVALENT" and len(result.program) == 3
                and _variables(result.program) and expression_complexity(result.program) <= 63):
            self.record(problem.problem_id, result.program, variables=problem.variable_names,
                        reference=options["reference"])
        return result

    def solve(self, problem, **options):
        return self._run(PolynomialDiscovery.solve, problem, options)

    def solve_sparse(self, problem, **options):
        return self._run(PolynomialDiscovery.solve_sparse, problem, options)
