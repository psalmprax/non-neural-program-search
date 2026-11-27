"""Study 16, D2: per-line guides on the DeepCoder-style language (Microsoft patent US 11,132,180: a scoring
model chosen by the level of the decision). One fit per seed; arms from the same models:
  trees        presence trees (study 11)            lines       P(function at line k), trees on (features, k)
  nn           DeepCoder's network (study 11)       trees&nn    geometric mean (study 13's best guide)
  lines&trees  geometric mean of lines and presence trees (development: worse than lines)
  lines&nn     geometric mean of lines and the network (secondary, checked on development seed 100)
D2 (fixed after development seed 100, where lines reached 69.3% against 62.3% for trees and 66.7% for
lines&trees): lines minus trees on seeds 3-5, PASS if the lower end of the 95% interval is above 0.
Usage: python3 run16_scale.py <seed> [<seed> ...]"""
import os, sys, json, time
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np
import deepcoder as DC
from nnps import Config, Situation, plan
from nnps.domains import DeepCoderDomain, search_lines

for seed in map(int, sys.argv[1:]):
    d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), seed, log=lambda m: None)
    Xtr, Ytr, Xva, Yva, Xte = d._F(d.train), d._Y(d.train), d._F(d.val), d._Y(d.val), d._F(d.test)
    t0 = time.time(); pr = d.trees(Xtr, Ytr, Xva, Yva, Xte)
    t1 = time.time(); pl = d.line_trees(Xtr, Xva, Xte)
    t2 = time.time(); pn = d.nn(Ytr, Yva)
    t3 = time.time()
    print(f"# seed {seed}: presence trees {t1-t0:.0f}s, line trees {t2-t1:.0f}s, network {t3-t2:.0f}s", flush=True)
    c6 = lambda p: np.clip(p, 1e-6, 1)
    G = {"trees": pr, "lines": pl, "nn": pn, "trees&nn": np.exp((np.log(c6(pr)) + np.log(c6(pn))) / 2),
         "lines&trees": np.sqrt(c6(pl) * c6(pr)[:, None, :]), "lines&nn": np.sqrt(c6(pl) * c6(pn)[:, None, :])}
    out = {"seed": seed, "ref_len": [len(t["prog"]) for t in d.test], "fit_s": {"trees": t1 - t0, "lines": t2 - t1, "nn": t3 - t2}, "results": {}}
    for name, g in G.items():
        cands, progs = [], []
        for i, t in enumerate(d.test):
            c, p = DC.search(t, g[i], 10000) if g.ndim == 2 else search_lines(t, g[i], 10000)
            if c is not None:
                assert DC.check(t, p)                          # re-execute every solution
            cands.append(c)
            progs.append(None if p is None else [[DC.NAMES[f], list(a)] for f, a in p])
        c = np.array([x if x is not None else 10 ** 9 for x in cands])
        out["results"][name] = {"cands": cands, "progs": progs}
        print(f"seed {seed} {name:12s} @1000 {np.mean(c<=1000):.3f} @10000 {np.mean(c<=10000):.3f}", flush=True)
        json.dump(out, open(f"../results/results16_scale_{seed}.json", "w"))
