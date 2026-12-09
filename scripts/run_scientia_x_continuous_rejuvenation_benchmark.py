#!/usr/bin/env python3
"""Run the preregistered SCIENTIA-X particle-rejuvenation benchmark."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x import run_particle_rejuvenation_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("scientia-x-continuous-rejuvenation-benchmark-002.json"),
    )
    args = parser.parse_args()
    report = run_particle_rejuvenation_benchmark()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "protocol_id": report["protocol_id"],
        "acceptance": report["acceptance"],
        "acceptance_passed": report["acceptance_passed"],
        "output": str(args.output),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
