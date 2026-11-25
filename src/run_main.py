"""Confirmatory head-to-head. One (regime, seed) per invocation; results saved as JSON.

Proposers (identical inputs, identical search, identical smoothing):
  blind         - uniform enumeration, shortest first
  born_tn       - Born-machine MPS in isometric form, bond 32, trained by local sweeps
  nonneg_chain  - same shapes, non-negative entries, linear probabilities (no interference)
  neural_mlp    - 2x256 ReLU MLP, Adam + backprop
"""
import paths  # results are read from and written to ../results
import json
import sys
import time

import numpy as np

from dsl import make_dataset, FEAT_CARD, V, MAXLEN, NAMES, run
from chain import Chain
from proposers import MLPProposer, Uniform, make_batch, prog_logp, run_search

regime, seed = sys.argv[1], int(sys.argv[2])
N_TRAIN, N_VAL, N_TEST, BUDGET, CHI = 20000, 2000, 300, 3000, 32
base = {"idiom": 1000, "uniform": 2000}[regime] + 10 * seed
train = make_dataset(N_TRAIN, regime, base + 1)
val = make_dataset(N_VAL, regime, base + 2)
test = make_dataset(N_TEST, regime, base + 3)
Btr, Bva = make_batch(train), make_batch(val)
seen = {tuple(t["prog"]) for t in train}
out = {"regime": regime, "seed": seed, "n_train": N_TRAIN, "n_test": N_TEST, "budget": BUDGET,
       "ref_len": [len(t["prog"]) for t in test],
       "ref_seen_in_train": [tuple(t["prog"]) in seen for t in test], "methods": {}}
props, info = {}, {}

props["blind"] = Uniform()
info["blind"] = {"train_s": 0.0, "params": 0}

t0 = time.time()
tn = Chain(FEAT_CARD, V, MAXLEN, CHI, "born", seed=seed)
h = tn.fit_sweeps(Btr, Bva, max_sweeps=150, patience=6, time_limit=240)
info["born_tn"] = {"train_s": time.time() - t0, "params": tn.n_params(), "sweeps": len(h),
                   "train_bits_padded": min(h, key=lambda x: x[2])[1] / np.log(2),
                   "val_bits_padded": min(x[2] for x in h) / np.log(2)}
props["born_tn"] = tn
print(regime, seed, "born_tn", info["born_tn"], flush=True)

t0 = time.time()
nn = Chain(FEAT_CARD, V, MAXLEN, CHI, "nonneg", seed=seed)
h = nn.fit_adam(Btr, Bva, lr=0.02, max_iters=1500, patience=100, time_limit=240)
info["nonneg_chain"] = {"train_s": time.time() - t0, "params": nn.n_params(), "iters": h[-1][0],
                        "train_bits_padded": min(h, key=lambda x: x[2])[1] / np.log(2),
                        "val_bits_padded": min(x[2] for x in h) / np.log(2)}
props["nonneg_chain"] = nn
print(regime, seed, "nonneg_chain", info["nonneg_chain"], flush=True)

t0 = time.time()
mlp = MLPProposer(hidden=(256, 256), seed=seed)
h = mlp.fit(train, val)
info["neural_mlp"] = {"train_s": time.time() - t0, "params": mlp.n_params(), "epochs": len(h)}
props["neural_mlp"] = mlp
print(regime, seed, "neural_mlp", info["neural_mlp"], flush=True)

for name, p in props.items():
    bits = [-prog_logp(p, t["feat"], t["prog"]) / np.log(2) for t in test]
    cands, progs, secs = run_search(p, test, BUDGET)
    # independent re-verification of every reported solution
    for t, c, pr in zip(test, cands, progs):
        if c is not None:
            assert [run(list(pr), a) for a in t["ins"]] == t["outs"], "reported solution does not solve the task"
    n_exec = sum(c if c is not None else BUDGET for c in cands)
    out["methods"][name] = dict(info[name], bits=bits, cands=cands,
                                progs=[None if pr is None else [NAMES[s] for s in pr] for pr in progs],
                                search_s=secs, us_per_candidate=1e6 * secs / n_exec)
    print(regime, seed, f"{name:13s} bits {np.mean(bits):6.2f} | solved@100/1000/3000 = "
          f"{sum(1 for c in cands if c and c <= 100)}/{sum(1 for c in cands if c and c <= 1000)}/"
          f"{sum(1 for c in cands if c)} of {N_TEST} | {secs:.0f}s", flush=True)
json.dump(out, open(f"results_main_{regime}_{seed}.json", "w"))
