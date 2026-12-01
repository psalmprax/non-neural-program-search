"""Study 28: analysis. python3 analyze_study28.py [tag]   (tag: test28, the default, or dev)

Per vocabulary and program length: share right (fits the five examples within the budget and gives the reference
program's output on 20 fresh inputs) and share that fits, per task the mean over the runs (three orders of the
functions, each with its training seed); paired bootstrap over tasks, 10,000 resamples, 95% interval. Budgets: CPU
seconds (no arm here has a guide, so the search's time is the whole time) and executed lines. On a development set
the registered tests are shown as estimates only.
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
TAG = sys.argv[1] if len(sys.argv) > 1 else "test28"
DEV = TAG.startswith("dev")
REGF = os.path.join(HERE, "..", "docs", "prereg_study28.json")
REG = json.load(open(REGF)) if os.path.exists(REGF) else None
VOCS = ("il", "st", "bv")
BUDGETS = [("cpu", 0.1), ("cpu", 0.31), ("cpu", 1.0), ("cpu", 3.0), ("exec", 10 ** 6), ("exec", 10 ** 7)]


def bname(b):
    return f"{b[0]} {b[1]:g}"


def hit(x, budget, what="right"):
    ok = bool(x["right"]) if what == "right" else x["lines"] is not None
    if not ok:
        return False
    kind, b = budget
    if kind == "exec":
        return x["exec_fit"] is not None and x["exec_fit"] <= b
    return x["cpu"] + x.get("guide", 0.0) <= b


def boot(d, seed, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return [round(100 * float(d.mean()), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]


def load(voc):
    ts = pickle.load(open(f"{CACHE}/tasks28_{voc}_{TAG}.pkl", "rb"))
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(f"{RES}/results28_{voc}_{TAG}_*of*.json")):
        r = json.load(open(f))
        for arm, rows in r["arms"].items():
            for i, x in zip(r["idx"], rows):
                runs[arm][i].append(x)
    return ts, runs


def per_task(runs, arm, idx, budget, what="right"):
    return np.array([np.mean([hit(x, budget, what) for x in runs[arm][i]]) for i in idx])


def main():
    out = {"tag": TAG, "vocabularies": {}, "tests": {}}
    lines = []
    data = {}
    for voc in VOCS:
        if not os.path.exists(f"{CACHE}/tasks28_{voc}_{TAG}.pkl"):
            continue
        ts, runs = load(voc)
        data[voc] = (ts, runs)
        arms = [a for a in (REG["arms"] if REG and not DEV else sorted(runs, key=lambda a: (a != "plain", "@" in a, a))) if a in runs]
        V = {}
        for L in sorted({len(t["prog"]) for t in ts}, reverse=True):
            idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L and all(i in runs[a] for a in arms)]
            if not idx:
                continue
            cell = {"tasks": len(idx)}
            for arm in arms:
                cell[arm] = {bname(b): {w: round(100 * float(per_task(runs, arm, idx, b, w).mean()), 1) for w in ("right", "fits")} for b in BUDGETS}
            V[f"{L} lines"] = cell
            lines.append(f"\n{voc}, {L}-line tasks ({len(idx)}): share right (fits), percent")
            lines.append("  budget        " + "".join(f"{a[:14]:>16s}" for a in arms))
            for b in BUDGETS:
                lines.append(f"  {bname(b):13s} " + "".join(f"{cell[a][bname(b)]['right']:9.1f} ({cell[a][bname(b)]['fits']:4.1f})" for a in arms))
        speed = {}
        for arm in arms:
            rows = [x for i in runs[arm] for x in runs[arm][i]]
            cpu = max(1e-9, sum(x["cpu_end"] for x in rows))
            speed[arm] = {"lines per CPU second": round(sum(x["exec"] for x in rows) / cpu), "values scored per CPU second": round(sum(x["scored"] for x in rows) / cpu)}
            fits = [x for i in runs[arm] for x in runs[arm][i] if x["lines"] is not None and x["cpu"] <= 3.0]
            speed[arm]["right among fits within 3 s"] = round(100 * float(np.mean([bool(x["right"]) for x in fits])), 1) if fits else None
        V["speed and precision"] = speed
        lines.append(f"  {voc} speed and precision: {speed}")
        out["vocabularies"][voc] = V
    for t in (REG["tests"] if REG else []):
        if t["voc"] not in data:
            continue
        ts, runs = data[t["voc"]]
        if t["a"] not in runs or t["b"] not in runs:
            continue
        idx = [i for i, x in enumerate(ts) if len(x["prog"]) == t["length"] and i in runs[t["a"]] and i in runs[t["b"]]]
        b, what = tuple(t["budget"]), t.get("what_measured", "right")
        d = per_task(runs, t["a"], idx, b, what) - per_task(runs, t["b"], idx, b, what)
        m, lo, hi = boot(d, sum(map(ord, t["id"])))
        verdict = f"{t['a']} ahead" if lo > 0 else f"{t['b']} ahead" if hi < 0 else "inconclusive"
        out["tests"][t["id"]] = {"what": t["what"], "difference": m, "interval": [lo, hi], "tasks": len(idx), "outcome": verdict, "forecast": t.get("forecast")}
        lines.append(f"{t['id']}: {t['what']}: {m:+.1f} ({lo:+.1f} to {hi:+.1f}) on {len(idx)} tasks -> {verdict}{' (development estimate)' if DEV else ''}")
    sfx = "" if TAG == "test28" else f"_{TAG}"
    json.dump(out, open(f"{RES}/summary_study28{sfx}.json", "w"), indent=1)
    open(f"{RES}/analysis_study28{sfx}_output.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
