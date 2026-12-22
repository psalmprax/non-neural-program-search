"""Run level L1 of the C adversary generator on the permanent regression fixture (associativity => squares commute)
and write the Lean countermodel certificate for its witness. CI compiles the certificate, so the generator's witness
path reaches the Lean kernel (docs/umsd_holdout_tiers_v1.md, sections 6 and 10).

    PYTHONPATH=src python3 scripts/umsd_holdout/certify_regression_witness.py --advgen src/adversary_gen/advgen \\
        --output formal/umsd-lean/UmsdLean/GeneratedHoldoutSquareChecks.lean
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import holdout_tiers as H  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--advgen", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    candidate = json.load(open(H.REGRESSION_FIXTURE))["candidates"][0]
    conj = H.conjecture_of(candidate, "CONJ-SQUARES-COMMUTE")
    res = H.level_l1(conj, binary=args.advgen)
    if res["verdict"] != "WITNESS":
        raise SystemExit(f"L1 did not refute the regression fixture: {res}")
    H.certificate(candidate, "CONJ-SQUARES-COMMUTE", res, args.output,
                  candidate_module="UmsdLean.GeneratedPosthocSquareCandidate")
    print(json.dumps({"n": res["n"], "structure": res["structure"], "assignment": res["assignment"],
                      "digest": res["digest"], "consumed": res["consumed"]}))


if __name__ == "__main__":
    main()
