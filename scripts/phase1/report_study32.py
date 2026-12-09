"""The descriptive numbers that docs/prereg_study32.md lists under "Reported in any case", for study 32.

Usage: python3 report_study32.py SRC_DIR CACHE_DIR OUT.json
The registered tests are computed by `run32.py analyze` (results/summary_study32.json); nothing here changes them.
This adds: shares per seed, candidates and CPU time at the solutions, CPU time per candidate, solutions that fit
the examples but fail on fresh inputs, searches that raised an error, and the training cost of the state models.
"""
import json
import os
import sys

import numpy as np

src, cache, out = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
REG = json.load(open(os.path.join(src, "..", "docs", "prereg_study32.json")))
RES = os.path.join(src, "..", "results")
ARMS = list(REG["arms"])
T = REG["T_primary"]

rows = {s: json.load(open(os.path.join(RES, f"results32_test_{s}.json")))["tasks"] for s in REG["test_seeds"]}
report = {"per_seed_right": {}, "at_solution": {}, "cpu_per_candidate_us": {}, "fit_but_wrong": {}, "errors": {},
          "state_models": {}}


def family_tasks(tasks, name):
    if name == "all":
        return tasks
    if name.startswith("L"):
        return [t for t in tasks if t["families"]["L"] == int(name[1:])]
    return [t for t in tasks if t["families"][name]]


def right(r):
    return bool(r["found"] and r.get("cpu", 1e9) <= T and r["right"])


for seed, tasks in rows.items():
    report["per_seed_right"][seed] = {
        name: {a: float(np.mean([right(t["arms"][a]) for t in family_tasks(tasks, name)])) for a in ARMS}
        for name in ("L3", "L4", "L5", "all")}
every = [t for tasks in rows.values() for t in tasks]
for a in ARMS:
    found = [t["arms"][a] for t in every if t["arms"][a]["found"] and t["arms"][a].get("cpu", 1e9) <= T]
    report["at_solution"][a] = {
        "solutions": len(found),
        "median_candidates": float(np.median([r["evaluations"] for r in found])) if found else None,
        "median_cpu_seconds": float(np.median([r["cpu"] for r in found])) if found else None,
    }
    searches = [t["arms"][a] for t in every if "cpu" in t["arms"][a]]
    report["cpu_per_candidate_us"][a] = 1e6 * sum(r["cpu"] for r in searches) / max(1, sum(r["evaluations"] for r in searches))
    report["fit_but_wrong"][a] = sum(1 for r in found if not r["right"])
    report["errors"][a] = [{"seed": s, "task": t["i"], "error": t["arms"][a]["error"]}
                           for s, tasks in rows.items() for t in tasks if "error" in t["arms"][a]]
for seed in REG["test_seeds"]:
    for kind in ("hand", "generated"):
        info = json.load(open(os.path.join(cache, f"s32_model_{seed}_{kind}.json")))
        report["state_models"][f"{seed} {kind}"] = {k: info[k] for k in ("trees", "auc_held_out", "rows", "on_path", "relations",
                                                                         "trace_solved", "cpu_seconds") if k in info}
json.dump(report, open(out, "w"), indent=1)
print(json.dumps({k: report[k] for k in ("at_solution", "cpu_per_candidate_us", "fit_but_wrong")}, indent=1))
