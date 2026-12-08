#!/usr/bin/env python3
"""Run the preregistered SCIENTIA-X evolutionary checkpoint parity benchmark."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x.evolutionary_checkpoint_benchmark import (
    DEFAULT_REPLICATES,
    DEFAULT_SEED,
    run_evolutionary_checkpoint_benchmark,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--replicates", type=int, default=DEFAULT_REPLICATES)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("scientia-x-evolutionary-checkpoint-benchmark-001.json"),
    )
    args = parser.parse_args()
    report = run_evolutionary_checkpoint_benchmark(
        seed=args.seed,
        replicates=args.replicates,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "protocol_id": report["protocol_id"],
        "acceptance": report["acceptance"],
        "output": str(args.output),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance"]["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
