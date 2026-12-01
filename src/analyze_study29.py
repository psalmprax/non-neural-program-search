"""Study 29: analysis. python3 analyze_study29.py [tag]   (tag: test29, the default, or dev)

Per vocabulary and program length: share right (fits the five examples within the budget and gives the reference
program's output on 20 fresh inputs), per task the mean over the runs (three orders of the functions, each with its
training seed); paired bootstrap over tasks, 10,000 resamples, 95% interval, two-sided p from the same resamples.
The primary tests are judged after Holm's correction over the primary tests; the others by their interval. Budgets:
CPU seconds, the per-task prediction of arm t0 included. On a development set the registered tests are shown as
estimates only.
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
TAG = sys.argv[1] if len(sys.argv) > 1 else "test29"
DEV = TAG.startswith("dev")
REGF = os.path.join(HERE, "..", "docs", "prereg_study29.json")
REG = json.load(open(REGF)) if os.path.exists(REGF) else None
VOCS = ("il", "st", "bv")
BUDGETS = [0.1, 0.31, 1.0, 3.0]


def hit(x, b):
    return bool(x["right"]) and x["cpu"] is not None and x["cpu"] <= b


def load(voc, sub=""):
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    pat = f"{RES}/results29_{voc}_{TAG}{'_' + sub if sub else ''}_[0-9]_*of*.json"
    for f in sorted(glob.glob(pat)):
        r = json.load(open(f))
        for arm, rows in r["arms"].items():
            for i, x in zip(r["idx"], rows):
                runs[arm][i].append(x)
    return runs


def per_task(runs, arm, idx, b):
    return np.array([np.mean([hit(x, b) for x in runs[arm][i]]) for i in idx])


def boot(d, seed, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    p = min(1.0, 2 * min((np.sum(bs <= 0) + 1) / (n + 1), (np.sum(bs >= 0) + 1) / (n + 1))) if d.any() else 1.0
    return [round(100 * float(d.mean()), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)], float(p)


def holm(ps, alpha=0.05):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    ok, out = True, [False] * len(ps)
    for r, i in enumerate(order):
        ok = ok and ps[i] <= alpha / (len(ps) - r)
        out[i] = ok
    return out


def main():
    ts = {v: pickle.load(open(f"{CACHE}/tasks29_{v}_{TAG}.pkl", "rb")) for v in VOCS if os.path.exists(f"{CACHE}/tasks29_{v}_{TAG}.pkl")}
    runs = {(v, s): load(v, s) for v in ts for s in ("", "pooled", "long")}
    out = {"tag": TAG, "cells": {}, "tests": {}, "diagnostics": {}}
    lines = []
    for voc in ts:
        for L in sorted({len(t["prog"]) for t in ts[voc]}, reverse=True):
            for sub in ("", "pooled", "long"):
                R = runs[(voc, sub)]
                arms = sorted(R, key=lambda a: (a != "plain", "@" in a, a))
                idx = [i for i, t in enumerate(ts[voc]) if len(t["prog"]) == L and R and all(i in R[a] for a in arms)]
                if not idx or not arms:
                    continue
                key = f"{voc} {L}{' ' + sub if sub else ''}"
                cell = {"tasks": len(idx), "runs per task": len(R[arms[0]][idx[0]])}
                bs = BUDGETS + ([10.0, 30.0] if sub == "long" else [])
                for arm in arms:
                    cell[arm] = {f"{b:g} s": round(100 * float(per_task(R, arm, idx, b).mean()), 1) for b in bs}
                    rows = [x for i in idx for x in R[arm][i]]
                    out["diagnostics"].setdefault(key, {})[arm] = {
                        "ran out without a fit (share of runs)": round(float(np.mean([bool(x.get("ran_out")) for x in rows])), 3),
                        "cheaper derivations dropped (mean per run)": round(float(np.mean([x.get("cheaper_dropped", 0) for x in rows])), 1),
                        "fits that are wrong on fresh inputs (share of fits)": round(float(np.mean([not x["right"] for x in rows if x["lines"] is not None])), 3)
                        if any(x["lines"] is not None for x in rows) else None,
                        "prediction CPU seconds (mean)": round(float(np.mean([x.get("pre", 0.0) for x in rows])), 4)}
                    lines.append(f"{key:14s} {arm:14s} " + "  ".join(f"{b:g}s {cell[arm][f'{b:g} s']:5.1f}" for b in bs))
                out["cells"][key] = cell
    # registered tests
    tests = REG["tests"] if REG else []
    prim = [t for t in tests if t.get("primary")]
    res = {}
    for t in tests:
        voc, L, sub = t["vocabulary"], t["length"], t.get("runs", "")
        if voc not in ts:
            continue
        R = runs[(voc, sub)]
        if t["a"] not in R or t["b"] not in R:
            continue
        idx = [i for i, x in enumerate(ts[voc]) if len(x["prog"]) == L and i in R[t["a"]] and i in R[t["b"]]]
        d = per_task(R, t["a"], idx, t["budget"]) - per_task(R, t["b"], idx, t["budget"])
        ci, p = boot(d, 29000 + len(res))
        res[t["id"]] = {"test": t, "tasks": len(idx), "difference (points)": ci[0], "95% interval": ci[1:], "p": round(p, 4),
                        "by interval": "a ahead" if ci[1] > 0 else ("b ahead" if ci[2] < 0 else "inconclusive")}
    if prim:
        ids = [t["id"] for t in prim if t["id"] in res]
        sig = holm([res[i]["p"] for i in ids])
        for i, s in zip(ids, sig):
            d = res[i]["difference (points)"]
            res[i]["after Holm"] = ("a ahead" if d > 0 else "b ahead") if s else "inconclusive"
    for i, r in res.items():
        v = r.get("after Holm", r["by interval"])
        r["verdict"] = v
        r["as forecast"] = v == r["test"].get("forecast")
    out["tests"] = res
    for i, r in res.items():
        t = r["test"]
        lines.append(f"{i:5s} {'P' if t.get('primary') else ' '} {t['vocabulary']} {t['length']} {t['a']}-{t['b']} @{t['budget']:g}s: "
                     f"{r['difference (points)']:+.1f} [{r['95% interval'][0]:+.1f}, {r['95% interval'][1]:+.1f}] p={r['p']:.4f} -> {r['verdict']}"
                     f"{'' if DEV else ' (forecast ' + str(t.get('forecast')) + ')'}")
    # speed-up of gen over plain on the long runs: tasks gen gets right within 3 s (order 1)
    for voc in ts:
        L = max(len(t["prog"]) for t in ts[voc])
        Rl, Rm = runs[(voc, "long")], runs[(voc, "")]
        if "plain" not in Rl or "gen" not in Rm:
            continue
        ratios = []
        for i in Rl["plain"]:
            g = [x for x in Rm["gen"].get(i, []) if x["order"] == 1]
            if not g or not hit(g[0], 3.0):
                continue
            p = Rl["plain"][i][0]
            tp = p["cpu"] if (p["right"] and p["cpu"] is not None) else None
            ratios.append({"task": i, "gen seconds": g[0]["cpu"], "plain seconds": tp, "ratio at least": round((tp if tp else 30.0) / max(g[0]["cpu"], 1e-3), 1),
                           "plain censored at 30 s": tp is None})
        out["diagnostics"][f"{voc} {L} speed-up"] = {"tasks gen gets right within 3 s (of the long-run subset)": len(ratios),
                                                     "median ratio (lower bound)": float(np.median([r["ratio at least"] for r in ratios])) if ratios else None,
                                                     "plain not right within 30 s": sum(r["plain censored at 30 s"] for r in ratios), "tasks": ratios}
    ov = f"{RES}/overlap29_{TAG}.json"
    if os.path.exists(ov):
        out["overlap"] = json.load(open(ov))
    json.dump(out, open(f"{RES}/analysis29_{TAG}.json", "w"), indent=1)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
