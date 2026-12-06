"""Bounded variable-width QPhase-N synthesis with counterexample-guided refinement.

The proposer performs breadth-first search over packed-state signatures on a
finite example set. Every returned candidate is independently checked by the
QPhase-N Z3 referee. This is a bounded research backend, not a claim of
polynomial-time or large-scale quantum compilation.
"""
from __future__ import annotations

from collections import deque
import random
import time
from typing import Iterable

import qphase_n as Q


def _gate_vocabulary(n_qubits: int, active_qubits: Iterable[int]):
    active = tuple(sorted(set(int(q) for q in active_qubits)))
    if any(q < 0 or q >= n_qubits for q in active):
        raise ValueError("active_qubits contains an out-of-range index")
    gates = [("x", (q,)) for q in active]
    for control in active:
        for target in active:
            if control != target:
                gates.append(("cx", (control, target)))
    gates.extend(("t", (q,)) for q in active)
    gates.extend(("tdg", (q,)) for q in active)
    return tuple(gates)


def _signature(inputs, operations, n_qubits):
    return tuple(Q.apply_sequence(value, operations, n_qubits=n_qubits) for value in inputs)


def _bounded_bfs(target_signature, inputs, *, n_qubits, vocabulary,
                 max_depth, max_states, deadline):
    """Find a shortest signature-matching circuit within explicit budgets."""
    initial = tuple(inputs)
    if initial == target_signature:
        return (), {"states": 1, "depth_reached": 0, "budget_hit": False}
    queue = deque([(initial, ())])
    seen = {initial}
    depth_reached = 0
    while queue:
        signature, path = queue.popleft()
        depth = len(path)
        depth_reached = max(depth_reached, depth)
        if depth >= max_depth:
            continue
        for gate in vocabulary:
            if time.monotonic() >= deadline or len(seen) >= max_states:
                return None, {"states": len(seen), "depth_reached": depth_reached,
                              "budget_hit": True}
            next_signature = tuple(
                Q.apply_gate(value, gate, n_qubits=n_qubits) for value in signature
            )
            if next_signature in seen:
                continue
            next_path = path + (gate,)
            if next_signature == target_signature:
                return next_path, {"states": len(seen) + 1,
                                   "depth_reached": len(next_path), "budget_hit": False}
            seen.add(next_signature)
            queue.append((next_signature, next_path))
    return None, {"states": len(seen), "depth_reached": depth_reached,
                  "budget_hit": False}




def _gate_key(gate):
    return (gate[0],) + tuple(gate[1])


def _inverse_pair(left, right):
    if left[1] != right[1]:
        return False
    if left[0] in {"x", "cx"}:
        return left[0] == right[0]
    return (left[0], right[0]) in {("t", "tdg"), ("tdg", "t")}


def _gates_commute(left, right):
    """Conservative exact commutation predicate for the QPhase-N gate set."""
    lk, lt = left
    rk, rt = right
    if lk in {"t", "tdg"} and rk in {"t", "tdg"}:
        return True
    if lk in {"t", "tdg"}:
        return lt[0] == rt[0] if rk == "cx" else lt[0] != rt[0]
    if rk in {"t", "tdg"}:
        return rt[0] == lt[0] if lk == "cx" else rt[0] != lt[0]
    if lk == "x" and rk == "x":
        return True
    if lk == "x" and rk == "cx":
        return lt[0] != rt[0] or lt[0] == rt[1]
    if lk == "cx" and rk == "x":
        return rt[0] != lt[0] or rt[0] == lt[1]
    if lk == "cx" and rk == "cx":
        return lt[0] != rt[1] and rt[0] != lt[1]
    return False


def _canonical_append(path, gate):
    """Reject adjacent inverse pairs and descending commuting neighbors."""
    if path:
        previous = path[-1]
        if _inverse_pair(previous, gate):
            return False
        if _gates_commute(previous, gate) and _gate_key(gate) < _gate_key(previous):
            return False
    return True


def _inverse_gate(gate):
    name, targets = gate
    if name == "t":
        return ("tdg", targets)
    if name == "tdg":
        return ("t", targets)
    return gate


