"""Eighteenth analysis (H2c, compute control for H2): the all-parts loop (ALLd with 600 candidates) against
the same combined loop without them but with 800 candidates per unsolved task per round, about the same executions (780k)
(ALL, B_ROUND=800), on pools 10-14. Re-executes every reported solution, writes summary18.json.

H2c: PASS if ALLd ends higher than the compute-matched loop in all five pools; FAIL if lower on average;
otherwise INCONCLUSIVE. Fixed before the control was run."""
import paths  # results are read from and written to ../results
import json

import numpy as np

from dsl import make_dataset, run, TOK, MAXLEN

assert MAXLEN == 7, "run with TN_MAXLEN=7"
POOLS = (10, 11, 12, 13, 14)
n, D, C, ex = 0, [], [], []
for s in POOLS:
    pool = make_dataset(1000, "idiom", 5000 + s)
    d = json.load(open(f"results10_loop_idiom_L7_{s}_d600.json"))["arms"]["ALLd"]
    c = json.load(open(f"results10_loop_idiom_L7_{s}_b800.json"))["arms"]["ALL"]
    for v in (d, c):
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= k) for k in range(6)]
        for t, p in zip(pool, v["progs"]):
            if p is not None:
                assert len(p) <= 7 and [run([TOK[x] for x in p], q) for q in t["ins"]] == t["outs"]
                n += 1
    D.append(d["curve"])
    C.append(c["curve"])
    ex.append((d["executions"], c["executions"]))
D, C, ex = np.array(D), np.array(C), np.array(ex)
print(f"{n} reported solutions re-executed on regenerated pools, all correct")
print("all parts (600 candidates)          " + " ".join(f"{x:6.1f}" for x in D.mean(0)) + f"   end per pool {D[:, -1].tolist()}")
print("without, 800 candidates               " + " ".join(f"{x:6.1f}" for x in C.mean(0)) + f"   end per pool {C[:, -1].tolist()}")
de = (D[:, -1] - C[:, -1]).tolist()
print(f"end of loop: per pool {de}, mean {np.mean(de):+.1f}, ahead in {sum(x > 0 for x in de)} of 5")
print(f"primitive executions: with practice tasks {ex[:, 0].mean():.0f}, compute-matched control {ex[:, 1].mean():.0f} "
      f"(ratio {ex[:, 0].mean() / ex[:, 1].mean():.2f})")
v = "PASS" if all(x > 0 for x in de) else ("FAIL" if np.mean(de) < 0 else "INCONCLUSIVE")
print(f"-> H2c: {v}")
json.dump({"dream": D.tolist(), "control_b800": C.tolist(), "end_diff": de, "executions": ex.tolist(), "H2c_verdict": v,
           "solutions_checked": n}, open("summary18.json", "w"), indent=1)
