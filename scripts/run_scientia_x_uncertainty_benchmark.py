from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x.uncertainty import run_likelihood_uncertainty_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the protocol-defined SCIENTIA-X-003 likelihood-uncertainty benchmark."
    )
    parser.add_argument("--output", default="scientia-x-benchmark-003.json")
    args = parser.parse_args()
    report = run_likelihood_uncertainty_benchmark()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "protocol_id": report["protocol_id"],
        "acceptance_passed": report["acceptance_passed"],
        "robust_winner": report["results"][0]["experiment_id"],
        "output": str(output),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
