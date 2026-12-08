#!/usr/bin/env python3
"""Run the same temporal circuit evaluator on a BBS and a general CSS control."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from constructive_qec_general import (
    bacon_shor_grid,
    puncture_css_subsystem,
    rotated_toric_4x4_reference,
)
from qec_candidate_circuit_eval import evaluate_css_candidate_circuit
from qec_x_advanced import CircuitNoiseModel


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--shots", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--decoder", choices=("BP_OSD", "MWPM", "ML", "ML_CATEGORICAL"), default="BP_OSD")
    parser.add_argument("--max-fault-events", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=ROOT / "qec-general-circuit.json")
    args = parser.parse_args()
    if args.rounds < 2 or args.shots < 1:
        parser.error("--rounds must be >= 2 and --shots must be positive")

    noise = CircuitNoiseModel(
        one_qubit_depolarizing=1e-3,
        two_qubit_depolarizing=1e-3,
        idle_depolarizing=1e-3,
        measurement_flip=1e-3,
        reset_error=1e-3,
    )

    cases = []
    # Established BBS subsystem control.
    bbs_x, bbs_z, bbs_n = bacon_shor_grid(3, 3)
    cases.append(("bacon_shor_3x3_reference", bbs_x, bbs_z, bbs_n))

    # General CSS descendant of the published 4x4 rotated-toric reference.
    parent_x, parent_z, parent_n = rotated_toric_4x4_reference()
    child = puncture_css_subsystem(parent_x, parent_z, parent_n, qubit=0)
    cases.append((
        "punctured_rotated_toric_15_3_3",
        child["gx_rows"], child["gz_rows"], child["n"],
    ))

    reports = {}
    for index, (case_id, gx, gz, n) in enumerate(cases):
        reports[case_id] = evaluate_css_candidate_circuit(
            gx, gz, n,
            noise=noise,
            rounds=args.rounds,
            shots=args.shots,
            seed=args.seed + index * 100_003,
            decoder=args.decoder,
            max_fault_events=args.max_fault_events,
        )

    report = {
        "schema_version": 1,
        "benchmark": "NNPS-QEC-COMMON-TEMPORAL-001",
        "parameters": {
            "rounds": args.rounds,
            "shots": args.shots,
            "seed": args.seed,
            "decoder": args.decoder,
            "noise_model": noise.__dict__,
        },
        "cases": reports,
        "interpretation_boundary": [
            "Bacon-Shor and the general CSS candidate use the same temporal extraction and circuit-noise evaluator.",
            "The examples have different n and k; their logical failure rates must not be ranked against one another.",
            "The final stabilizer readout is ideal and leakage is not modelled.",
            "Finite-shot output is a pipeline and model diagnostic, not a threshold or hardware claim.",
        ],
    }
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "benchmark": report["benchmark"],
        "cases": {
            key: {
                "status": value.get("status"),
                "logical_failure_rate": value.get("simulation", {}).get("logical_failure_rate"),
                "wilson_95_interval": value.get("simulation", {}).get("wilson_95_interval"),
            }
            for key, value in reports.items()
        },
        "output": str(args.output),
    }, indent=2))
    if any(value.get("status") != "CIRCUIT_EVALUATED" for value in reports.values()):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
