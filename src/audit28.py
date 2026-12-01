"""Study 28 audit (after the test, exploratory): how much of a search is spent on candidates that are rejected before
they run, and whether the plain search is deterministic for a fixed order of the functions. Reruns the plain search
and the scorer on generated relations (order 1, training seed 32, 3 CPU seconds) on the first 30 tasks of each cell.
python3 audit28.py <voc> -> results/audit28_<voc>.json"""
import json
import os
import sys

import numpy as np

import run28
import vocab
import xe

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main(voc):
    V = run28.V_(voc)
    E = xe.Engine(V)
    E.set_lazy(True)
    ts = run28.load_tasks(voc, "test28")
    stored = {}
    for p in (0, 1):
        r = json.load(open(f"{RES}/results28_{voc}_test28_1_{p}of2.json"))
        for j, i in enumerate(r["idx"]):
            stored[i] = {a: r["arms"][a][j] for a in r["arms"]}
    out = {}
    pm = vocab.order(V, 1)
    for L in run28.cells(voc):
        idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L][:30]
        rows = {"plain": [], "gen": []}
        same = diff = 0
        for i in idx:
            for arm in ("plain", "gen"):
                if arm == "gen":
                    run28.use_scorer(E, voc, 32, "gen")
                r = E.search(ts[i], model=arm == "gen", zref=-3, maxl=L, time_limit=3.0, perm=pm)
                rows[arm].append(r)
                x = stored[i][arm]
                if x["lines"] is not None and x["cpu"] < 2.5 or r["lines"] is not None and r["cpu"] < 2.5:
                    ok = (r["exec_fit"], r["lines"]) == (x["exec_fit"], x["lines"])
                    same += ok; diff += not ok
        cell = {"tasks": len(idx), "reruns with a fit before 2.5 s, same lines at the fit and length as in the test": same, "different": diff}
        for arm, rs in rows.items():
            cpu = sum(r["cpu"] for r in rs)
            cell[arm] = {"executed lines per CPU s": round(sum(r["exec"] for r in rs) / cpu),
                         "argument pairs looked at per CPU s": round(sum(r["pairs"] for r in rs) / cpu),
                         "candidates rejected (too many lines) per CPU s": round(sum(r["rejected"] for r in rs) / cpu),
                         "pairs per executed line (median run)": round(float(np.median([r["pairs"] / max(1, r["exec"]) for r in rs])), 1),
                         "runs over 3.05 s": sum(r["cpu"] > 3.05 for r in rs), "longest run s": round(max(r["cpu"] for r in rs), 2)}
        out[f"{L} lines"] = cell
        print(voc, L, json.dumps(cell))
    json.dump(out, open(f"{RES}/audit28_{voc}.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
