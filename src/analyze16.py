"""Sixteenth analysis (H2): every winning loop part together (library as actions, matching round 0,
practice tasks, 600 candidates per unsolved task per round; ALLd with B_ROUND=600) against the
practice-task loop at 300 candidates (study 12) and the 600-candidate loop without practice tasks
(T3d control), pools 10-14. Re-executes every reported solution, writes summary16.json.

H2 (fixed before the pools were run): PASS if it ends above both comparison loops in all five pools;
FAIL if it ends below the 600-candidate loop without practice tasks on average; otherwise INCONCLUSIVE."""
import paths  # results are read from and written to ../results
import json

import numpy as np

from dsl import make_dataset, run, TOK, MAXLEN

assert MAXLEN == 7, "run with TN_MAXLEN=7"
POOLS = (10, 11, 12, 13, 14)
F = {"all parts (practice tasks, 600)": ("_d600", "ALLd"), "practice tasks, 300": ("_dream", "ALLd"),
     "no practice tasks, 600": ("_b600", "ALL")}
n, C, E = 0, {k: [] for k in F}, {k: [] for k in F}
for s in POOLS:
    pool = make_dataset(1000, "idiom", 5000 + s)
    for k, (tag, arm) in F.items():
        v = json.load(open(f"results10_loop_idiom_L7_{s}{tag}.json"))["arms"][arm]
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= r) for r in range(6)]
        for t, p in zip(pool, v["progs"]):
            if p is not None:
                assert len(p) <= 7 and [run([TOK[x] for x in p], q) for q in t["ins"]] == t["outs"]
                n += 1
        C[k].append(v["curve"])
        E[k].append(v["executions"])
print(f"{n} reported solutions re-executed on regenerated pools, all correct")
C = {k: np.array(v) for k, v in C.items()}
for k in F:
    print(f"{k:34s} " + " ".join(f"{x:6.1f}" for x in C[k].mean(0)) + f"   end per pool {C[k][:, -1].tolist()}   executions {np.mean(E[k]):.0f}")
a = C["all parts (practice tasks, 600)"][:, -1]
d1 = (a - C["practice tasks, 300"][:, -1]).tolist()
d2 = (a - C["no practice tasks, 600"][:, -1]).tolist()
print(f"vs practice tasks at 300: {d1}, mean {np.mean(d1):+.1f}")
print(f"vs no practice tasks at 600: {d2}, mean {np.mean(d2):+.1f}")
v = "PASS" if all(x > 0 for x in d1 + d2) else ("FAIL" if np.mean(d2) < 0 else "INCONCLUSIVE")
print(f"-> H2: {v}")
json.dump({k: C[k].tolist() for k in F} | {"executions": E, "diff_vs_dream300": d1, "diff_vs_b600": d2, "H2_verdict": v,
           "solutions_checked": n}, open("summary16.json", "w"), indent=1)
