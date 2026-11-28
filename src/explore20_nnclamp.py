"""Exploratory check of a review point (study 20): the network of studies 11 and 16 encodes values clipped to +-64,
while a third of the tasks have output values beyond that. Does a wider limit make the network guide better?
Development seed 100 only. Usage: python3 explore20_nnclamp.py <VMAX> [<VMAX> ...]"""
import json, sys, time
import numpy as np
import deepcoder as DC, distsearch as DS, run20 as R
from nnps import Config, Situation, plan
from nnps.domains import DeepCoderDomain

seed = 100
sets = R.tasks_of(seed)
d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), seed, log=lambda m: None)
Ytr, Yva = d._Y(d.train), d._Y(d.val)
pl = {k: R.guides_of(seed, k, "lines") for k in ("old", "eval")}
out = {}
for vmax in map(int, sys.argv[1:]):
    DeepCoderDomain.VMAX = vmax
    d.test = sets["old"] + sets["eval"]
    t0 = time.time(); pn = d.nn(Ytr, Yva); fit = time.time() - t0
    P = {"old": pn[:300], "eval": pn[300:]}
    c6 = lambda p: np.clip(p, 1e-6, 1)
    for which in ("old", "eval"):
        ts = sets[which]
        L = np.array([len(t["prog"]) for t in ts])
        for g, G in (("nn", np.repeat(P[which][:, None, :], DC.MAXT, 1)), ("lines&nn", np.sqrt(c6(pl[which]) * c6(P[which])[:, None, :]))):
            c = np.array([DS.search(t, G[i], 10000)["cands"] or 10 ** 9 for i, t in enumerate(ts)])
            s = {f"L{l}": float(np.mean(c[L == l] <= 10000)) for l in (3, 4, 5)}
            s["all"], s["at1000"] = float(np.mean(c <= 10000)), float(np.mean(c <= 1000))
            out[f"{vmax}/{which}/{g}"] = s
            print(f"VMAX {vmax:5d} {which:5s} {g:9s} " + " ".join(f"{k} {v:.3f}" for k, v in s.items()) + f"  (fit {fit:.0f}s)", flush=True)
    json.dump(out, open("../results/explore20_nnclamp.json", "w"), indent=1)
