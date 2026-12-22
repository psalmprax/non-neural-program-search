"""Score the saved rows of UMSD-DEFINITIONS-001 against its registration (docs/prereg_umsd_definitions_001.md).

    python3 scripts/umsd_definitions/analyse_001.py --rows results/umsd_definitions_001
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import statistics
from collections import Counter

NULLS = 200


def show(body: str) -> str:
    """The saved body of a definition, as x·(y·z)."""
    import ast

    def t(x):
        return "xyzuvw"[x[1]] if x[0] == "hole" else "(" + t(x[2][0]) + "·" + t(x[2][1]) + ")"
    s = t(ast.literal_eval(body))
    return s[1:-1] if s.startswith("(") else s


def analyse(folder: str) -> dict:
    with gzip.open(os.path.join(folder, "pipelines.jsonl.gz"), "rt") as f:
        rows = [json.loads(x) for x in f]
    real = [r for r in rows if r["label"] == "real"]
    null = [r for r in rows if r["label"] != "real"]
    if len(real) != 1 or len(null) != NULLS or len({r["label"] for r in null}) != NULLS:
        raise SystemExit("rows are missing or repeated")
    real = real[0]
    share, net = (lambda r: r["heldout"]["share"]), (lambda r: r["heldout"]["net"])
    q = sorted(map(share, null))
    p = (1 + sum(x >= share(real) for x in q)) / (NULLS + 1)
    jac = lambda r: [c["audit"]["jaccard"] for c in r["cycles"]]
    names = lambda r: sorted(show(b) for b in r["cycles"][-1]["live"].values())
    return {
        "Q1": {"transferred": real["transferred"], "admitted": real["provisional"],
               "pass": real["provisional"] > 0 and real["transferred"] / real["provisional"] >= 0.2,
               "random_sets_that_pass": sum(r["provisional"] > 0 and r["transferred"] / r["provisional"] >= 0.2 for r in null)},
        "Q2": {"saving": share(real), "random_at_least_as_high": sum(x >= share(real) for x in q), "p": p, "pass": p <= 0.05,
               "random_min_median_max": [q[0], statistics.median(q), q[-1]]},
        "Q3": {"jaccard": jac(real), "pass": min(jac(real)) >= 0.6, "random_sets_that_pass": sum(min(jac(r)) >= 0.6 for r in null)},
        "definitions": names(real), "definitions_of_random_sets": dict(Counter(", ".join(names(r)) for r in null).most_common()),
        "declarations_charged": {"real": net(real), "random_median": statistics.median(map(net, null)),
                                 "random_at_least_as_high": sum(net(r) >= net(real) for r in null)},
        "accepted_by_cycle": [c["accept"]["accepted"] for c in real["cycles"]], "kill_rule": real["kill"],
        "equivalence_flags": sum(len(c["possibly_equivalent"]) for c in real["cycles"]),
        "seconds": round(sum(r["seconds"] for r in rows), 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rows", required=True)
    args = ap.parse_args()
    out = analyse(args.rows)
    with open(os.path.join(args.rows, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
