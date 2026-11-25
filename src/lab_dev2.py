"""Dev runs with options. Usage:
   python3 lab_dev2.py <regime> <proto> <models> <variants> [n_train] [n_test] [budget]
variants: comma list drawn from  plain | rules | canon | canon+rules
Appends to lab_dev.jsonl."""
import paths  # results are read from and written to ../results
import json, os, pickle, sys, time
import numpy as np
from dsl import make_dataset, run
import lab, rules
from lab import Proto, evaluate, profile, nll_rows

regime, pname, models, variants = sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(",")
ntr = int(sys.argv[5]) if len(sys.argv) > 5 else 20000
nte = int(sys.argv[6]) if len(sys.argv) > 6 else 150
budget = int(sys.argv[7]) if len(sys.argv) > 7 else 3000


def data(n, seed):
    f = f"cache_{regime}_{n}_{seed}.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    d = make_dataset(n, regime, seed)
    pickle.dump(d, open(f, "wb"))
    return d


R = rules.discover()
train, val, test = data(ntr, 100), data(1500, 101), data(nte, 102)


def canon(tasks):
    out = []
    for t in tasks:
        c = rules.canonicalize(t["prog"], R)
        out.append(dict(t, prog=c) if [run(c, a) for a in t["ins"]] == t["outs"] else t)
    return out


def make(name):
    if name.startswith("tt"):
        import tt
        return tt.make(name)
    return {"blind": lab.Blind, "nb": lab.NaiveBayes, "ll": lambda: lab.LogLinear(False), "ll2": lambda: lab.LogLinear(True),
            "gbt": lab.Boosted, "mem": lab.HammingMemory, "hdc": lab.Hypervector, "mlp": lab.Neural}[name]()


proto = Proto(pname)
sets = {}
for canon_flag in sorted({("canon" in v) for v in variants}):
    tr, va = (canon(train), canon(val)) if canon_flag else (train, val)
    sets[canon_flag] = proto.dataset(tr) + proto.dataset(va)
ref_len = np.array([len(t["prog"]) for t in test])
for name in models:
    fits = {}
    for v in variants:
        cf = "canon" in v
        if cf not in fits:
            X, y, Xv, yv = sets[cf]
            t0 = time.time()
            fits[cf] = (make(name).fit(X, y, Xv, yv, proto.cards), time.time() - t0)
        m, tr_s = fits[cf]
        cands, _, ss = evaluate(m, proto, test, budget, forbid=R if "rules" in v else None)
        c = np.array([x if x is not None else 10**9 for x in cands])
        bylen = [round(100 * np.mean(c[ref_len == L] <= 1000), 1) for L in (3, 4, 5)]
        rec = dict(regime=regime, proto=pname, model=getattr(m, "name", name), variant=v, prof=profile(cands),
                   by_len345=bylen, train_s=round(tr_s, 1), search_s=round(ss, 1), n_train=ntr)
        print(json.dumps(rec), flush=True)
        open("lab_dev.jsonl", "a").write(json.dumps(rec) + "\n")
