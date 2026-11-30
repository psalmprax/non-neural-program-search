"""Study 27, development summary: both development sets (seed 100; 'dev' of study 26, 40 tasks per cell, and 'dev2',
80 per cell), study 26's engine, order 1, one run per task. Gives the share right per arm, cell and budget, and the
development estimates of the registered tests. python3 dev27.py -> results/summary_study27_dev.json"""
import collections
import glob
import json
import os
import pickle

import numpy as np

from analyze_study26 import boot

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
BATCHES = {"dev": "b[15]", "dev2": "c[12]"}       # the batches with study 26's engine; b2-b4 (other engines) are in summary27_dev_batches.json
ARMS = ["plain", "val_hand", "val_gen", "val_genx", "guide+val_hand", "guide+val_hand@g05", "guide+val_hand@g025", "guide+val_hand@pres", "guide+val_hand@g05c2", "guide+val_gen", "guide+val_gen@g05"]


def hit(x, T, what="right"):
    return x["lines"] is not None and x["cpu"] + x["guide"] <= T and (bool(x["right"]) if what == "right" else True)


def main():
    tasks, runs = {}, collections.defaultdict(dict)
    for tag, pat in BATCHES.items():
        for i, t in enumerate(pickle.load(open(f"{CACHE}/tasks26_{tag}.pkl", "rb"))):
            tasks[(tag, i)] = t
        for f in sorted(glob.glob(f"{RES}/results27_{tag}_{pat}_s26_1_*of*.json")):
            r = json.load(open(f))
            for a, rows in r["arms"].items():
                for i, x in zip(r["idx"], rows):
                    runs[a][(tag, i)] = x
    out = {"sets": {k: sum(1 for t in tasks if t[0] == k) for k in BATCHES}, "cells": {}, "estimates": {}}
    for cell in ("bench 6", "habits 6", "bench 5"):
        idx = [k for k, t in tasks.items() if f"{t['split']} {len(t['prog'])}" == cell]
        out["cells"][cell] = {"tasks": len(idx)}
        for a in ARMS:
            ii = [k for k in idx if k in runs[a]]
            out["cells"][cell][a] = {"tasks": len(ii), **{f"right {T:g} s": round(100 * float(np.mean([hit(runs[a][k], T) for k in ii])), 1) for T in (0.1, 0.31, 1, 3)},
                                     "fits 1 s": round(100 * float(np.mean([hit(runs[a][k], 1, "fits") for k in ii])), 1)}
    reg = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study27.json")))["tests"] if os.path.exists(os.path.join(HERE, "..", "docs", "prereg_study27.json")) else []
    for t in reg:
        idx = [k for k, x in tasks.items() if x["split"] == t["split"] and len(x["prog"]) == t["length"] and k in runs[t["a"]] and k in runs[t["b"]]]
        T, what = t["budget"][1], t.get("what_measured", "right")
        d = np.array([hit(runs[t["a"]][k], T, what) - hit(runs[t["b"]][k], T, what) for k in idx], float)
        out["estimates"][t["id"]] = {"what": t["what"], "tasks": len(idx), "difference and interval": boot(d, 1)}
    json.dump(out, open(f"{RES}/summary_study27_dev.json", "w"), indent=1)
    for cell, c in out["cells"].items():
        print(cell, c["tasks"])
        for a in ARMS:
            print(f"  {a:22s}", c[a])
    for k, v in out["estimates"].items():
        print(k, v)


if __name__ == "__main__":
    main()
