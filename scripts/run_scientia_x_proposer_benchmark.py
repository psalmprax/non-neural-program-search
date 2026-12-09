#!/usr/bin/env python3
"""Run the preregistered SCIENTIA-X proposer comparison."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x.proposer_benchmark import (
    DEFAULT_EVALUATION_BUDGET,
    DEFAULT_REPLICATES,
    DEFAULT_WORK_BUDGET,
    DEFAULT_SEED,
    run_proposer_benchmark,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--replicates", type=int, default=DEFAULT_REPLICATES)
    parser.add_argument("--evaluation-budget", type=int, default=DEFAULT_EVALUATION_BUDGET)
    parser.add_argument("--work-budget", type=int, default=DEFAULT_WORK_BUDGET)
    parser.add_argument("--output", type=Path, default=Path("scientia-x-proposer-benchmark-001.json"))
    args = parser.parse_args()
    report = run_proposer_benchmark(
        seed=args.seed,
        replicates=args.replicates,
        evaluation_budget=args.evaluation_budget,
        work_budget=args.work_budget,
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
        "output": str(args.output),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance"]["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
