"""Twelfth study (T3b): the combined loop with practice tasks (ALLd, DreamCoder-style dreams sampled from
the system's own action distribution) against study 5's best loop (L+) and study 10's combined loop (ALL)
on the same pools. Re-executes every reported solution, tests T3b (fixed before the pools were run),
writes summary12.json.

T3b: PASS if ALLd ends higher than L+ in all five pools 10-14; FAIL if lower on average; otherwise
INCONCLUSIVE."""
import paths  # results are read from and written to ../results
import json

import numpy as np

from dsl import make_dataset, run, TOK, MAXLEN

assert MAXLEN == 7, "run with TN_MAXLEN=7"
POOLS = (10, 11, 12, 13, 14)
n, D, A, B, ex = 0, [], [], [], []
for s in POOLS:
    pool = make_dataset(1000, "idiom", 5000 + s)
    d = json.load(open(f"results10_loop_idiom_L7_{s}_dream.json"))["arms"]["ALLd"]
    a = json.load(open(f"results10_loop_idiom_L7_{s}.json"))["arms"]["ALL"]
    b = json.load(open(f"results5_loop_idiom_L7_{s}_s10.json"))["arms"]["L+"]
    for v in (d, a, b):
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= k) for k in range(6)]
        for t, p in zip(pool, v["progs"]):
            if p is not None:
                assert len(p) <= 7 and [run([TOK[x] for x in p], q) for q in t["ins"]] == t["outs"]
                n += 1
    D.append(d["curve"])
    A.append(a["curve"])
    B.append(b["curve"])
    ex.append((d["executions"], a["executions"], sum(r["dream_executions"] for r in d["rounds"])))
D, A, B = np.array(D), np.array(A), np.array(B)
print(f"{n} reported solutions re-executed on regenerated pools, all correct")
for name, M in (("with practice tasks (ALLd)", D), ("combined loop (ALL)       ", A), ("study 5's best loop (L+)  ", B)):
    print(name + " " + " ".join(f"{x:6.1f}" for x in M.mean(0)) + f"   end per pool {M[:, -1].tolist()}")
de = (D[:, -1] - B[:, -1]).tolist()
da = (D[:, 1:].mean(1) - B[:, 1:].mean(1)).tolist()
dd = (D[:, -1] - A[:, -1]).tolist()
print(f"end of loop vs L+: per pool {de}, mean {np.mean(de):+.1f}, ahead in {sum(x > 0 for x in de)} of 5")
print(f"end of loop vs ALL: per pool {dd}, mean {np.mean(dd):+.1f}")
print(f"mean over rounds 1-5 vs L+: per pool {[round(x, 1) for x in da]}, mean {np.mean(da):+.1f}")
ex = np.array(ex)
print(f"primitive executions: ALLd {ex[:, 0].mean():.0f} (of which practice tasks {ex[:, 2].mean():.0f}), ALL {ex[:, 1].mean():.0f}")
v = "PASS" if all(x > 0 for x in de) else ("FAIL" if np.mean(de) < 0 else "INCONCLUSIVE")
print(f"-> T3b: {v}")
json.dump({"dream": D.tolist(), "combined": A.tolist(), "study5_best": B.tolist(), "end_diff_vs_Lplus": de, "end_diff_vs_ALL": dd,
           "area_diff_vs_Lplus": da, "executions": ex.tolist(), "T3b_verdict": v, "solutions_checked": n},
          open("summary12.json", "w"), indent=1)
