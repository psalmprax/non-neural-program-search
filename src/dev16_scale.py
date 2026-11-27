"""Study 16 development (seed 100): per-line guides on the DeepCoder-style language, both forms from one fit."""
import os, sys, json, time
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np
import deepcoder as DC
from nnps import Config, Situation, plan
from nnps.domains import DeepCoderDomain, search_lines
seed = int(sys.argv[1])
d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), seed)
Xtr, Ytr, Xva, Yva, Xte = d._F(d.train), d._Y(d.train), d._F(d.val), d._Y(d.val), d._F(d.test)
t0 = time.time(); pr = d.trees(Xtr, Ytr, Xva, Yva, Xte); t1 = time.time(); pl = d.line_trees(Xtr, Xva, Xte); t2 = time.time()
print(f"# presence trees {t1-t0:.0f}s, line trees {t2-t1:.0f}s", flush=True)
hyb = np.sqrt(np.clip(pl, 1e-6, 1) * np.clip(pr, 1e-6, 1)[:, None, :])
out = {"ref_len": [len(t["prog"]) for t in d.test], "results": {}}
for name, G in (("trees", pr), ("lines", pl), ("lines&trees", hyb)):
    cands = []
    for i, t in enumerate(d.test):
        c, p = DC.search(t, G[i], 10000) if G.ndim == 2 else search_lines(t, G[i], 10000)
        if c is not None:
            assert DC.check(t, p)
        cands.append(c)
    c = np.array([x if x is not None else 10 ** 9 for x in cands])
    out["results"][name] = {"cands": cands}
    print(f"seed {seed} {name:12s} @1000 {np.mean(c<=1000):.3f} @10000 {np.mean(c<=10000):.3f}", flush=True)
json.dump(out, open(f"../results/results16_scale_{seed}.json", "w"))
