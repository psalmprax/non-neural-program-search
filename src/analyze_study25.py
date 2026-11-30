"""Study 25: analysis. python3 analyze_study25.py [dev]

Share right = a program that fits the three examples within the budget and gives the reference program's output on
20 fresh inputs. Per task, the mean over the three training seeds (learned arms) or the three orders of the
functions (C arms); paired bootstrap over tasks, 10,000 resamples, 95% interval. Budgets:
  exec N   at most N executed lines (a candidate of engine3, an execution of oe.c: the same unit)
  cpu T    at most T CPU seconds; for the learned arms the guide's time for one task is added (end to end)
  search T the same without the guide's time (descriptive)
"""
import collections
import glob
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
DEV = len(sys.argv) > 1 and sys.argv[1] == "dev"
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study25.json"))) if os.path.exists(os.path.join(HERE, "..", "docs", "prereg_study25.json")) else None
TAG = "dev" if DEV else "test"
SEEDS = [100] if DEV else REG["training_seeds"]
ORDERS = [1, 2, 3]
BUDGETS = [("exec", 10 ** 4), ("exec", 10 ** 5), ("exec", 10 ** 6), ("cpu", 0.077), ("cpu", 0.31), ("cpu", 1.0), ("search", 0.077), ("search", 0.31), ("search", 1.0)]
ARMS = ["bu", "exact", "none", "pairs"]
TESTS = REG["tests"] if REG else []


def load():
    ts = pickle.load(open(f"{CACHE}/tasks25_{TAG}.pkl", "rb"))
    runs = collections.defaultdict(lambda: collections.defaultdict(list))   # arm -> task -> [row per seed/order]
    gtime = {}
    for s in SEEDS:
        gtime[s] = json.load(open(f"{RES}/guide25_{TAG}_{s}_time.json"))["median_s"]
        for f in sorted(glob.glob(f"{RES}/results25_{TAG}_learned_{s}_*of*.json")):
            r = json.load(open(f))
            for arm, rows in r["arms"].items():
                for i, x in zip(r["idx"], rows):
                    runs[arm][i].append(dict(x, guide=gtime[s]))
    for k in ORDERS:
        for f in sorted(glob.glob(f"{RES}/results25_{TAG}_oe_{k}_*of*.json")):
            r = json.load(open(f))
            for arm, rows in r["arms"].items():
                for i, x in zip(r["idx"], rows):
                    runs[arm][i].append(x)
    return ts, runs, gtime


def hit(arm, x, budget, what="right"):
    ok = bool(x["right"]) if what == "right" else x["lines"] is not None
    if not ok:
        return False
    kind, b = budget
    if kind == "exec" and arm in ("none", "pairs") and b > 10 ** 5:
        return False                                      # not measured: the learned runs stop after 100,000 candidates
    if kind == "exec":
        n = x["cands"] if arm in ("none", "pairs") else x["exec_fit"]
        return n is not None and n <= b
    if x["cpu"] is None:
        return False
    t = x["cpu"] + (x.get("guide", 0.0) if kind == "cpu" and arm in ("none", "pairs") else 0.0)
    return t <= b


def per_task(runs, arm, idx, budget, what="right"):
    return np.array([np.mean([hit(arm, x, budget, what) for x in runs[arm][i]]) for i in idx])


