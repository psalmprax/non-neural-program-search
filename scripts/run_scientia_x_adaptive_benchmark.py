from __future__ import annotations

import argparse
import json
from pathlib import Path

from scientia_x.adaptive_benchmark import run_adaptive_planning_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the protocol-defined SCIENTIA-X-002 adaptive-policy benchmark."
    )
    parser.add_argument(
        "--output",
        default="scientia-x-benchmark-002.json",
        help="Path for the machine-readable benchmark report.",
    )
    args = parser.parse_args()
    report = run_adaptive_planning_benchmark()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "protocol_id": report["protocol_id"],
        "acceptance_passed": report["acceptance_passed"],
        "greedy_first_experiment": report["greedy_receding_eig_per_cost"]["first_experiment_id"],
        "adaptive_first_experiment": report["adaptive_exact"]["first_experiment_id"],
        "greedy_expected_terminal_entropy_bits": (
            report["greedy_receding_eig_per_cost"]["expected_terminal_entropy_bits"]
        ),
        "adaptive_expected_terminal_entropy_bits": (
            report["adaptive_exact"]["expected_terminal_entropy_bits"]
        ),
        "output": str(output_path),
    }, indent=2, sort_keys=True))
    return 0 if report["acceptance_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
