"""Multi-proposer QPhase-N synthesis under explicit resource budgets.

Proposers are untrusted. Only the full-domain Z3 miter may certify
equivalence; this module never labels a heuristic winner globally optimal.
"""
from __future__ import annotations

import random
import time

import qphase_n as Q
import qphase_n_search as Search
from qphase_n_resources import (
    QuantumResourceBudget, budget_violations, estimate_resources,
)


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
                path[index:index] = [gate, _inverse(gate)]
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
    """Compatibility wrapper around the new qubit-aware resource estimator."""
    normalized = Q.normalize_operations(operations)
    n_qubits = max((q for _, targets in normalized for q in targets), default=0) + 1
    return estimate_resources(normalized, n_qubits=max(1, n_qubits))["depth_estimate"]


def _objective_key(resources, objective):
    """Lexicographic resource objectives; proof status is handled separately."""
    gates = resources["gate_count"]
    two_qubit = resources["two_qubit_gates"]
    routed_two_qubit = resources.get("routed_two_qubit_gate_estimate")
    two_qubit_cost = two_qubit if routed_two_qubit is None else routed_two_qubit
    depth = resources["depth_estimate"]
    t_depth = resources["t_depth_estimate"]
    t_count = resources["t_count"]
    if objective == "gate_count":
        return (gates, two_qubit_cost, depth, t_count, t_depth)
    if objective == "depth":
        return (depth, t_depth, two_qubit_cost, gates, t_count)
    if objective == "fault_tolerant":
        return (t_count, t_depth, two_qubit_cost, depth, gates)
    return (two_qubit_cost, depth, t_depth, t_count, gates)


