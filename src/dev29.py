"""Study 29 development summary: share right per arm and budget, per cell, for one batch of dev runs.
python3 dev29.py <sub>   (e.g. a)"""
import collections
import glob
import json
import pickle
import sys

import numpy as np

import run29

sub = sys.argv[1]
for voc in run29.VOCS:
    fs = sorted(glob.glob(f"{run29.RES}/results29_{voc}_dev_{sub}_[0-9]_*of*.json"))
    if not fs:
        continue
    ts = run29.load_tasks(voc, "dev")
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in fs:
        r = json.load(open(f))
        for arm, rows in r["arms"].items():
            for i, x in zip(r["idx"], rows):
                runs[arm][i].append(x)
    arms = list(runs)
    for L in sorted({len(t["prog"]) for t in ts}, reverse=True):
        idx = [i for i in runs[arms[0]] if len(ts[i]["prog"]) == L and all(i in runs[a] for a in arms)]
        if not idx:
            continue
        print(f"{voc} {L} lines, {len(idx)} tasks, {len(runs[arms[0]][idx[0]])} runs each")
        for a in arms:
            v = [100 * np.mean([np.mean([bool(x["right"]) and x["cpu"] <= b for x in runs[a][i]]) for i in idx]) for b in (0.1, 0.31, 1, 3)]
            ro = np.mean([x["ran_out"] for i in idx for x in runs[a][i]])
            pre = np.mean([x["pre"] for i in idx for x in runs[a][i]])
            print(f"   {a:16s} " + " ".join(f"{b:>5g}s {x:5.1f}" for b, x in zip((0.1, 0.31, 1, 3), v)) + f"   ran out {ro:.2f}  pre {pre * 1000:.1f} ms")
