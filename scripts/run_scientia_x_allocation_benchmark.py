#!/usr/bin/env python3
"""Run the protocol-defined SCIENTIA-X adaptive compute-allocation benchmark."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x.allocation_benchmark import (
    DEFAULT_BOOTSTRAP_SAMPLES,
    DEFAULT_CHUNK_WORK_UNITS,
    DEFAULT_MIN_EXPLORATION_CHUNKS,
    DEFAULT_REPLICATES,
    DEFAULT_SEED,
    DEFAULT_TOTAL_WORK_UNITS,
    run_compute_allocation_benchmark,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--replicates", type=int, default=DEFAULT_REPLICATES)
    parser.add_argument("--total-work-units", type=int, default=DEFAULT_TOTAL_WORK_UNITS)
    parser.add_argument("--chunk-work-units", type=int, default=DEFAULT_CHUNK_WORK_UNITS)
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
        default=Path("scientia-x-allocation-benchmark-001.json"),
    )
    args = parser.parse_args()
    report = run_compute_allocation_benchmark(
        seed=args.seed,
        replicates=args.replicates,
        total_work_units=args.total_work_units,
        chunk_work_units=args.chunk_work_units,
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
        "scenario_summaries": report["scenario_summaries"],
        "output": str(args.output),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance"]["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
