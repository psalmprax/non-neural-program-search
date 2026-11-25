"""Re-run the FIRST study's Born chain on the second study's fresh seeds and shared search,
so that it can sit in the same table as everything else."""
import paths  # results are read from and written to ../results
import json, sys, time
import numpy as np
from dsl import make_dataset, FEAT_CARD, V, MAXLEN, NPRIM, NAMES, run
from chain import Chain
from proposers import make_batch
from lab import Proto, evaluate

regime, seed = sys.argv[1], int(sys.argv[2])
base = {"idiom": 1000, "uniform": 2000}[regime] + 10 * seed
train, val, test = make_dataset(20000, regime, base + 1), make_dataset(2000, regime, base + 2), make_dataset(300, regime, base + 3)
t0 = time.time()
tn = Chain(FEAT_CARD, V, MAXLEN, 32, "born", seed=seed)
tn.fit_sweeps(make_batch(train), make_batch(val), max_sweeps=150, patience=6, time_limit=240)
fit_s = time.time() - t0


class Adapter:                       # memoryless view of the chain for the shared row-based search
    def p(self, row):
        feat, toks, d = row[:len(FEAT_CARD)], row[len(FEAT_CARD):len(FEAT_CARD) + MAXLEN], row[-1]
        st = tn.root(feat)
        for j in range(d):
            _, M = tn.probs(st, j)
            st = M[toks[j]]
        p, _ = tn.probs(st, d)
        p = p[:NPRIM]
        return p / max(p.sum(), 1e-12)


cands, progs, ss = evaluate(Adapter(), Proto("prefix"), test, 3000)
for t, c, pr in zip(test, cands, progs):
    if c is not None:
        assert [run(list(pr), a) for a in t["ins"]] == t["outs"]
json.dump({"regime": regime, "seed": seed, "cands": cands, "fit_s": fit_s}, open(f"results2_chain_{regime}_{seed}.json", "w"))
print(regime, seed, "born chain solved@1000", sum(1 for c in cands if c is not None and c <= 1000), "/ 300", f"fit {fit_s:.0f}s", flush=True)
