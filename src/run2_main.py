"""Second study, confirmatory run on FRESH seeds (3, 4, 5). One (regime, seed) per invocation.

Three information protocols, each with a neural baseline that gets identical inputs and search:
  prefix      : task features + prefix tokens + depth                    (what the first study used)
  exec/hand   : 15 hand features of (current lists -> target) + previous token + depth
  exec/both   : hand features + 45 grammar-generated features + previous token + depth
"""
import paths  # results are read from and written to ../results
import json
import sys
import time

import numpy as np

from dsl import make_dataset, FEAT_CARD, NAMES, run
import autofeat
import lab
import tt
from lab import Proto, evaluate, ref_bits

regime, seed = sys.argv[1], int(sys.argv[2])
only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
N_TRAIN, N_VAL, N_TEST, BUDGET = 20000, 2000, 300, 3000
base = {"idiom": 1000, "uniform": 2000}[regime] + 10 * seed
train = make_dataset(N_TRAIN, regime, base + 1)
val = make_dataset(N_VAL, regime, base + 2)
test = make_dataset(N_TEST, regime, base + 3)

PROTOS = {"prefix": Proto("prefix"), "exec_hand": Proto("exec"),
          "exec_both": Proto("exec:b", autofeat.both, FEAT_CARD + autofeat.CARDS)}
PLAN = {
    "prefix": {"neural_mlp": lambda: lab.Neural(seed=seed), "boosted_trees": lab.Boosted,
               "tensor_train": lambda: tt.TT(32, max_sweeps=5, inner=6, seed=seed)},
    "exec_hand": {"blind": lab.Blind, "naive_bayes": lab.NaiveBayes, "assoc_memory": lab.HammingMemory,
                  "hypervector": lab.Hypervector, "loglinear_pairs": lambda: lab.LogLinear(True),
                  "boosted_trees": lab.Boosted, "tensor_train": lambda: tt.TT(32, max_sweeps=6, inner=6, seed=seed),
                  "tensor_train_born": lambda: tt.TT(32, "born", max_sweeps=8, inner=6, seed=seed),
                  "tree_tensor_net": lambda: tt.TTN(26, seed=seed), "neural_mlp": lambda: lab.Neural(seed=seed)},
    "exec_both": {"naive_bayes": lab.NaiveBayes, "boosted_trees": lab.Boosted, "neural_mlp": lambda: lab.Neural(seed=seed)},
}
if seed != 3:                      # slow secondary variants run on one seed per regime only
    for k in ("tensor_train_born", "tree_tensor_net"):
        del PLAN["exec_hand"][k]
out = {"regime": regime, "seed": seed, "n_test": N_TEST, "budget": BUDGET,
       "ref_len": [len(t["prog"]) for t in test], "results": {}}
fname = f"results2_{regime}_{seed}.json"
for pk, models in PLAN.items():
    if only and pk not in only:
        continue
    proto = PROTOS[pk]
    X, y = proto.dataset(train)
    Xv, yv = proto.dataset(val)
    for name, ctor in models.items():
        t0 = time.time()
        m = ctor().fit(X, y, Xv, yv, proto.cards)
        fit_s = time.time() - t0
        cands, progs, search_s = evaluate(m, proto, test, BUDGET)
        for t, c, pr in zip(test, cands, progs):                     # re-verify every reported solution
            if c is not None:
                assert [run(list(pr), a) for a in t["ins"]] == t["outs"]
        key = f"{pk}/{name}"
        out["results"][key] = {"cands": cands, "progs": [None if p is None else [NAMES[s] for s in p] for p in progs],
                               "bits": ref_bits(m, proto, test), "fit_s": fit_s, "search_s": search_s,
                               "params": m.n_params() if hasattr(m, "n_params") else None}
        s1000 = sum(1 for c in cands if c is not None and c <= 1000)
        print(f"{regime} {seed} {key:32s} solved@1000 {s1000}/{N_TEST}  bits {out['results'][key]['bits']:.2f}  "
              f"fit {fit_s:.0f}s search {search_s:.0f}s", flush=True)
        json.dump(out, open(fname, "w"))
