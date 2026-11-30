"""Study 26: analysis. python3 analyze_study26.py [dev]

Right = a program that fits the five examples within the budget and gives the reference program's output on 20 fresh
inputs; fits = any program that fits. Per task, the mean over the runs (three orders of the functions, each with its
training seed); paired bootstrap over tasks, 10,000 resamples, 95% interval. Budgets: CPU seconds end to end (the
guide's time for one task is added for the arms that use it), CPU seconds of the search alone, executed lines.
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
REGF = os.path.join(HERE, "..", "docs", "prereg_study26.json")
REG = json.load(open(REGF)) if os.path.exists(REGF) else None
TAG = "dev" if DEV else "test"
ARMS = ["plain", "guide", "val", "guide+val"]
BUDGETS = [("cpu", 0.05), ("cpu", 0.1), ("cpu", 0.31), ("cpu", 1.0), ("cpu", 3.0), ("search", 1.0), ("exec", 10 ** 6), ("exec", 10 ** 7)]


def tree_size(t):
    n_in, prog, memo = len(t["sig"]), t["prog"], {}

    def sz(v):
        if v < n_in:
            return 0
        if v not in memo:
            f, args = prog[v - n_in]
            memo[v] = 1 + sum(sz(a) for a in args)
        return memo[v]
    return sz(n_in + len(prog) - 1)


def load():
    ts = pickle.load(open(f"{CACHE}/tasks26_{TAG}.pkl", "rb"))
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(f"{RES}/results26_{TAG}_*_*of*.json")):
        r = json.load(open(f))
        for arm, rows in r["arms"].items():
            for i, x in zip(r["idx"], rows):
                runs[arm][i].append(dict(x, guide=r["guide_s"] if "guide" in arm else 0.0))
    return ts, runs


def hit(x, budget, what):
    ok = bool(x["right"]) if what == "right" else x["lines"] is not None
    if not ok:
        return False
    kind, b = budget
    if kind == "exec":
        return x["exec_fit"] is not None and x["exec_fit"] <= b
    t = x["cpu"] + (x["guide"] if kind == "cpu" else 0.0)
    return t <= b


def per_task(runs, arm, idx, budget, what="right"):
    return np.array([np.mean([hit(x, budget, what) for x in runs[arm][i]]) for i in idx])


def boot(d, seed, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return [round(100 * float(d.mean()), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]


def bname(b):
    return f"{b[0]} {b[1]:g}"


def main():
    ts, runs = load()
    out = {"tag": TAG, "cells": {}, "tests": {}}
    lines = []
    cells = sorted({(t["split"], len(t["prog"])) for t in ts})
    for split, L in cells:
        idx = [i for i, t in enumerate(ts) if t["split"] == split and len(t["prog"]) == L and all(i in runs[a] for a in ARMS)]
        if not idx:
            continue
        cell = {"tasks": len(idx)}
        for arm in ARMS:
            cell[arm] = {bname(b): {w: round(100 * float(per_task(runs, arm, idx, b, w).mean()), 1) for w in ("right", "fits")} for b in BUDGETS}
        # programs that reuse a result (tree larger than the lines) against tree-shaped ones, 3 s
        for shape, cond in (("reuses a result", lambda t: tree_size(t) > len(t["prog"])), ("tree-shaped", lambda t: tree_size(t) == len(t["prog"]))):
            j = [i for i in idx if cond(ts[i])]
            cell[f"right at cpu 3, {shape}"] = {"tasks": len(j), **{a: round(100 * float(per_task(runs, a, j, ("cpu", 3.0)).mean()), 1) for a in ARMS}} if j else None
        out["cells"][f"{split} {L}"] = cell
        lines.append(f"\n{split}, {L}-line tasks ({len(idx)}): share right (fits), percent")
        lines.append("  budget        " + "".join(f"{a:>17s}" for a in ARMS))
        for b in BUDGETS:
            lines.append(f"  {bname(b):13s} " + "".join(f"{cell[a][bname(b)]['right']:10.1f} ({cell[a][bname(b)]['fits']:4.1f})" for a in ARMS))
        for shape in ("reuses a result", "tree-shaped"):
            lines.append(f"  right at 3 s, {shape}: {cell[f'right at cpu 3, {shape}']}")
    for t in (REG["tests"] if REG else []):
        idx = [i for i, x in enumerate(ts) if x["split"] == t["split"] and len(x["prog"]) == t["length"] and all(i in runs[a] for a in ARMS)]
        b = tuple(t["budget"])
        what = t.get("what_measured", "right")
        d = per_task(runs, t["a"], idx, b, what) - per_task(runs, t["b"], idx, b, what)
        m, lo, hi = boot(d, sum(map(ord, t["id"])))
        verdict = f"{t['a']} ahead" if lo > 0 else f"{t['b']} ahead" if hi < 0 else "inconclusive"
        out["tests"][t["id"]] = {"what": t["what"], "difference": m, "interval": [lo, hi], "tasks": len(idx), "outcome": verdict, "forecast": t.get("forecast")}
        lines.append(f"{t['id']}: {t['what']}: {m:+.1f} ({lo:+.1f} to {hi:+.1f}) on {len(idx)} tasks -> {verdict}")
    # how many of the programs that fit are right, at 3 s, and the scorer's work
    for arm in ARMS:
        fits = [x for i in runs[arm] for x in runs[arm][i] if x["lines"] is not None and x["cpu"] + x["guide"] <= 3.0]
        out.setdefault("right among fits (3 s, all cells)", {})[arm] = round(100 * float(np.mean([bool(x["right"]) for x in fits])), 1) if fits else None
        rows = [x for i in runs[arm] for x in runs[arm][i]]
        out.setdefault("values scored per CPU second", {})[arm] = round(sum(x["scored"] for x in rows) / max(1e-9, sum(x["cpu_end"] for x in rows)))
        out.setdefault("executed lines per CPU second", {})[arm] = round(sum(x["exec"] for x in rows) / max(1e-9, sum(x["cpu_end"] for x in rows)))
    lines.append(f"\nright among fits (3 s): {out['right among fits (3 s, all cells)']}")
    lines.append(f"executed lines per CPU second: {out['executed lines per CPU second']}")
    lines.append(f"values scored per CPU second: {out['values scored per CPU second']}")
    json.dump(out, open(f"{RES}/summary_study26{'_dev' if DEV else ''}.json", "w"), indent=1)
    open(f"{RES}/analysis_study26{'_dev' if DEV else ''}_output.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
