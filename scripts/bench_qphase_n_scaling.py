"""Width/support scaling probe for QPhase-N bounded synthesis.

Run: python scripts/bench_qphase_n_scaling.py --time-limit-per-case 0.4
The sparse-support track isolates packed-register width; the wide-support
track exposes the quadratic gate-vocabulary growth and is budget-limited.
"""
import argparse
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import qphase_n_search as Search


WIDTHS = (8, 16, 32, 64, 128)


def run_case(name, n, target, *, time_limit, max_depth, max_states, seed):
    started = time.perf_counter()
    result = Search.synthesize(
        target, n_qubits=n, time_limit=time_limit, max_depth=max_depth,
        max_states=max_states, initial_examples=6, max_examples=12,
        seed=seed, z3_timeout_ms=1000,
    )
    return {
        "case": name,
        "num_qubits": n,
        "target_gate_count": len(target),
        "target_support": len({q for _, qs in target for q in qs}),
        "status": result["status"],
        "proved": result["status"] == "proved" and result.get("proof", {}).get("proof") == "unsat",
        "candidate_gate_count": len(result.get("operations", [])),
        "search": result.get("search", {}),
        "wall_seconds": round(time.perf_counter() - started, 6),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--time-limit-per-case", type=float, default=0.4)
    parser.add_argument("--max-states", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=20261206)
    args = parser.parse_args()
    rows = []
    for n in WIDTHS:
        # Fixed two-qubit support while the packed state grows from 11 to 131 bits.
        sparse = [("cx", (0, n - 1)), ("t", (n - 1,))]
        rows.append(run_case(
            "sparse-support", n, sparse, time_limit=args.time_limit_per_case,
            max_depth=2, max_states=args.max_states, seed=args.seed,
        ))
        # Growing support forces a growing X/CX/T/Tdg vocabulary. A depth-two
        # bound is intentionally insufficient for this n-gate target.
        wide = [("x", (q,)) for q in range(n)]
        rows.append(run_case(
            "wide-support-budget-stress", n, wide,
            time_limit=args.time_limit_per_case, max_depth=2,
            max_states=min(args.max_states, 1500), seed=args.seed,
        ))
    print(json.dumps({
        "schema_version": 1,
        "benchmark": "qphase_n_width_support_scaling",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "seed": args.seed,
        "widths": list(WIDTHS),
        "time_limit_per_case_seconds": args.time_limit_per_case,
        "max_states": args.max_states,
        "optional_comparators": {
            "qiskit_available": importlib.util.find_spec("qiskit") is not None,
            "pytket_available": importlib.util.find_spec("pytket") is not None,
        },
        "results": rows,
        "summary": {
            "cases": len(rows),
            "proved": sum(row["proved"] for row in rows),
            "unresolved": sum(not row["proved"] for row in rows),
        },
        "interpretation": (
            "Sparse-support rows probe register-width overhead with fixed gate support. "
            "Wide-support rows probe vocabulary/state-budget growth and are intentionally "
            "depth-limited. Unresolved outcomes are measurements, not correctness failures. "
            "Qiskit/tket availability is reported only; no comparative claim is made."
        ),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
