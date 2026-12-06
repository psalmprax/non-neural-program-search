"""Small exact-depth baseline and reproducible NNPS QPhase benchmark.

The BFS baseline is exact only up to max_depth over the 64 encoded low-register
states. It is not presented as a global optimality proof beyond that bound.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
import time
from typing import Any

import voc_qphase as V
from qphase_superopt import QPhaseSuperoptimizer, verify_equivalence


def permutation_signature(operations) -> tuple[int, ...]:
    """Complete action on all 64 basis/phase encodings."""
    return tuple(V.u(V.apply_sequence(value, operations)) & V.PACK_MASK for value in range(64))


def exact_depth_bfs(target_operations, *, max_depth: int = 2) -> dict[str, Any]:
    """Find shortest gate count up to max_depth; report exhaustion honestly."""
    if max_depth < 0:
        raise ValueError("max_depth must be non-negative")
    target = permutation_signature(target_operations)
    identity = tuple(range(64))
    if target == identity:
        return {"found": True, "minimum_depth": 0, "explored": 1, "bound": max_depth}

    queue = deque([(identity, 0)])
    seen = {identity}
    while queue:
        signature, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for index, operation in enumerate(V.GATE_SPECS):
            next_signature = tuple(
                V.u(V.apply(index, [value])) & V.PACK_MASK for value in signature
            )
            if next_signature in seen:
                continue
            if next_signature == target:
                return {
                    "found": True,
                    "minimum_depth": depth + 1,
                    "explored": len(seen) + 1,
                    "bound": max_depth,
                }
            seen.add(next_signature)
            queue.append((next_signature, depth + 1))
    return {"found": False, "minimum_depth": None, "explored": len(seen), "bound": max_depth}


def run_benchmarks(*, time_limit: float = 10.0, max_values: int = 250_000) -> dict[str, Any]:
    cases = {
        "single_cx": [("cx", (0, 1))],
        "two_gate_cx_t": [("cx", (0, 2)), ("t", (2,))],
        "cancelled_pair": [("x", (0,)), ("x", (0,))],
    }
    optimizer = QPhaseSuperoptimizer(max_values=max_values)
    rows = []
    for name, target in cases.items():
        started = time.perf_counter()
        result = optimizer.synthesize(
            target,
            time_limit=time_limit,
            max_lines=max(2, len(target)),
            max_examples=24,
            initial_examples=12,
            seed=20261206,
        )
        wall_seconds = time.perf_counter() - started
        adjudication = verify_equivalence(target, result.operations)
        baseline = exact_depth_bfs(target, max_depth=2)
        rows.append({
            "case": name,
            "status": result.status,
            "verified": adjudication["status"] == "equivalent",
            "target_gate_count": len(target),
            "synthesized_gate_count": len(result.operations),
            "exact_bfs_baseline": baseline,
            "optimal_within_bfs_bound": (
                len(result.operations) == baseline["minimum_depth"]
                if baseline["found"] and adjudication["status"] == "equivalent"
                else None
            ),
            "wall_seconds": wall_seconds,
            "search": result.search,
        })
    return {
        "schema_version": 1,
        "benchmark": "qphase-nnps-vs-exact-bfs-depth-2",
        "scope": "three-qubit CNOT-dihedral vocabulary; exact BFS bound is two gates",
        "results": rows,
        "all_formally_verified": all(row["verified"] for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time-limit", type=float, default=10.0)
    parser.add_argument("--max-values", type=int, default=250_000)
    args = parser.parse_args()
    report = run_benchmarks(time_limit=args.time_limit, max_values=args.max_values)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["all_formally_verified"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
