"""Reproducible QPhase CEGIS benchmark; reports proof status, not just candidate discovery.

Run: python scripts/bench_qphase.py --time-limit 8 --seed 20261206
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from qphase_superopt import QPhaseSuperoptimizer


CASES = {
    "cx_0_1": [("cx", (0, 1))],
    "t_2": [("t", (2,))],
    "tdg_1": [("tdg", (1,))],
    "mixed_3_gate": [("x", (0,)), ("t", (0,)), ("cx", (0, 2))],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--time-limit", type=float, default=8.0)
    parser.add_argument("--seed", type=int, default=20261206)
    args = parser.parse_args()
    optimizer = QPhaseSuperoptimizer(max_values=500_000)
    rows = []
    for name, target in CASES.items():
        started = time.perf_counter()
        result = optimizer.synthesize(
            target, time_limit=args.time_limit, seed=args.seed,
            max_lines=max(3, len(target)), initial_examples=16, max_examples=24,
        )
        rows.append({
            "case": name,
            "target_gate_count": len(target),
            "status": result.status,
            "candidate_gate_count": len(result.operations),
            "proved": result.status == "proved" and result.proof is not None,
            "proof_method": None if result.proof is None else result.proof.get("method"),
            "search": result.search,
            "wall_seconds": round(time.perf_counter() - started, 6),
        })
    print(json.dumps({
        "schema_version": 1,
        "benchmark": "qphase_cegis_smoke",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "seed": args.seed,
        "time_limit_per_case_seconds": args.time_limit,
        "results": rows,
        "summary": {
            "cases": len(rows),
            "proved": sum(row["proved"] for row in rows),
            "unresolved": sum(not row["proved"] for row in rows),
        },
        "interpretation": "A candidate counts as successful only when Z3 returns UNSAT.",
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