def _bounded_mitm(target_signature, inputs, *, n_qubits, vocabulary,
                  max_depth, max_states, deadline):
    """Bidirectional BFS over example signatures, bounded by total depth.

    The forward side starts at the input examples. The reverse side starts at
    the target outputs and applies inverse gates. Their intersection gives a
    candidate whose length is at most max_depth.
    """
    if max_states < 2:
        return None, {"states": 1, "depth_reached": 0, "budget_hit": True}
    left_depth = max_depth // 2
    right_depth = max_depth - left_depth

    def expand(root, gates, limit, budget):
        frontier = {(root, None): ()}
        seen = dict(frontier)
        reached = 0
        while frontier and reached < limit:
            next_frontier = {}
            for (signature, last_gate), path in frontier.items():
                for gate in gates:
                    if path and not _canonical_append(path, gate):
                        continue
                    if time.monotonic() >= deadline or len(seen) >= budget:
                        return seen, reached, True
                    nxt = tuple(Q.apply_gate(value, gate, n_qubits=n_qubits)
                                for value in signature)
                    node_key = (nxt, gate)
                    if node_key in seen:
                        continue
                    next_path = path + (gate,)
                    seen[node_key] = next_path
                    next_frontier[node_key] = next_path
            frontier = next_frontier
            reached += 1
        return seen, reached, False

    forward, fd, hit = expand(tuple(inputs), vocabulary, left_depth,
                              max_states // 2 if max_states > 1 else 1)
    if hit:
        return None, {"states": len(forward), "depth_reached": fd,
                      "budget_hit": True}
    backward_gates = tuple(_inverse_gate(g) for g in vocabulary)
    backward, bd, hit = expand(tuple(target_signature), backward_gates,
                               right_depth, max_states - len(forward))
    if hit:
        return None, {"states": len(forward) + len(backward),
                      "depth_reached": fd + bd, "budget_hit": True}
    forward_by_signature = {}
    for (signature, _last), path in forward.items():
        if signature not in forward_by_signature or len(path) < len(forward_by_signature[signature]):
            forward_by_signature[signature] = path
    backward_by_signature = {}
    for (signature, _last), path in backward.items():
        if signature not in backward_by_signature or len(path) < len(backward_by_signature[signature]):
            backward_by_signature[signature] = path
    common = forward_by_signature.keys() & backward_by_signature.keys()
    if common:
        meeting = min(common, key=lambda sig: len(forward_by_signature[sig]) + len(backward_by_signature[sig]))
        reverse_path = backward_by_signature[meeting]
        candidate = forward_by_signature[meeting] + tuple(_inverse_gate(g) for g in reversed(reverse_path))
        return candidate, {"states": len(forward) + len(backward),
                           "depth_reached": len(candidate), "budget_hit": False}
    return None, {"states": len(forward) + len(backward),
                  "depth_reached": fd + bd, "budget_hit": False}


def synthesize(target_operations, *, n_qubits: int, time_limit: float = 10.0,
               max_depth: int = 6, max_states: int = 100_000,
               initial_examples: int = 12, max_examples: int = 32,
               seed: int = 0, z3_timeout_ms: int = 10_000):
    """Synthesize a circuit using bounded BFS + formal CEGIS.

    The search vocabulary is restricted to qubits in the target's support.
    A candidate is never returned as proved without a complete Z3 miter proof.
    """
    n = Q._validate_n(n_qubits)
    target = Q.normalize_operations(target_operations)
    Q._validate_targets(target, n)
    if time_limit <= 0 or max_depth < 0 or max_states < 1:
        raise ValueError("time_limit/max_states must be positive and max_depth non-negative")
    if not 1 <= initial_examples <= max_examples:
        raise ValueError("examples must satisfy 1 <= initial_examples <= max_examples")
    started = time.monotonic()
    deadline = started + time_limit
    active = sorted({q for _, targets in target for q in targets})
    vocabulary = _gate_vocabulary(n, active)
    identity_check = Q.verify_equivalence(target, (), n_qubits=n, timeout_ms=z3_timeout_ms)
    if identity_check["status"] == "equivalent":
        return {
            "schema_version": 1, "status": "proved", "num_qubits": n,
            "operations": [], "proof": {"method": identity_check["method"],
            "input_bits": identity_check["input_bits"], "proof": "unsat"},
            "search": {"rounds": 0, "examples": 0, "counterexamples": 0,
                       "states": 0, "elapsed_seconds": time.monotonic() - started},
            "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS",
        }
    if identity_check["status"] == "unresolved":
        return {"schema_version": 1, "status": "unresolved-z3-unknown", "num_qubits": n,
                "operations": [], "proof": None, "search": {"rounds": 0},
                "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS"}

    rng = random.Random(seed)
    inputs = []
    # Include basis/phase corners and reproducible random packed states.
    seeds = [0, 1, (1 << n) - 1, 7 << n, (1 << (n + 3)) - 1]
    for value in seeds:
        if value not in inputs:
            inputs.append(value)
        if len(inputs) >= initial_examples:
            break
    while len(inputs) < initial_examples:
        value = rng.randrange(1 << (n + 3))
        if value not in inputs:
            inputs.append(value)

    rounds = counterexamples = total_states = 0
    while time.monotonic() < deadline:
        rounds += 1
        target_signature = _signature(inputs, target, n)
        candidate, metrics = _bounded_mitm(
            target_signature, inputs, n_qubits=n, vocabulary=vocabulary,
            max_depth=max_depth, max_states=max_states, deadline=deadline,
        )
        total_states += metrics["states"]
        if candidate is None:
            status = "unresolved-search-budget" if metrics["budget_hit"] else "no-candidate-within-depth"
            return {
                "schema_version": 1, "status": status, "num_qubits": n,
                "operations": [], "proof": None,
                "search": {"rounds": rounds, "examples": len(inputs),
                           "counterexamples": counterexamples, "states": total_states,
                           "depth_reached": metrics["depth_reached"],
                           "elapsed_seconds": time.monotonic() - started,
                           "max_depth": max_depth, "max_states_per_round": max_states},
                "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS",
            }

        proof = Q.verify_equivalence(target, candidate, n_qubits=n, timeout_ms=z3_timeout_ms)
        if proof["status"] == "equivalent":
            return {
                "schema_version": 1, "status": "proved", "num_qubits": n,
                "operations": [{"name": k, "targets": list(t)} for k, t in candidate],
                "proof": {"method": proof["method"], "input_bits": proof["input_bits"],
                          "proof": "unsat", "domain": proof["domain"]},
                "search": {"rounds": rounds, "examples": len(inputs),
                           "counterexamples": counterexamples, "states": total_states,
                           "candidate_depth": len(candidate),
                           "elapsed_seconds": time.monotonic() - started},
                "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS",
            }
        if proof["status"] == "unresolved":
            return {"schema_version": 1, "status": "unresolved-z3-unknown",
                    "num_qubits": n, "operations": [
                        {"name": k, "targets": list(t)} for k, t in candidate],
                    "proof": None, "search": {"rounds": rounds, "examples": len(inputs),
                    "counterexamples": counterexamples, "states": total_states,
                    "reason": proof.get("reason")},
                    "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS"}

        witness = proof["counterexample"]
        if witness in inputs or len(inputs) >= max_examples:
            return {"schema_version": 1, "status": "unresolved-example-budget",
                    "num_qubits": n, "operations": [
                        {"name": k, "targets": list(t)} for k, t in candidate],
                    "proof": None, "search": {"rounds": rounds, "examples": len(inputs),
                    "counterexamples": counterexamples, "states": total_states},
                    "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS"}
        inputs.append(witness)
        counterexamples += 1

    return {"schema_version": 1, "status": "unresolved-timeout", "num_qubits": n,
            "operations": [], "proof": None,
            "search": {"rounds": rounds, "examples": len(inputs),
                       "counterexamples": counterexamples, "states": total_states,
                       "elapsed_seconds": time.monotonic() - started},
            "proposer": "QPhase-N bidirectional signature BFS + Z3 CEGIS"}
