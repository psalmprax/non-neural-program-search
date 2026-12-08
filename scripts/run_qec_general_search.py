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
    lcs_15_3_3_reference,
    compare_css_subsystem_codes_under_qubit_permutation,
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
    # Compare the best deterministic puncture-calculus result against the public
    # LCS [[15,3,3]] fixture using exact X/Z row-space equivalence under qubit
    # permutations. A negative result is deliberately not treated as novelty.
    public_gx, public_gz, public_n = lcs_15_3_3_reference()
    puncture_best = report["puncture_calculus"].get("best_candidate")
    if (args.n == public_n and args.k == 3 and puncture_best is not None
            and report["puncture_calculus"].get("status") == "CANDIDATES_FOUND"):
        report["public_lcs_equivalence"] = compare_css_subsystem_codes_under_qubit_permutation(
            puncture_best["gx_rows"], puncture_best["gz_rows"],
            public_gx, public_gz, public_n,
        )
    else:
        report["public_lcs_equivalence"] = {
            "status": "NOT_RUN",
            "reason": "requires an accepted puncture-calculus candidate at n=15, k=3",
            "not_a_novelty_certificate": True,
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
        "public_lcs_equivalence": {
            "status": report["public_lcs_equivalence"]["status"],
            "method": report["public_lcs_equivalence"].get("method"),
            "source_to_target_qubit_permutation": report["public_lcs_equivalence"].get("source_to_target_qubit_permutation"),
            "reason": report["public_lcs_equivalence"].get("reason"),
        },
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
