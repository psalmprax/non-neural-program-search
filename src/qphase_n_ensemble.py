"""Multi-proposer QPhase-N synthesis with one independent adjudication boundary.

Proposers are deliberately untrusted. They may return candidates or nothing;
only the shared full-domain Z3 miter can produce a proved result.
"""
from __future__ import annotations

import random
import time

import qphase_n as Q
import qphase_n_search as Search


def _inverse(gate):
    name, targets = gate
    if name == "t":
        return ("tdg", targets)
    if name == "tdg":
        return ("t", targets)
    return gate


def _normal_form(operations):
    """Apply adjacent inverse cancellation and deterministic commuting order."""
    path = list(Q.normalize_operations(operations))
    changed = True
    while changed:
        changed = False
        i = 0
        while i < len(path) - 1:
            left, right = path[i], path[i + 1]
            if Search._inverse_pair(left, right):
                del path[i:i + 2]
                changed = True
                i = max(0, i - 1)
                continue
            if Search._gates_commute(left, right) and Search._gate_key(right) < Search._gate_key(left):
                path[i], path[i + 1] = right, left
                changed = True
            i += 1
    return tuple(path)


def _mutation_candidates(base, *, seed, count):
    """Generate bounded, semantics-preserving local circuit mutations."""
    rng = random.Random(seed)
    candidates = []
    for _ in range(max(0, count)):
        path = list(base)
        move = rng.choice(("insert_inverse", "cancel_inverse", "commute"))
        if move == "insert_inverse":
            if path:
                index = rng.randrange(len(path))
                gate = path[index]
                path[index:index + 1] = [gate, _inverse(gate)]
            else:
                gate = ("x", (0,))
                path = [gate, _inverse(gate)]
        elif move == "cancel_inverse":
            pairs = [i for i in range(len(path) - 1)
                     if Search._inverse_pair(path[i], path[i + 1])]
            if pairs:
                i = rng.choice(pairs)
                del path[i:i + 2]
        else:
            pairs = [i for i in range(len(path) - 1)
                     if Search._gates_commute(path[i], path[i + 1])]
            if pairs:
                i = rng.choice(pairs)
                path[i], path[i + 1] = path[i + 1], path[i]
        candidates.append(tuple(path))
    return candidates


def _circuit_depth(operations):
    """Greedy per-qubit dependency depth; a ranking heuristic, not a proof."""
    availability = {}
    for name, targets in operations:
        layer = max((availability.get(q, 0) for q in targets), default=0) + 1
        for q in targets:
            availability[q] = layer
    return max(availability.values(), default=0)


def synthesize_ensemble(target_operations, *, n_qubits, time_limit=10.0,
                        max_depth=6, max_states=100_000, initial_examples=12,
                        max_examples=32, seed=0, z3_timeout_ms=10_000,
                        mutation_count=24, max_candidates=128):
    """Run algebraic, stochastic and bounded-BFS proposers; adjudicate centrally.

    Candidate ranking never determines correctness. A candidate is returned as
    proved only after the shared Z3 miter reports UNSAT over the full state.
    """
    n = Q._validate_n(n_qubits)
    target = Q.normalize_operations(target_operations)
    Q._validate_targets(target, n)
    if time_limit <= 0 or mutation_count < 0 or max_candidates < 1:
        raise ValueError("invalid ensemble budget")
    started = time.monotonic()
    pool = {}

    def add(operations, proposer):
        normalized = Q.normalize_operations(operations)
        Q._validate_targets(normalized, n)
        key = normalized
        if key not in pool and len(pool) < max_candidates:
            pool[key] = {"operations": normalized, "proposers": [proposer]}
        elif key in pool and proposer not in pool[key]["proposers"]:
            pool[key]["proposers"].append(proposer)

    add(target, "reference")
    add(_normal_form(target), "algebraic-rewrite")
    for candidate in _mutation_candidates(target, seed=seed, count=mutation_count):
        add(candidate, "stochastic-local-mutation")
    generation = {"algebraic": 1, "stochastic": mutation_count, "bounded_bfs": "not-run"}

    remaining = time_limit - (time.monotonic() - started)
    # Reserve at least half of the wall budget for the shared referee.
    bfs_budget = remaining * 0.5
    if bfs_budget > 0.01 and len(pool) < max_candidates:
        bfs = Search.synthesize(
            target, n_qubits=n, time_limit=bfs_budget, max_depth=max_depth,
            max_states=max_states, initial_examples=initial_examples,
            max_examples=max_examples, seed=seed, z3_timeout_ms=z3_timeout_ms,
        )
        generation["bounded_bfs"] = bfs["status"]
        if bfs.get("operations") is not None:
            add(bfs["operations"], "bidirectional-bfs-cegis")

    ranked = sorted(pool.values(), key=lambda item: (
        len(item["operations"]), _circuit_depth(item["operations"]),
        tuple((name, *targets) for name, targets in item["operations"]),
    ))
    adjudications = []
    proved = []
    for item in ranked:
        if time.monotonic() - started >= time_limit:
            break
        proof_started = time.monotonic()
        remaining_ms = max(1, int((time_limit - (time.monotonic() - started)) * 1000))
        proof = Q.verify_equivalence(
            target, item["operations"], n_qubits=n,
            timeout_ms=min(z3_timeout_ms, remaining_ms),
        )
        elapsed = time.monotonic() - proof_started
        adjudications.append({
            "gate_count": len(item["operations"]),
            "depth_estimate": _circuit_depth(item["operations"]),
            "proposers": item["proposers"],
            "status": proof["status"],
            "proof_seconds": elapsed,
        })
        if proof["status"] == "equivalent":
            proved.append((item, proof, elapsed))

    common_search = {
        "candidate_count": len(pool),
        "adjudicated_count": len(adjudications),
        "generation": generation,
        "adjudications": adjudications,
        "elapsed_seconds": time.monotonic() - started,
    }
    if proved:
        item, proof, elapsed = min(proved, key=lambda entry: (
            len(entry[0]["operations"]), _circuit_depth(entry[0]["operations"]),
            entry[2],
        ))
        return {
            "schema_version": 1, "status": "proved", "num_qubits": n,
            "operations": [{"name": name, "targets": list(targets)}
                           for name, targets in item["operations"]],
            "proof": {"method": proof["method"], "input_bits": proof["input_bits"],
                      "proof": "unsat", "domain": proof["domain"]},
            "search": common_search,
            "proposer": "QPhase-N multi-proposer ensemble + shared Z3 referee",
            "selected_proposers": item["proposers"],
        }
    timed_out = time.monotonic() - started >= time_limit
    unresolved = any(row["status"] == "unresolved" for row in adjudications)
    status = "unresolved-timeout" if timed_out else (
        "unresolved-z3-unknown" if unresolved else "no-proved-candidate"
    )
    return {
        "schema_version": 1, "status": status, "num_qubits": n,
        "operations": [], "proof": None, "search": common_search,
        "proposer": "QPhase-N multi-proposer ensemble + shared Z3 referee",
    }
