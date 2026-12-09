"""Does the package's search engine reproduce what study 22 recorded? Development seed 100 only.

Usage: python3 reproduce_study22_dev.py SRC_DIR CACHE_DIR RESULTS_DIR OUT.json
  CACHE_DIR    study 20-22 cache (tasks_100.pkl, guides_100.npz, model22_100_hand.npz, model22_100_fast.npz,
               sel_100_fast.json); these files are made by run20.py and run22.py and are not in the repository
  RESULTS_DIR  the repository's results/ (results22_dev_100_0of2.json, results22_dev_100_1of2.json)

Study 22 ran its registered arms on the 450 development tasks of seed 100 (150 each of 3, 4 and 5 lines) with
distsearch.search: D with no state model, E with the hand-written relations, F with the relations the system selected
(target side, compiled). Every arm used the per-line guide, states as sets and the output type on the last line,
cost w = 4 (lin, clip 8), at most 10,000 candidates. Here nnps.search.LineSearchEngine runs the same arms with the
same guides and models through nnps.search.RelationStateGuide, at most 10,000 candidates, and each task's outcome
is compared with the record: the same number of candidates and the same program when the record has a solution,
no solution within 10,000 candidates when it has none.
"""
import json
import os
import pickle
import sys
import time

sys.path.insert(0, os.path.abspath(sys.argv[1]))
import numpy as np                                            # noqa: E402

import distsearch as DS                                       # noqa: E402
import genrel as G                                            # noqa: E402
import deepcoder as DC                                        # noqa: E402
from nnps.search import FOUND, LineProblem, LineSearchEngine, RelationStateGuide, SearchBudget   # noqa: E402

cache, results, out = sys.argv[2], sys.argv[3], sys.argv[4]
tasks = pickle.load(open(os.path.join(cache, "tasks_100.pkl"), "rb"))["eval"]
z = np.load(os.path.join(cache, "guides_100.npz"))
start, stop = (int(x) for x in z["where_eval"])
guides = z["pl"][start:stop].astype(np.float64)


def model(name, relations):
    f = np.load(os.path.join(cache, f"model22_100_{name}.npz"))
    flat = {k: (int(f[k]) if k == "n" else np.ascontiguousarray(f[k])) for k in f.files}
    return DS.StateModel(flat, w=4.0, form="lin", clip=8.0, rel=relations)


selection = json.load(open(os.path.join(cache, "sel_100_fast.json")))["selection"]
arms = {"D": None, "E": RelationStateGuide(model("hand", DS.Target)),
        "F": RelationStateGuide(model("fast", G.FastGradedRel(selection)))}
recorded = {"idx": [], "arms": {k: [] for k in arms}}
for part in ("0of2", "1of2"):
    r = json.load(open(os.path.join(results, f"results22_dev_100_{part}.json")))
    recorded["idx"] += r["idx"]
    for k in arms:
        recorded["arms"][k] += r["arms"][k]

engine, budget = LineSearchEngine(dedup="set", last_type=True), SearchBudget(max_evaluations=10_000)
report = {"tasks": len(recorded["idx"]), "arms": {}}
t0 = time.time()
for name, guide in arms.items():
    same, differ, solved = 0, [], 0
    for j, i in enumerate(recorded["idx"]):
        rec = recorded["arms"][name][j]
        res = engine.search(LineProblem(tasks[i], guides[i]), guide, budget)
        mine = ([[DC.NAMES[f], list(a)] for f, a in res.candidates[0]], res.evaluations) if res.status == FOUND else (None, None)
        theirs = (rec["prog"], rec["cands"]) if rec["cands"] is not None and rec["cands"] <= 10_000 else (None, None)
        if mine == theirs:
            same += 1
        else:
            differ.append({"task": i, "recorded": theirs, "engine": mine})
        solved += res.status == FOUND
    report["arms"][name] = {"identical": same, "different": len(differ), "solved_within_10000": solved, "differences": differ[:20]}
    print(f"arm {name}: {same} of {len(recorded['idx'])} tasks identical to the record, {len(differ)} different; "
          f"solved {solved}", flush=True)
report["seconds"] = time.time() - t0
json.dump(report, open(out, "w"), indent=1)
