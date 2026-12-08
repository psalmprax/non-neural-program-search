#!/usr/bin/env python3
"""Run a reproducible exploratory search over general two-body CSS subsystem codes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from constructive_qec_general import (
    search_random_two_body_subsystem_codes,
    search_random_css_stabilizer_codes,
    rotated_toric_4x4_reference,
    search_css_puncture_calculus,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=15)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--trials", type=int, default=64)
    parser.add_argument("--seed", type=int, default=20261207)
    parser.add_argument("--min-distance", type=int, default=3)
    parser.add_argument("--output", type=Path, default=ROOT / "qec-general-search.json")
    args = parser.parse_args()

    counts = tuple(range(max(2, args.n // 2), max(3, args.n - 2)))
    common = dict(
        n=args.n,
        k_target=args.k,
        trials=args.trials,
        seed=args.seed,
        p_x=1e-3,
        p_z=1e-4,
        min_d_x=args.min_distance,
        min_d_z=args.min_distance,
    )
    report = {
        "two_body_subsystem": search_random_two_body_subsystem_codes(
            **common, gauge_generator_counts=counts
        ),
        "css_stabilizer": search_random_css_stabilizer_codes(**common),
    }
    # The rotated [[16,2,4]] toric code is a public, exactly specified control.
    # This proposer applies bounded CSS row-space punctures and independently
    # re-verifies every target leaf; it is a construction-control experiment,
    # not a novelty claim.
    parent_gx, parent_gz, parent_n = rotated_toric_4x4_reference()
    if args.n < parent_n:
        report["puncture_calculus"] = search_css_puncture_calculus(
            parent_gx, parent_gz, parent_n,
            target_n=args.n,
            k_target=args.k,
            min_d_x=args.min_distance,
            min_d_z=args.min_distance,
            p_x=1e-3,
            p_z=1e-4,
            max_nodes=1000,
        )
    else:
        report["puncture_calculus"] = {
            "status": "NOT_RUN",
            "reason": "target n must be smaller than the 16-qubit reference control",
            "candidate_instances_are_not_novelty_claims": True,
        }
    report["noise_model"] = {
        "p_x_component": 1e-3,
        "p_z_component": 1e-4,
        "syndrome": "perfect centre syndrome",
        "scope": "code-capacity only; no circuit-level noise or layout cost",
    }
    report["search_goal"] = {
        "physical_qubits": args.n,
        "logical_qubits": args.k,
        "minimum_d_x": args.min_distance,
        "minimum_d_z": args.min_distance,
        "prior_art_status": "UNASSESSED",
    }
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "two_body_subsystem": {
            "status": report["two_body_subsystem"]["status"],
            "candidates_examined": report["two_body_subsystem"]["candidates_examined"],
            "best_candidate": report["two_body_subsystem"]["best_candidate"],
        },
        "css_stabilizer": {
            "status": report["css_stabilizer"]["status"],
            "candidates_examined": report["css_stabilizer"]["candidates_examined"],
            "best_candidate": report["css_stabilizer"]["best_candidate"],
        },
        "puncture_calculus": {
            "status": report["puncture_calculus"]["status"],
            "states_visited": report["puncture_calculus"].get("states_visited"),
            "candidates_examined": report["puncture_calculus"].get("candidates_examined"),
            "best_candidate": report["puncture_calculus"].get("best_candidate"),
        },
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
