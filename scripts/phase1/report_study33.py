"""The descriptive numbers that docs/prereg_study33.md lists under "Reported in any case", for study 33.

Usage: python3 report_study33.py SRC_DIR CACHE_DIR OUT.json [seed ...]
The registered test is computed by `run33.py analyze` (results/summary_study33.json); nothing here changes it.
This adds: shares per seed, candidates and CPU time at the solutions, CPU time per candidate, solutions that fit
the examples but fail on fresh inputs, tasks with fewer than 20 fresh inputs, searches that raised an error, tasks
where the two arms disagree, and each seed's preparation (training cost, peak memory).
"""
import json
import os
import sys

import numpy as np

src, cache, out = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
REG = json.load(open(os.path.join(src, "..", "docs", "prereg_study33.json")))
RES = os.path.join(src, "..", "results")
ARMS = list(REG["arms"])
T = REG["T_primary"]
seeds = [int(s) for s in sys.argv[4:]] or REG["test_seeds"]
kind = lambda s: "dev" if s == REG["development_seed"] else "test"

rows = {s: json.load(open(os.path.join(RES, f"results33_{kind(s)}_{s}.json")))["tasks"] for s in seeds}
report = {"seeds": seeds, "per_seed_right": {}, "per_seed_solved": {}, "at_solution": {}, "cpu_per_candidate_us": {},
          "search_cpu_seconds": {}, "fit_but_wrong": {}, "fewer_fresh_inputs": {}, "errors": {}, "disagreements": {},
          "preparation": {}}
FAMILIES = ("L1", "L2", "L3", "L4", "L5", "all")


def family_tasks(tasks, name):
    if name == "all":
        return tasks
    return [t for t in tasks if t["families"]["L"] == int(name[1:])]


def found(r):
    return bool(r["found"] and r.get("cpu", 1e9) <= T)


def right(r):
    return found(r) and bool(r["right"])


for seed, tasks in rows.items():
    report["per_seed_right"][seed] = {name: {a: float(np.mean([right(t["arms"][a]) for t in family_tasks(tasks, name)]))
                                             for a in ARMS} for name in FAMILIES}
    report["per_seed_solved"][seed] = {name: {a: float(np.mean([found(t["arms"][a]) for t in family_tasks(tasks, name)]))
                                              for a in ARMS} for name in FAMILIES}
every = [dict(t, seed=s) for s, tasks in rows.items() for t in tasks]
for a in ARMS:
    sol = [t["arms"][a] for t in every if found(t["arms"][a])]
    report["at_solution"][a] = {
        "solutions": len(sol),
        "median_candidates": float(np.median([r["evaluations"] for r in sol])) if sol else None,
        "median_cpu_seconds": float(np.median([r["cpu"] for r in sol])) if sol else None,
    }
    searches = [t["arms"][a] for t in every if "cpu" in t["arms"][a]]
    report["search_cpu_seconds"][a] = float(sum(r["cpu"] for r in searches))
    report["cpu_per_candidate_us"][a] = 1e6 * sum(r["cpu"] for r in searches) / max(1, sum(r["evaluations"] for r in searches))
    report["fit_but_wrong"][a] = {name: {"fit": sum(found(t["arms"][a]) for t in family_tasks(every, name)),
                                         "of_them_wrong": sum(found(t["arms"][a]) and not t["arms"][a]["right"]
                                                              for t in family_tasks(every, name))}
                                  for name in FAMILIES}
    report["errors"][a] = [{"seed": t["seed"], "task": t["i"], "error": t["arms"][a]["error"]}
                           for t in every if "error" in t["arms"][a]]
fewer = [t for t in every if t["fresh"] < REG.get("fresh_inputs", 20)]
report["fewer_fresh_inputs"] = {"tasks": len(fewer), "fewest": min((t["fresh"] for t in every), default=None),
                                "with_no_fresh_input": sum(t["fresh"] == 0 for t in every)}
for name in FAMILIES:
    ts = family_tasks(every, name)
    report["disagreements"][name] = {
        "H right, P not": sum(right(t["arms"]["H"]) and not right(t["arms"]["P"]) for t in ts),
        "P right, H not": sum(right(t["arms"]["P"]) and not right(t["arms"]["H"]) for t in ts),
        "both fit, only P right": sum(found(t["arms"]["P"]) and found(t["arms"]["H"]) and t["arms"]["P"]["right"]
                                      and not t["arms"]["H"]["right"] for t in ts),
        "both fit, only H right": sum(found(t["arms"]["P"]) and found(t["arms"]["H"]) and t["arms"]["H"]["right"]
                                      and not t["arms"]["P"]["right"] for t in ts),
    }
for seed in seeds:
    info = json.load(open(os.path.join(cache, f"s33_model_{seed}_hand.json")))
    report["preparation"][seed] = {k: info[k] for k in ("trees", "auc_held_out", "rows", "on_path", "trace_solved",
                                                         "cpu_seconds", "peak_memory_gb") if k in info}
json.dump(report, open(out, "w"), indent=1)
print(json.dumps({k: report[k] for k in ("at_solution", "cpu_per_candidate_us", "fewer_fresh_inputs", "disagreements")},
                 indent=1))
