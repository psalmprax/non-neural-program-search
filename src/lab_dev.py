"""Second study, development runs (dev seeds 100-102 only). Usage:
   python3 lab_dev.py <regime> <proto> <model,model,...> [n_train] [n_test] [budget]
Results are appended to lab_dev.jsonl."""
import paths  # results are read from and written to ../results
import json
import pickle
import os
import sys
import time

import numpy as np

from dsl import make_dataset
import lab
from lab import Proto, evaluate, ref_bits, profile, nll_rows

regime, pname, models = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
ntr = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
nte = int(sys.argv[5]) if len(sys.argv) > 5 else 150
budget = int(sys.argv[6]) if len(sys.argv) > 6 else 3000


def data(n, seed):
    f = f"cache_{regime}_{n}_{seed}.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    d = make_dataset(n, regime, seed)
    pickle.dump(d, open(f, "wb"))
    return d


train, val, test = data(ntr, 100), data(1500, 101), data(nte, 102)
proto = Proto(pname)
X, y = proto.dataset(train)
Xv, yv = proto.dataset(val)
print(f"# {regime} {pname}: {len(y)} rows, {len(np.unique(X, axis=0))} distinct, {len(proto.cards)} inputs", flush=True)


def make(name):
    if name == "blind":
        return lab.Blind()
    if name == "blind_nodedupe":
        m = lab.Blind(); m.name = "blind_nodedupe"; return m
    if name == "nb":
        return lab.NaiveBayes()
    if name == "ll":
        return lab.LogLinear(False)
    if name == "ll2":
        return lab.LogLinear(True)
    if name == "gbt":
        return lab.Boosted()
    if name == "mem":
        return lab.HammingMemory()
    if name == "hdc":
        return lab.Hypervector()
    if name == "mlp":
        return lab.Neural()
    if name.startswith("tt"):
        import tt
        return tt.make(name)
    raise ValueError(name)


fitted = {}
for name in models:
    t0 = time.time()
    if name == "fitness":
        res = [lab.fitness_search(t, budget) for t in test]
        cands = [r[0] for r in res]
        rec = dict(regime=regime, proto="-", model="fitness_no_learning", prof=profile(cands), search_s=round(time.time() - t0, 1))
    elif name.startswith("ens:"):
        m = lab.Ensemble([fitted[k] for k in name[4:].split("+")], name)
        cands, _, ss = evaluate(m, proto, test, budget)
        rec = dict(regime=regime, proto=pname, model=name, bits=round(ref_bits(m, proto, val[:400]), 2),
                   prof=profile(cands), search_s=round(ss, 1))
    else:
        m = make(name).fit(X, y, Xv, yv, proto.cards)
        fitted[name] = m
        tr = time.time() - t0
        cands, _, ss = evaluate(m, proto, test, budget, dedupe=(name != "blind_nodedupe"))
        rec = dict(regime=regime, proto=pname, model=m.name, bits=round(ref_bits(m, proto, val[:400]), 2),
                   prof=profile(cands), train_s=round(tr, 1), search_s=round(ss, 1), n_train=ntr)
    print(json.dumps(rec), flush=True)
    open("lab_dev.jsonl", "a").write(json.dumps(rec) + "\n")
