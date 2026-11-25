"""How does blind search to completion scale with program length? First 40 tasks of the 7-step test set (seed 6),
20 s limit per task, compared with the learned searches' recorded times on the same tasks."""
import paths  # results are read from and written to ../results
import json, importlib, sys, time, types
from dsl import make_dataset, MAXLEN
assert MAXLEN == 7
sys.modules.setdefault("z3syn", types.ModuleType("z3syn"))      # run3_z3 imports it; not needed here
src = open("run3_z3.py").read().split("out = {")[0].replace("test = make_dataset(300, \"uniform\", 2000 + 60 + 3)[:N]", "")
ns = {}
exec(compile(src, "run3_z3_part", "exec"), ns)
test = make_dataset(300, "uniform", 2000 + 60 + 3)[:40]
res = []
for t in test:
    p, s, n = ns["blind_complete"](t, 20.0)
    res.append({"solved": p is not None, "secs": s, "execs": n})
r = json.load(open("results3_list_L7_6.json"))["results"]
out = {"blind_complete": res, "ref_len": [len(t["prog"]) for t in test],
       "forward_6000": {"solved": [c is not None for c in r["forward_6000"]["cands"][:40]], "secs": r["forward_6000"]["secs"][:40]},
       "lookahead": {"solved": [c is not None for c in r["lookahead"]["cands"][:40]], "secs": r["lookahead"]["secs"][:40]}}
json.dump(out, open("results3_blindL7.json", "w"))
import numpy as np
print("blind to completion, 7-step set: solved", sum(x["solved"] for x in res), "/ 40, total", round(sum(x["secs"] for x in res)), "s, median execs",
      int(np.median([x["execs"] for x in res])))
for k in ("forward_6000", "lookahead"):
    print(k, "solved", sum(out[k]["solved"]), "/ 40, total", round(sum(out[k]["secs"]), 1), "s")
