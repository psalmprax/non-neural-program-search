"""Sixth study: can the policy share what it learns across operations, so that the language can grow to
hundreds of operations?

Usage: python3 run6.py <seed> <K> <arms> [n_train] [tag] [cold]
   K     number of operations (24, 100, 200)
   arms  comma separated: blind, perop, rank, tt, nn_id, nn_desc  (see manylearn.py)
   cold  if the 6th argument is "cold": 20% of the operations are held out of training and validation,
         and every test task uses at least one held-out operation
Situation features are the hand-written + grammar set of studies 2-3 plus exact differences, the same
for every arm; only the representation of the operations differs. Seeds 3-5 are confirmatory, 100 is
development.
"""
import paths  # results are read from and written to ../results
import json, os, random, sys, time

import numpy as np

import manyops as M
import manylearn as ML

seed, K, arms = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(",")
ntr = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
tag = sys.argv[5] if len(sys.argv) > 5 else ""
cold = len(sys.argv) > 6 and sys.argv[6] == "cold"
BUDGET = 1000
lang = M.Lang(K)
base = 100000 + 1000 * seed + K + (500 if cold else 0)
if cold:
    rng = random.Random(base)
    held = sorted(rng.sample(range(K), K // 5))
    trained = [k for k in range(K) if k not in set(held)]
    train = M.make_dataset(lang, ntr, base + 1, allowed=trained)
    val = M.make_dataset(lang, 2000, base + 2, allowed=trained)
    test = M.make_dataset(lang, 300, base + 3, need=held)
else:
    held, trained = [], list(range(K))
    train, val, test = M.make_dataset(lang, ntr, base + 1), M.make_dataset(lang, 2000, base + 2), M.make_dataset(lang, 300, base + 3)
D, Dc = M.descriptors(lang)
t0 = time.time()
X, y = M.dataset(lang, train)
Xv, yv = M.dataset(lang, val)
cards = M.row_cards(lang)
fname = f"results6_K{K}_{seed}{'_cold' if cold else ''}{tag}.json"
out = json.load(open(fname)) if os.path.exists(fname) else {"seed": seed, "K": K, "cold": cold, "held_out": [lang.names[k] for k in held],
                                                             "ref_len": [len(t["prog"]) for t in test], "n_train_rows": int(len(y)),
                                                             "descriptor_columns": int(D.shape[1]), "results": {}}
print(f"# K={K} seed {seed}{' cold-start' if cold else ''}: {len(train)} training tasks -> {len(y)} rows in {time.time()-t0:.0f}s; "
      f"descriptions {D.shape}; held out {len(held)}", flush=True)
L = np.array(out["ref_len"])


def make(arm):
    if ":" in arm and not arm.startswith("match"):   # development variants, e.g. tt:r=32:lr=0.01
        kind, *kv = arm.split(":")
        kw = {k: (int(v) if v.isdigit() else float(v)) for k, v in (x.split("=") for x in kv)}
        enc, opi = {"tt": ("tt", "desc"), "tt_id": ("tt", "id"), "nn_desc": ("mlp", "desc"), "nn_id": ("mlp", "id")}[kind]
        return ML.TwoTower(K, trained, cards, D, Dc, encoder=enc, op_inputs=opi, seed=seed, **kw)
    if arm == "blind":
        return M.Blind(K)
    if arm.startswith("match"):              # e.g. match or match:beta=2
        beta = float(arm.split("=")[1]) if "=" in arm else 1.0
        return ML.Match(lang, len(M.SIT_CARD), beta=beta)
    if arm == "perop":
        return ML.PerOpTrees(K, trained, seed=seed)
    if arm == "rank":
        return ML.RankTrees(K, trained, D, seed=seed)
    if arm == "tt":                         # configuration chosen on development seed 100 (see logs/run6_*_devtt*.log)
        return ML.TwoTower(K, trained, cards, D, Dc, encoder="tt", op_inputs="desc", seed=seed, r=32, norm=0, init=0.01, lr=1e-3)
    if arm == "tt_id":
        return ML.TwoTower(K, trained, cards, D, Dc, encoder="tt", op_inputs="id", seed=seed)
    if arm == "nn_id":
        return ML.TwoTower(K, trained, cards, D, Dc, encoder="mlp", op_inputs="id", seed=seed)
    if arm == "nn_desc":
        return ML.TwoTower(K, trained, cards, D, Dc, encoder="mlp", op_inputs="desc", seed=seed)
    raise ValueError(arm)


for arm in arms:
    m = make(arm)
    if arm != "blind":
        m.fit(X, y, Xv, yv)
    cache, cands, progs, secs = {}, [], [], []
    for t in test:
        ts = time.time()
        c, p = M.search(lang, m, t, BUDGET, cache=cache)
        secs.append(time.time() - ts)
        if c is not None:
            assert len(p) <= M.MAXLEN and [lang.run(list(p), a) for a in t["ins"]] == t["outs"]       # re-execute every solution
        cands.append(c)
        progs.append(None if p is None else [lang.names[s] for s in p])
    c = np.array([x if x is not None else 10 ** 9 for x in cands])
    used = sum(min(x, BUDGET) for x in c)
    out["results"][arm] = {"cands": cands, "progs": progs, "secs": secs, "fit_s": float(getattr(m, "fit_s", 0.0)),
                           "search_s": float(sum(secs)), "name": getattr(m, "name", arm)}
    print(f"K={K} seed {seed}{' cold' if cold else ''} {arm:8s} @100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} "
          f"(len 3-4: {np.mean(c[L>=3]<=1000):.3f}) | fit {getattr(m, 'fit_s', 0):.0f}s, search {sum(secs):.0f}s ({1e6*sum(secs)/used:.0f} us/cand)", flush=True)
    json.dump(out, open(fname, "w"))