def boot(d, seed=0, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return [round(100 * float(d.mean()), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]


def bname(b):
    return f"{b[0]} {b[1]:g}"


def main():
    ts, runs, gtime = load()
    out = {"tag": TAG, "guide_seconds_per_task": gtime, "cells": {}, "tests": {}}
    lines = []
    cells = sorted({(t["split"], len(t["prog"])) for t in ts})
    for split, L in cells:
        idx = [i for i, t in enumerate(ts) if t["split"] == split and len(t["prog"]) == L and all(i in runs[a] for a in ARMS)]
        cell = {"tasks": len(idx)}
        for arm in ARMS:
            cell[arm] = {bname(b): ({"right": None, "fits": None} if (arm in ("none", "pairs") and b[0] == "exec" and b[1] > 10 ** 5) else
                                    {"right": round(100 * float(per_task(runs, arm, idx, b).mean()), 1),
                                     "fits": round(100 * float(per_task(runs, arm, idx, b, "fits").mean()), 1)}) for b in BUDGETS}
        out["cells"][f"{split} {L}"] = cell
        lines.append(f"\n{split}, {L}-line tasks ({len(idx)}): share right (fits), percent")
        lines.append("  budget          " + "".join(f"{a:>16s}" for a in ARMS))
        for b in BUDGETS:
            lines.append(f"  {bname(b):15s} " + "".join(f"{'n/a':>16s}" if cell[a][bname(b)]["right"] is None else
                                                         f"{cell[a][bname(b)]['right']:9.1f} ({cell[a][bname(b)]['fits']:5.1f})" for a in ARMS))
    for t in TESTS:
        idx = [i for i, x in enumerate(ts) if x["split"] == t["split"] and len(x["prog"]) == t["length"] and all(i in runs[a] for a in ARMS)]
        b = (t["budget"][0], t["budget"][1])
        b2 = tuple(t["budget_b"]) if t.get("budget_b") else b       # C8: each arm at its own budget
        d = per_task(runs, t["a"], idx, b) - per_task(runs, t["b"], idx, b2)
        m, lo, hi = boot(d, seed=sum(map(ord, t["id"])))
        verdict = f"{t['a']} ahead" if lo > 0 else f"{t['b']} ahead" if hi < 0 else "inconclusive"
        out["tests"][t["id"]] = {"what": t["what"], "difference": m, "interval": [lo, hi], "tasks": len(idx), "outcome": verdict}
        lines.append(f"{t['id']}: {t['what']}: {m:+.1f} ({lo:+.1f} to {hi:+.1f}) on {len(idx)} tasks -> {verdict}")
    # where the bottom-up search counts more lines than the exact one (diamonds), and lines of the first fits
    miss = collections.Counter()
    for i, t in enumerate(ts):
        for xb, xe in zip(runs["bu"].get(i, []), runs["exact"].get(i, [])):
            if xe["lines"] is not None:
                miss[(t["split"], len(t["prog"]), "bu longer or missing" if (xb["lines"] or 99) > xe["lines"] else "same")] += 1
    out["bottom-up against exact (where the exact search found a program)"] = {f"{a} {b} {c}": v for (a, b, c), v in sorted(miss.items())}
    for arm in ARMS:
        c = collections.Counter(x["lines"] for i in runs[arm] for x in runs[arm][i])
        out.setdefault("lines of the first fit", {})[arm] = {str(k): v for k, v in sorted(c.items(), key=lambda z: (z[0] is None, z[0] or 0))}
    # ambiguity (mode C)
    amb = sum([json.load(open(f)) for f in sorted(glob.glob(f"{RES}/results25_{TAG}_ambiguity_*of*.json"))], [])
    if amb:
        A = {}
        for split, L in cells:
            rs = [r for r in amb if r["split"] == split and r["len"] == L]
            fin = [r for r in rs if r["finished"]]
            if not rs:
                continue
            A[f"{split} {L}"] = {"tasks": len(rs), "finished": len(fin), "reference among the fits": sum(r["ref_seen"] for r in fin),
                                 "median distinct": float(np.median([r["distinct"] for r in fin])) if fin else None,
                                 "one program only": round(100 * float(np.mean([r["distinct"] == 1 for r in fin])), 1) if fin else None,
                                 "mean of 1/distinct (right share of a uniform pick)": round(100 * float(np.mean([1 / r["distinct"] for r in fin])), 1) if fin else None}
        out["ambiguity"] = A
        lines.append("\nAmbiguity: distinct programs of the shortest length that fit (counted by their values on the 20 fresh inputs)")
        for k, v in A.items():
            lines.append(f"  {k}: {v}")
    lines.append(f"\nguide time per task (s): {gtime}")
    lines.append(f"bottom-up against exact: {out['bottom-up against exact (where the exact search found a program)']}")
    json.dump(out, open(f"{RES}/summary_study25{'_dev' if DEV else ''}.json", "w"), indent=1)
    open(f"{RES}/analysis_study25{'_dev' if DEV else ''}_output.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
