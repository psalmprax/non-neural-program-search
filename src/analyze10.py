"""Tenth study: the combined loop (built features + library as actions and feature programs + matching
in round 0) against the best earlier loop (study 5's L+) on the same pools. Re-executes every reported
solution, tests T3 (fixed in advance), writes summary10.json."""
import paths  # results are read from and written to ../results
import json

import numpy as np

from dsl import make_dataset, run, TOK, MAXLEN

assert MAXLEN == 7, "run with TN_MAXLEN=7"
POOLS = (10, 11, 12, 13, 14)
n, A, B = 0, [], []
for s in POOLS:
    pool = make_dataset(1000, "idiom", 5000 + s)
    a = json.load(open(f"results10_loop_idiom_L7_{s}.json"))["arms"]["ALL"]
    b = json.load(open(f"results5_loop_idiom_L7_{s}_s10.json"))["arms"]["L+"]
    for v in (a, b):
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= k) for k in range(6)]
        for t, p in zip(pool, v["progs"]):
            if p is not None:
                assert len(p) <= 7 and [run([TOK[x] for x in p], q) for q in t["ins"]] == t["outs"]
                n += 1
    A.append(a["curve"])
    B.append(b["curve"])
A, B = np.array(A), np.array(B)
print(f"{n} reported solutions re-executed on regenerated pools, all correct")
print("combined loop       " + " ".join(f"{x:6.1f}" for x in A.mean(0)) + f"   end per pool {A[:, -1].tolist()}")
print("study 5's best loop " + " ".join(f"{x:6.1f}" for x in B.mean(0)) + f"   end per pool {B[:, -1].tolist()}")
de = (A[:, -1] - B[:, -1]).tolist()
da = (A[:, 1:].mean(1) - B[:, 1:].mean(1)).tolist()
print(f"end of loop: per pool {de}, mean {np.mean(de):+.1f}, ahead in {sum(x > 0 for x in de)} of 5")
print(f"mean over rounds 1-5: per pool {[round(x, 1) for x in da]}, mean {np.mean(da):+.1f}, ahead in {sum(x > 0 for x in da)} of 5")
v = "PASS" if all(x > 0 for x in de) else ("FAIL" if np.mean(de) < 0 else "INCONCLUSIVE")
print(f"-> T3: {v}")
json.dump({"combined": A.tolist(), "study5_best": B.tolist(), "end_diff": de, "area_diff": da, "T3_verdict": v, "solutions_checked": n},
          open("summary10.json", "w"), indent=1)
