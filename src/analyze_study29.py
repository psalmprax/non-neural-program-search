"""Study 29: analysis. python3 analyze_study29.py [tag]   (tag: test29, the default, or dev)

Per vocabulary and program length: share right (fits the five examples within the budget and gives the reference
program's output on 20 fresh inputs), per task the mean over the runs (three orders of the functions, each with its
training seed); paired bootstrap over tasks, 10,000 resamples, 95% interval, two-sided p from the same resamples.
The primary tests are judged after Holm's correction over the six primary tests; the others by their interval.
Budgets: CPU seconds, the per-task prediction of arm t0 included.

Arms computed from the runs (no extra search): plain_nr and gen_nr, the same runs without the restart (a run that
restarted counts as no program, as the search of study 28 would have ended there); portfolio, plain and gen sharing
one CPU in equal slices with separate stores (a task is solved by time b if either solves it by b / 2).

On the development set (stage A for order 1, stage B for orders 2 and 3, with the chosen lambdas; alternation from
its own runs) the registered tests are shown as estimates.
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
CHOSEN = {"static@0.5": "static", "t0@0.5": "t0", "gen_static@0.5": "gen_static"}     # development, stage A


def hit(x, b):
    return bool(x["right"]) and x["cpu"] is not None and x["cpu"] <= b


def load(voc, sub):
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(f"{RES}/results29_{voc}_{TAG}{'_' + sub if sub else ''}_[0-9]_*of*.json")):
        r = json.load(open(f))
        for arm, rows in r["arms"].items():
            for i, x in zip(r["idx"], rows):
                runs[arm][i].append(x)
    return runs


def load_all(voc):
    if DEV:
        a, b = load(voc, "a"), load(voc, "b")
        main = {}
        for arm, per in a.items():
            name = CHOSEN.get(arm, arm)
            if "@" in name or name not in b:
                continue
            main[name] = {i: list(rows) + list(b[name][i]) for i, rows in per.items() if i in b[name]}
        alt = load(voc, "alt")                  # alternation in threads (stages A and B had whole-bucket turns)
        if "alt" in alt:
            main["alt"] = dict(alt["alt"])
    else:
        main = load(voc, "")
    R = {}
    for arm, per in list(main.items()) + list(load(voc, "pooled").items()):
        R[arm] = {i: sorted(rows, key=lambda x: x["order"]) for i, rows in per.items()}
    for arm in ("plain", "gen"):
        if arm in R:
            R[arm + "_nr"] = {i: [dict(x, right=False, cpu=None) if x.get("restarted") else x for x in rows] for i, rows in R[arm].items()}
    if "plain" in R and "gen" in R:
        port = {}
        for i in R["plain"]:
            if i not in R["gen"]:
                continue
            rows = []
            for p, g in zip(R["plain"][i], R["gen"][i]):
                t = [2 * x["cpu"] for x in (p, g) if x["right"] and x["cpu"] is not None]
                rows.append({"order": p["order"], "right": bool(t), "cpu": min(t) if t else None, "lines": 1 if t else None})
            port[i] = rows
        R["portfolio"] = port
    long = {arm: dict(per) for arm, per in load(voc, "long").items()}
    return R, long


def per_task(R, arm, idx, b):
    return np.array([np.mean([hit(x, b) for x in R[arm][i]]) for i in idx])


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
    data = {v: load_all(v) for v in ts}
    out = {"tag": TAG, "cells": {}, "tests": {}, "diagnostics": {}}
    lines = []
    for voc in ts:
        R, long = data[voc]
        for L in sorted({len(t["prog"]) for t in ts[voc]}, reverse=True):
            cidx = {i for i, t in enumerate(ts[voc]) if len(t["prog"]) == L}
            arms = sorted((a for a in R if cidx & set(R[a])), key=lambda a: (a not in ("plain", "plain_nr"), a))
            if not arms:
                continue
            idx = sorted(i for i in cidx if all(i in R[a] for a in arms))
            if not idx:
                continue
            key = f"{voc} {L}"
            cell = {"tasks": len(idx), "runs per task": len(R[arms[0]][idx[0]])}
            for arm in arms:
                cell[arm] = {f"{b:g} s": round(100 * float(per_task(R, arm, idx, b).mean()), 1) for b in BUDGETS}
                rows = [x for i in idx for x in R[arm][i]]
                if "exec" in rows[0] and not arm.endswith("_nr"):
                    out["diagnostics"].setdefault(key, {})[arm] = {
                        "runs that went through every candidate without a fit and restarted (share)": round(float(np.mean([bool(x.get("restarted")) for x in rows])), 3),
                        "fits that are wrong on fresh inputs (share of fits)": round(float(np.mean([not x["right"] for x in rows if x["lines"] is not None])), 3)
                        if any(x["lines"] is not None for x in rows) else None,
                        "prediction CPU seconds (mean)": round(float(np.mean([x.get("pre", 0.0) for x in rows])), 4),
                        "candidates run per CPU second (mean of runs)": round(float(np.mean([x["exec"] / max(x["cpu_end"], 1e-6) for x in rows])))}
                lines.append(f"{key:6s} {arm:12s} " + "  ".join(f"{b:g}s {cell[arm][f'{b:g} s']:5.1f}" for b in BUDGETS))
            out["cells"][key] = cell
        if long:
            Lh = max(len(t["prog"]) for t in ts[voc])
            idx = sorted(long["plain"])
            out["cells"][f"{voc} {Lh} long plain"] = {"tasks": len(idx), **{f"{b:g} s": round(100 * float(per_task(long, "plain", idx, b).mean()), 1)
                                                                          for b in BUDGETS + [10.0, 30.0]}}
            ratios = []
            for i in idx:
                g = [x for x in R["gen"].get(i, []) if x["order"] == 1]
                if not g or not hit(g[0], 3.0):
                    continue
                p = long["plain"][i][0]
                tp = p["cpu"] if (p["right"] and p["cpu"] is not None) else None
                ratios.append({"task": i, "gen seconds": round(g[0]["cpu"], 3), "plain seconds": None if tp is None else round(tp, 3),
                               "ratio (at least, if plain is censored)": round((tp if tp is not None else 30.0) / max(g[0]["cpu"], 1e-3), 1),
                               "plain censored at 30 s": tp is None})
            out["diagnostics"][f"{voc} {Lh} speed-up of gen over plain"] = {
                "tasks that gen (order 1) gets right within 3 s, of the subset": len(ratios),
                "median ratio (a lower bound where plain is censored)": float(np.median([r["ratio (at least, if plain is censored)"] for r in ratios])) if ratios else None,
                "plain not right within 30 s": sum(r["plain censored at 30 s"] for r in ratios), "tasks": ratios}
    tests = REG["tests"] if REG else []
    res = {}
    for n, t in enumerate(tests):
        voc, L = t["vocabulary"], t["length"]
        if voc not in ts:
            continue
        R = data[voc][0]
        if t["a"] not in R or t["b"] not in R:
            continue
        idx = sorted(i for i, x in enumerate(ts[voc]) if len(x["prog"]) == L and i in R[t["a"]] and i in R[t["b"]])
        if not idx:
            continue
        d = per_task(R, t["a"], idx, t["budget"]) - per_task(R, t["b"], idx, t["budget"])
        ci, p = boot(d, 29000 + n)
        res[t["id"]] = {"test": t, "tasks": len(idx), "difference (points)": ci[0], "95% interval": ci[1:], "p": round(p, 4),
                        "by interval": "a ahead" if ci[1] > 0 else ("b ahead" if ci[2] < 0 else "inconclusive")}
    ids = [t["id"] for t in tests if t.get("primary") and t["id"] in res]
    if ids:
        for i, s in zip(ids, holm([res[i]["p"] for i in ids])):
            res[i]["after Holm"] = ("a ahead" if res[i]["difference (points)"] > 0 else "b ahead") if s else "inconclusive"
    for i, r in res.items():
        r["verdict"] = r.get("after Holm", r["by interval"])
        r["as forecast"] = r["verdict"] == r["test"].get("forecast")
        t = r["test"]
        lines.append(f"{i:5s} {'P' if t.get('primary') else ' '} {t['vocabulary']} {t['length']} {t['a']} - {t['b']} @{t['budget']:g}s: "
                     f"{r['difference (points)']:+.1f} [{r['95% interval'][0]:+.1f}, {r['95% interval'][1]:+.1f}] p={r['p']:.4f} -> {r['verdict']}"
                     f"{'' if DEV else ' (forecast: ' + str(t.get('forecast')) + ')'}")
    out["tests"] = res
    ov = f"{RES}/overlap29_{TAG}.json"
    if os.path.exists(ov):
        out["overlap"] = json.load(open(ov))
        # registered check: the primary tests without the tasks that compute a training program's function
        drop = {v: {p for c in out["overlap"].get(v, {}).values() for p in c.get("positions", [])} for v in ts}
        if any(drop.values()):
            chk = {}
            for n, t in enumerate(tests):
                if not t.get("primary") or t["vocabulary"] not in ts:
                    continue
                R = data[t["vocabulary"]][0]
                idx = sorted(i for i, x in enumerate(ts[t["vocabulary"]]) if len(x["prog"]) == t["length"] and i in R[t["a"]] and i in R[t["b"]]
                             and i not in drop[t["vocabulary"]])
                d = per_task(R, t["a"], idx, t["budget"]) - per_task(R, t["b"], idx, t["budget"])
                ci, p = boot(d, 29000 + n)
                chk[t["id"]] = {"tasks": len(idx), "difference (points)": ci[0], "95% interval": ci[1:], "p": round(p, 4)}
            out["primary tests without overlapping tasks"] = chk
    json.dump(out, open(f"{RES}/analysis29_{TAG}.json", "w"), indent=1)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
