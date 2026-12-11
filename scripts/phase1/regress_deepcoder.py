"""The package's DeepCoder-style results against the studies' stored ones, for the arms that need no neural net.

Usage: python3 regress_deepcoder.py SRC_DIR RESULTS_DIR
nnps.regress also runs the arms with the neural guide, which need jax; this checks the other two the same way
(candidates and programs of seed 3's 300 tasks), and runs the per-line arm a second time through
nnps.search.LineSearchEngine with SearchBudget(max_evaluations=10_000), which must give the same candidates.
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(sys.argv[1]))
from nnps import Config, System, SearchBudget                 # noqa: E402

results = sys.argv[2]
ok = True
checks = (
    ("trees, study 11's search", Config(depth_guides="off", state_model="off"), 10000, "results11_3_hyb.json", "trees"),
    ("per-line guide, study 16's search", Config(state_model="off"), 10000, "results16_scale_3.json", "lines"),
    ("per-line guide through LineSearchEngine", Config(state_model="off"), SearchBudget(max_evaluations=10000), "results16_scale_3.json", "lines"),
)
for label, cfg, budget, file, arm in checks:
    want = json.load(open(os.path.join(results, file)))["results"][arm]
    got = System(cfg, log=lambda m: None).solve_deepcoder(seed=3, budget=budget)
    bad = [k for k in ("cands", "progs") if got[k] != want[k]]
    print(f"{label}, seed 3, 300 tasks: {'IDENTICAL' if not bad else 'DIFFERENT in ' + ', '.join(bad)}", flush=True)
    ok &= not bad
print("ALL IDENTICAL" if ok else "REGRESSION FAILED", flush=True)
