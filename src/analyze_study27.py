"""Study 27: analysis. python3 analyze_study27.py [tag]   (tag: test27, the default, or a development set: dev, dev2)

Right = a program that fits the five examples within the budget and gives the reference program's output on 20 fresh
inputs; fits = any program that fits. Per task, the mean over the runs (three orders of the functions, each with its
training seed); paired bootstrap over tasks, 10,000 resamples, 95% interval. Budgets: CPU seconds end to end (the
guide's time for one task is added for the arms that use it), CPU seconds of the search alone, executed lines.
On a development set the registered tests are shown as estimates only.
"""
import collections
import glob
import json
import os
import pickle
import sys

import numpy as np

from analyze_study26 import boot, bname, hit, tree_size

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
TAG = sys.argv[1] if len(sys.argv) > 1 else "test27"
DEV = TAG.startswith("dev")
REGF = os.path.join(HERE, "..", "docs", "prereg_study27.json")
REG = json.load(open(REGF)) if os.path.exists(REGF) else None
BUDGETS = [("cpu", 0.05), ("cpu", 0.1), ("cpu", 0.31), ("cpu", 1.0), ("cpu", 3.0), ("search", 1.0), ("exec", 10 ** 6), ("exec", 10 ** 7)]


def load():
    ts = pickle.load(open(f"{CACHE}/tasks26_{TAG}.pkl", "rb"))
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(f"{RES}/results27_{TAG}_*_*of*.json")):
        if DEV and "_s26_" not in f:           # development: study 26's engine only (the other engines are in summary27_*_batches)
            continue
        r = json.load(open(f))
        for arm, rows in r["arms"].items():
            for i, x in zip(r["idx"], rows):
                runs[arm][i].append(x)
    return ts, runs


def per_task(runs, arm, idx, budget, what="right"):
    return np.array([np.mean([hit(x, budget, what) for x in runs[arm][i]]) for i in idx])


def main():
    ts, runs = load()
    arms = list(REG["arms"]) if REG and not DEV else sorted(runs, key=lambda a: (a.count("+"), a))
    arms = [a for a in arms if a in runs]
    out = {"tag": TAG, "cells": {}, "tests": {}}
    lines = []
    cells = sorted({(t["split"], len(t["prog"])) for t in ts})
    for split, L in cells:
        idx = [i for i, t in enumerate(ts) if t["split"] == split and len(t["prog"]) == L and all(i in runs[a] for a in arms)]
        if not idx:
            continue
        cell = {"tasks": len(idx)}
        for arm in arms:
            cell[arm] = {bname(b): {w: round(100 * float(per_task(runs, arm, idx, b, w).mean()), 1) for w in ("right", "fits")} for b in BUDGETS}
        for shape, cond in (("reuses a result", lambda t: tree_size(t) > len(t["prog"])), ("tree-shaped", lambda t: tree_size(t) == len(t["prog"]))):
            j = [i for i in idx if cond(ts[i])]
            cell[f"right at cpu 3, {shape}"] = {"tasks": len(j), **{a: round(100 * float(per_task(runs, a, j, ("cpu", 3.0)).mean()), 1) for a in arms}} if j else None
        out["cells"][f"{split} {L}"] = cell
        lines.append(f"\n{split}, {L}-line tasks ({len(idx)}): share right (fits), percent")
        lines.append("  budget        " + "".join(f"{a[:18]:>19s}" for a in arms))
        for b in BUDGETS:
            lines.append(f"  {bname(b):13s} " + "".join(f"{cell[a][bname(b)]['right']:12.1f} ({cell[a][bname(b)]['fits']:4.1f})" for a in arms))
    for t in (REG["tests"] if REG else []):
        if t["a"] not in runs or t["b"] not in runs:
            continue
        idx = [i for i, x in enumerate(ts) if x["split"] == t["split"] and len(x["prog"]) == t["length"] and i in runs[t["a"]] and i in runs[t["b"]]]
        b = tuple(t["budget"])
        what = t.get("what_measured", "right")
        d = per_task(runs, t["a"], idx, b, what) - per_task(runs, t["b"], idx, b, what)
        m, lo, hi = boot(d, sum(map(ord, t["id"])))
        verdict = f"{t['a']} ahead" if lo > 0 else f"{t['b']} ahead" if hi < 0 else "inconclusive"
        out["tests"][t["id"]] = {"what": t["what"], "difference": m, "interval": [lo, hi], "tasks": len(idx), "outcome": verdict, "forecast": t.get("forecast")}
        lines.append(f"{t['id']}: {t['what']}: {m:+.1f} ({lo:+.1f} to {hi:+.1f}) on {len(idx)} tasks -> {verdict}{' (development estimate)' if DEV else ''}")
    for arm in arms:
        fits = [x for i in runs[arm] for x in runs[arm][i] if x["lines"] is not None and x["cpu"] + x["guide"] <= 3.0]
        out.setdefault("right among fits (3 s, all cells)", {})[arm] = round(100 * float(np.mean([bool(x["right"]) for x in fits])), 1) if fits else None
        rows = [x for i in runs[arm] for x in runs[arm][i]]
        out.setdefault("values scored per CPU second", {})[arm] = round(sum(x["scored"] for x in rows) / max(1e-9, sum(x["cpu_end"] for x in rows)))
        out.setdefault("executed lines per CPU second", {})[arm] = round(sum(x["exec"] for x in rows) / max(1e-9, sum(x["cpu_end"] for x in rows)))
    lines.append(f"\nright among fits (3 s): {out['right among fits (3 s, all cells)']}")
    lines.append(f"executed lines per CPU second: {out['executed lines per CPU second']}")
    lines.append(f"values scored per CPU second: {out['values scored per CPU second']}")
    sfx = "" if TAG == "test27" else f"_{TAG}"
    json.dump(out, open(f"{RES}/summary_study27{sfx}.json", "w"), indent=1)
    open(f"{RES}/analysis_study27{sfx}_output.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
