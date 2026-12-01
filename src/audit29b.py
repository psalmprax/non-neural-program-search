"""Study 29 audit (exploratory, on study 28's test tasks, already open): how much CPU time do the study 29 pair
filters save, measured on the same work? For the first 40 tasks of each study 28 cell, plain and gen (order 1,
training seed 32): the study 28 engine (build A) runs for 1 CPU second and its count of candidates run, n, is kept;
then A and the study 29 engine (B) each run until n + 1 candidates (no time limit). The two must run the same
candidates and find the same program; their CPU times are compared. Run solo.
python3 audit29b.py <voc> <dir of build A> -> results/audit29b_<voc>.json"""
import importlib.util
import json
import os
import sys

import run28
import vocab
import xe

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main(voc, build_a):
    spec = importlib.util.spec_from_file_location("xe_a", os.path.join(build_a, "xe.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    V = run28.V_(voc)
    EA, EB = m.Engine(V), xe.Engine(V)
    for E in (EA, EB):
        E.set_lazy(True)
    ts = run28.load_tasks(voc, "test28")
    out = {}
    for L in run28.cells(voc):
        idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L][:40]
        for arm in ("plain", "gen"):
            if arm == "gen":
                run28.use_scorer(EA, voc, 32, "gen"); run28.use_scorer(EB, voc, 32, "gen")
            kw = dict(model=arm == "gen", zref=-3, maxl=L, perm=vocab.order(V, 1))
            ca = cb = 0.0
            pa = pb = same = found = 0
            for i in idx:
                n = EA.search(ts[i], time_limit=1.0, **kw)["exec"] + 1     # + 1: the limit stops before the n-th candidate
                a = EA.search(ts[i], max_exec=n, **kw)
                b = EB.search(ts[i], max_exec=n, **kw)
                same += (a["exec"], a["prog"], a["values"]) == (b["exec"], b["prog"], b["values"])
                found += a["prog"] is not None
                ca += a["cpu"]; cb += b["cpu"]; pa += a["pairs"]; pb += b["pairs"]
            res = {"tasks": len(idx), "same candidates, values and program": same, "found": found, "CPU seconds A": round(ca, 2), "CPU seconds B": round(cb, 2),
                   "A / B": round(ca / cb, 3), "argument pairs looked at A": pa, "argument pairs looked at B": pb}
            out[f"{L} lines {arm}"] = res
            print(voc, L, arm, res, flush=True)
    json.dump(out, open(f"{RES}/audit29b_{voc}.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
