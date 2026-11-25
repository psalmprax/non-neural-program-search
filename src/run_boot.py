"""Self-improvement loop in miniature. No reference programs are ever shown to the learner.

Round 0: blind search, 300 candidates per task. Rounds 1-5: train the proposer only on programs
it has found so far, then spend another 300 candidates on each still-unsolved task.
Control: blind search given the same total candidate budget (1800 per task) and no learning.
"""
import paths  # results are read from and written to ../results
import json
import random
import sys
import time

import numpy as np

from dsl import make_dataset, FEAT_CARD, V, MAXLEN, run
from chain import Chain
from proposers import MLPProposer, Uniform, make_batch, search

regime, kind, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
N_POOL, B_ROUND, ROUNDS, CHI = 1000, 300, 5, 32
pool = make_dataset(N_POOL, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)
t_start = time.time()

# control: blind with the full budget (also provides round 0 for everyone)
blind = [search(Uniform(), t, B_ROUND * (ROUNDS + 1)) for t in pool]
blind_curve = [sum(1 for c, _ in blind if c is not None and c <= B_ROUND * (r + 1)) for r in range(ROUNDS + 1)]
found = {i: list(p) for i, (c, p) in enumerate(blind) if c is not None and c <= B_ROUND}
curve, train_s = [len(found)], []
print(regime, kind, "round 0 (blind):", len(found), "| blind with same total budget:", blind_curve, flush=True)

for r in range(1, ROUNDS + 1):
    data = [{"feat": pool[i]["feat"], "prog": p} for i, p in sorted(found.items())]
    random.Random(seed * 100 + r).shuffle(data)
    k = max(20, len(data) // 10)
    va, tr = data[:k], data[k:]
    t0 = time.time()
    if kind == "born_tn":
        prop = Chain(FEAT_CARD, V, MAXLEN, CHI, "born", seed=seed)
        prop.fit_sweeps(make_batch(tr), make_batch(va), max_sweeps=150, patience=6, time_limit=120)
    else:
        prop = MLPProposer(hidden=(256, 256), seed=seed)
        prop.fit(tr, va)
    train_s.append(time.time() - t0)
    new = 0
    for i, t in enumerate(pool):
        if i in found:
            continue
        c, p = search(prop, t, B_ROUND)
        if c is not None:
            assert [run(list(p), a) for a in t["ins"]] == t["outs"]
            found[i] = list(p)
            new += 1
    curve.append(len(found))
    print(regime, kind, f"round {r}: +{new} -> {len(found)} solved (train {train_s[-1]:.0f}s)", flush=True)

json.dump({"regime": regime, "kind": kind, "seed": seed, "n_pool": N_POOL, "budget_per_round": B_ROUND,
           "curve": curve, "blind_same_budget_curve": blind_curve, "train_s": train_s,
           "solved_len": [len(p) for p in found.values()], "total_s": time.time() - t_start},
          open(f"results_boot_{regime}_{kind}_{seed}.json", "w"))