def synthesize_ensemble(target_operations, *, n_qubits, time_limit=10.0,
                        max_depth=6, max_states=100_000, initial_examples=12,
                        max_examples=32, seed=0, z3_timeout_ms=10_000,
                        mutation_count=24, max_candidates=128,
                        resource_budget=None, ancilla_qubits=0,
                        objective="balanced"):
    """Run proposers and enforce the default hard ceiling of 61 allocated qubits.

    Supported objectives are balanced, gate_count, depth, and fault_tolerant.
    Every candidate is resource-filtered and then independently checked by
    Z3. The returned winner is best among candidates actually generated and
    proved; no global or exhaustive optimality claim is made.
    """
    n = Q._validate_n(n_qubits)
    target = Q.normalize_operations(target_operations)
    Q._validate_targets(target, n)
    if time_limit <= 0 or mutation_count < 0 or max_candidates < 1:
        raise ValueError("invalid ensemble budget")
    if objective not in {"balanced", "gate_count", "depth", "fault_tolerant"}:
        raise ValueError("objective must be balanced, gate_count, depth, or fault_tolerant")
    resource_budget = QuantumResourceBudget.from_value(resource_budget)
    empty_resources = estimate_resources(
        (), n_qubits=n, ancilla_qubits=ancilla_qubits,
        coupling_map=resource_budget.coupling_map,
    )
    structural_violations = budget_violations(empty_resources, resource_budget)
    if structural_violations:
        return {
            "schema_version": 1, "status": "resource-budget-exceeded",
            "num_qubits": n, "operations": [], "proof": None,
            "resource_budget": resource_budget.__dict__,
            "resource_usage": empty_resources,
            "resource_violations": structural_violations,
            "optimality": {"status": "not-assessed", "optimality_proven": False},
            "search": {"candidate_count": 0, "adjudicated_count": 0,
                       "elapsed_seconds": 0.0},
            "proposer": "QPhase-N multi-proposer ensemble + shared Z3 referee",
        }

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
    bfs_budget = remaining * 0.5
    bfs_depth = max_depth
    if resource_budget.max_gates is not None:
        bfs_depth = min(bfs_depth, resource_budget.max_gates)
    if bfs_budget > 0.01 and len(pool) < max_candidates and bfs_depth >= 0:
        bfs = Search.synthesize(
            target, n_qubits=n, time_limit=bfs_budget, max_depth=bfs_depth,
            max_states=max_states, initial_examples=initial_examples,
            max_examples=max_examples, seed=seed, z3_timeout_ms=z3_timeout_ms,
        )
        generation["bounded_bfs"] = bfs["status"]
        if bfs.get("operations") is not None:
            add(bfs["operations"], "bidirectional-bfs-cegis")

    eligible = []
    adjudications = []
    for item in pool.values():
        usage = estimate_resources(
            item["operations"], n_qubits=n, ancilla_qubits=ancilla_qubits,
            coupling_map=resource_budget.coupling_map,
        )
        violations = budget_violations(usage, resource_budget)
        if violations:
            adjudications.append({
                "gate_count": usage["gate_count"],
                "resource_usage": usage,
                "proposers": item["proposers"],
                "status": "resource-rejected",
                "resource_violations": violations,
            })
        else:
            eligible.append((item, usage))

    eligible.sort(key=lambda pair: (
        _objective_key(pair[1], objective),
        tuple((name, *targets) for name, targets in pair[0]["operations"]),
    ))
    proved = []
    for item, usage in eligible:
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
            "gate_count": usage["gate_count"],
            "depth_estimate": usage["depth_estimate"],
            "two_qubit_gates": usage["two_qubit_gates"],
            "routed_two_qubit_gate_estimate": usage["routed_two_qubit_gate_estimate"],
            "routing_swap_estimate": usage["routing_swap_estimate"],
            "t_count": usage["t_count"],
            "t_depth_estimate": usage["t_depth_estimate"],
            "resource_usage": usage,
            "proposers": item["proposers"],
            "status": proof["status"],
            "proof_seconds": elapsed,
        })
        if proof["status"] == "equivalent":
            proved.append((item, usage, proof, elapsed))

    elapsed_total = time.monotonic() - started
    common_search = {
        "candidate_count": len(pool),
        "resource_eligible_count": len(eligible),
        "adjudicated_count": sum(row["status"] in {"equivalent", "not-equivalent", "unresolved"}
                                 for row in adjudications),
        "generation": generation,
        "adjudications": adjudications,
        "elapsed_seconds": elapsed_total,
    }
    optimality = {
        "status": "best-known-not-proven-optimal",
        "optimality_proven": False,
        "objective": objective,
        "scope": {
            "gate_set": ["x", "cx", "t", "tdg"],
            "max_qubits": resource_budget.max_qubits,
            "max_gates": resource_budget.max_gates,
            "max_depth": max_depth,
            "max_states_per_round": max_states,
            "resource_budget": resource_budget.__dict__,
            "proposers": ["algebraic-rewrite", "stochastic-local-mutation",
                          "bidirectional-bfs-cegis"],
        },
        "reason": "candidate generation is bounded and not an exhaustive enumeration of all allowed circuits",
    }
    if proved:
        item, usage, proof, proof_elapsed = min(
            proved, key=lambda entry: (
                _objective_key(entry[1], objective),
                entry[3],
                tuple((name, *targets) for name, targets in entry[0]["operations"]),
            )
        )
        return {
            "schema_version": 1, "status": "proved", "num_qubits": n,
            "operations": [{"name": name, "targets": list(targets)}
                           for name, targets in item["operations"]],
            "proof": {"method": proof["method"], "input_bits": proof["input_bits"],
                      "proof": "unsat", "domain": proof["domain"]},
            "resource_budget": resource_budget.__dict__,
            "resource_usage": usage,
            "optimality": optimality,
            "search": common_search,
            "proposer": "QPhase-N multi-proposer ensemble + shared Z3 referee",
            "selected_proposers": item["proposers"],
        }
    timed_out = elapsed_total >= time_limit
    unresolved = any(row["status"] == "unresolved" for row in adjudications)
    all_rejected_by_budget = bool(adjudications) and all(
        row["status"] == "resource-rejected" for row in adjudications
    )
    status = (
        "unresolved-timeout" if timed_out else
        "unresolved-z3-unknown" if unresolved else
        "no-candidate-within-resource-budget" if all_rejected_by_budget else
        "no-proved-candidate"
    )
    return {
        "schema_version": 1, "status": status, "num_qubits": n,
        "operations": [], "proof": None,
        "resource_budget": resource_budget.__dict__,
        "optimality": optimality,
        "search": common_search,
        "proposer": "QPhase-N multi-proposer ensemble + shared Z3 referee",
    }
