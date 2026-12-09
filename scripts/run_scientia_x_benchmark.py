#!/usr/bin/env python3
"""Run the protocol-defined SCIENTIA-X-001 synthetic experiment-selection benchmark."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scientia_x.benchmark import (  # noqa: E402
    DEFAULT_COST_BUDGET,
    DEFAULT_SEED,
    DEFAULT_TRIALS,
    run_benchmark,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--cost-budget", type=float, default=DEFAULT_COST_BUDGET)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "results/scientia_x_benchmark_001.json")
    args = parser.parse_args()
    result = run_benchmark(trials=args.trials, seed=args.seed, cost_budget=args.cost_budget)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
                           encoding="utf-8")
    print(f"Wrote {result['protocol_id']} to {args.output}")
    for condition, data in result["conditions"].items():
        print(f"\n{condition}")
        for strategy, summary in data["strategies"].items():
            print(
                f"  {strategy:14s} top1={summary['top1_accuracy']:.3f} "
                f"true_p={summary['true_hypothesis_posterior_mean']:.3f} "
                f"entropy={summary['posterior_entropy_bits_mean']:.3f} "
                f"cost={summary['spent_cost_mean']:.3f}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
