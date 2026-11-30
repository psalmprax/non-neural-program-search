"""Study 27 development: share right (fits) within 1 and 3 CPU seconds end to end, for every batch, engine and arm,
by cell. python3 summarize27.py [tag]  ->  results/summary27_<tag>_batches.json"""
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


def main(tag="dev"):
    ts = pickle.load(open(f"{CACHE}/tasks26_{tag}.pkl", "rb"))
    out, merged = {}, collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(f"{RES}/results27_{tag}_*_*of*.json")):      # parts of one batch are merged
        r = json.load(open(f))
        key = os.path.basename(f)[len(f"results27_{tag}_"):-len(".json")].rsplit("_", 1)[0]
        for arm, rows in r["arms"].items():
            merged[key][arm] += list(zip(r["idx"], rows))
    for key, arms in merged.items():
        for arm, pairs in arms.items():
            cell = collections.defaultdict(lambda: collections.defaultdict(list))
            for i, x in pairs:
                c = f"{ts[i]['split']} {len(ts[i]['prog'])}"
                for T in (1.0, 3.0):
                    ok = x["lines"] is not None and x["cpu"] + x["guide"] <= T
                    cell[c][f"right {T:g}"].append(ok and bool(x["right"]))
                    cell[c][f"fits {T:g}"].append(ok)
            out[f"{key} | {arm}"] = {c: {m: round(100 * float(np.mean(v)), 1) for m, v in d.items()} for c, d in sorted(cell.items())}
    json.dump(out, open(f"{RES}/summary27_{tag}_batches.json", "w"), indent=1)
    cells = ["bench 6", "habits 6", "bench 5"]
    print(f"{'batch | arm':48s}" + "".join(f"{c + ' 1s/3s':>20s}" for c in cells))
    for k, v in out.items():
        print(f"{k:48s}" + "".join(f"{v[c]['right 1']:9.1f} /{v[c]['right 3']:6.1f}   " if c in v else f"{'':20s}" for c in cells))


if __name__ == "__main__":
    main(*sys.argv[1:])
