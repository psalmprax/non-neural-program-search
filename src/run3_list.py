"""Third study, list language: backward search (B) and look-ahead (C) against the forward policy.
Usage: TN_MAXLEN=<5|7> python3 run3_list.py <seed> <parts: fwd,bidir,look> [n_train] [n_test] [tag]
Seeds 6-8 are confirmatory (uniform regime); seed 100 is development."""
import paths  # results are read from and written to ../results
import json, os, pickle, sys, time
import numpy as np
from dsl import make_dataset, MAXLEN, NPRIM, run, NAMES
import bidir, klearn

seed, parts = int(sys.argv[1]), sys.argv[2].split(",")
ntr = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
nte = int(sys.argv[4]) if len(sys.argv) > 4 else 300
tag = sys.argv[5] if len(sys.argv) > 5 else ""
BUDGET = 1000
base = (2000 if seed < 100 else 0) + 10 * seed
cf = f"cache3_L{MAXLEN}_{seed}_{ntr}.pkl"
if os.path.exists(cf):
    train, val, test = pickle.load(open(cf, "rb"))
else:
    train, val, test = make_dataset(ntr, "uniform", base + 1), make_dataset(2000, "uniform", base + 2), make_dataset(300, "uniform", base + 3)
    pickle.dump((train, val, test), open(cf, "wb"))
test = test[:nte]
fname = f"results3_list_L{MAXLEN}_{seed}{tag}.json"
out = json.load(open(fname)) if os.path.exists(fname) else {"seed": seed, "maxlen": MAXLEN, "ref_len": [len(t["prog"]) for t in test], "results": {}}
L = np.array([len(t["prog"]) for t in test])


def record(key, cands, progs, extra):
    for t, c, p in zip(test, cands, progs):
        if c is not None:
            assert [run(list(p), a) for a in t["ins"]] == t["outs"] and len(p) <= MAXLEN
    out["results"][key] = dict(cands=cands, progs=[None if p is None else [NAMES[s] for s in p] for p in progs], **extra)
    c = np.array([x if x is not None else 10**9 for x in cands])
    print(f"list L{MAXLEN} seed {seed} {key:28s} solved@100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} | long(>=5) {np.mean(c[L>=5]<=1000):.3f} "
          + " ".join(f"{k}={v:.1f}" if isinstance(v, float) else f"{k}={v}" for k, v in extra.items() if not isinstance(v, list)), flush=True)
    json.dump(out, open(fname, "w"))


models = {}


def timed(policy, budget, back):
    cache, res = {}, []
    for t in test:
        t0 = time.time()
        c, p = bidir.search(policy, t, budget, back, cache=cache)
        res.append((c, p, time.time() - t0))
    return [r[0] for r in res], [r[1] for r in res], [r[2] for r in res]


for part in parts:
    if part in ("fwd", "bidir"):
        back = part == "bidir"
        t0 = time.time()
        X, y = bidir.dataset(train, back)
        Xv, yv = bidir.dataset(val, back)
        rows_s = time.time() - t0
        t0 = time.time()
        m = klearn.BoostedK(NPRIM + (bidir.NB if back else 0), seed=seed).fit(X, y, Xv, yv)
        fit_s = time.time() - t0
        models[part] = m
        cands, progs, secs = timed(m, BUDGET, back)
        nback = [None if p is None else 0 for p in progs]
        record("bidirectional" if back else "forward", cands, progs,
               dict(secs=secs, execs=[c if c is not None else BUDGET for c in cands], rows=int(len(y)), rows_s=rows_s, fit_s=fit_s, search_s=float(sum(secs))))
    elif part == "fwdlong":                 # forward policy with a 6x larger budget, for equal-time comparisons
        cands, progs, secs = timed(models["fwd"], 6 * BUDGET, False)
        record("forward_6000", cands, progs, dict(secs=secs, execs=[c if c is not None else 6 * BUDGET for c in cands], search_s=float(sum(secs))))
    elif part == "look":
        import lookahead
        lookahead.run(train, val, test, seed, BUDGET, record)
