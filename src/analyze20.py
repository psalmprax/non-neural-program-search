"""Study 15, loop analysis (H5, H6c): the all-parts loop of study 13 (ALLd, 600 candidates; _d600) against the same
loop with the guide replaced by an ensemble (geometric mean) of trees and a neural net (_gnn) or trees and a tensor
train (_gtt), and with practice tasks sampled from the 4-gram & Kraus (4 operators, D=12) ensemble (_sqe), pools
10-14. Re-executes every reported solution, writes summary20.json.

Each variant: PASS if it ends higher than the study-13 loop in all five pools; FAIL if it ends lower on average;
otherwise INCONCLUSIVE. Fixed before the pools were run (development pool 100: trees & neural net 964, trees &
tensor train 959, plain loop 957)."""
import paths  # results are read from and written to ../results
import json, os

import numpy as np

from dsl import make_dataset, run, TOK, MAXLEN

assert MAXLEN == 7, "run with TN_MAXLEN=7"
POOLS = (10, 11, 12, 13, 14)
ARMS = {"study 13 all-parts loop": "_d600", "H5 guide: trees & neural net": "_gnn",
        "H5 guide: trees & tensor train": "_gtt", "H6c practice tasks from 4-gram & Kraus (D=12, 4 ops)": "_sqe"}
C, E, n = {}, {}, 0
for s in POOLS:
    pool = make_dataset(1000, "idiom", 5000 + s)
    for k, tag in ARMS.items():
        f = f"results10_loop_idiom_L7_{s}{tag}.json"
        if not os.path.exists(f):
            continue
        v = json.load(open(f))["arms"]["ALLd"]
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= r) for r in range(6)]
        for t, p in zip(pool, v["progs"]):
            if p is not None:
                assert len(p) <= 7 and [run([TOK[x] for x in p], q) for q in t["ins"]] == t["outs"]
                n += 1
        C.setdefault(k, {})[s] = v["curve"]
        E.setdefault(k, {})[s] = v["executions"]
print(f"{n} reported solutions re-executed on regenerated pools, all correct")
base = "study 13 all-parts loop"
summ = {"curves": {k: v for k, v in C.items()}, "executions": E, "solutions_checked": n}
for k in ARMS:
    if k not in C or len(C[k]) < len(POOLS):
        print(f"{k}: {len(C.get(k, {}))} of 5 pools done")
        continue
    M = np.array([C[k][s] for s in POOLS])
    print(f"{k:42s} " + " ".join(f"{x:6.1f}" for x in M.mean(0)) + f"   end per pool {M[:, -1].tolist()}   executions {np.mean(list(E[k].values())):.0f}")
    if k != base:
        d = [C[k][s][-1] - C[base][s][-1] for s in POOLS]
        v = "PASS" if all(x > 0 for x in d) else ("FAIL" if np.mean(d) < 0 else "INCONCLUSIVE")
        print(f"    vs study 13: {d}, mean {np.mean(d):+.1f} -> {v}")
        summ[k] = {"diff": d, "verdict": v}
json.dump(summ, open("summary20.json", "w"), indent=1)
