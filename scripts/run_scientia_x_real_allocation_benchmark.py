#!/usr/bin/env python3
"""Run the protocol-defined SCIENTIA-X actual-proposer allocation benchmark."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x.real_allocation_benchmark import (
    DEFAULT_BOOTSTRAP_SAMPLES,
    DEFAULT_CHUNK_WORK_UNITS,
    DEFAULT_EVALUATION_BUDGET,
    DEFAULT_MIN_EXPLORATION_CHUNKS,
    DEFAULT_REPLICATES_PER_FAMILY,
    DEFAULT_SEED,
    run_real_proposer_allocation_benchmark,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--replicates-per-family",
        type=int,
        default=DEFAULT_REPLICATES_PER_FAMILY,
    )
    parser.add_argument(
        "--chunk-work-units",
        type=int,
        default=DEFAULT_CHUNK_WORK_UNITS,
    )
    parser.add_argument(
        "--evaluation-budget",
        type=int,
        default=DEFAULT_EVALUATION_BUDGET,
    )
    parser.add_argument(
        "--min-exploration-chunks",
        type=int,
        default=DEFAULT_MIN_EXPLORATION_CHUNKS,
    )
    parser.add_argument(
        "--bootstrap-samples",
        type=int,
        default=DEFAULT_BOOTSTRAP_SAMPLES,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("scientia-x-real-allocation-benchmark-001.json"),
    )
    args = parser.parse_args()
    report = run_real_proposer_allocation_benchmark(
        seed=args.seed,
        replicates_per_family=args.replicates_per_family,
        chunk_work_units=args.chunk_work_units,
        evaluation_budget=args.evaluation_budget,
        min_exploration_chunks=args.min_exploration_chunks,
        bootstrap_samples=args.bootstrap_samples,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "protocol_id": report["protocol_id"],
        "acceptance": report["acceptance"],
        "summaries": report["summaries"],
        "paired_adaptive_minus_fixed_success_rate": report[
            "paired_adaptive_minus_fixed_success_rate"
        ],
        "output": str(args.output),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance"]["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
