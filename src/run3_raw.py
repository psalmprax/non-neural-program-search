"""Third study, part D: raw-input learners. Usage:
   python3 run3_raw.py list <seed> <models> [n_train] [tag]      (list language, uniform, 5 steps)
   python3 run3_raw.py reglang <seed> <models> [n_train] [tag]   (loop language)
models: gbt,mlp,deepsets,transformer
Rows contain only raw numbers: per example the padded lists, then history tokens."""
import paths  # results are read from and written to ../results
import json, os, pickle, sys, time
import numpy as np
import klearn
from rawnet import RawNet, PADV, pad

lang, seed, models = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
ntr = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
tag = sys.argv[5] if len(sys.argv) > 5 else ""
BUDGET = 1000
CLIP = 30

if lang == "list":
    from dsl import make_dataset, MAXLEN, NPRIM, FUNCS, run
    import lab
    K, T, HC = NPRIM, 18, [NPRIM + 1, MAXLEN]
    base = (2000 if seed < 100 else 0) + 10 * seed
    cf = f"cache3_L{MAXLEN}_{seed}_{ntr}.pkl"
    if os.path.exists(cf):
        train, val, test = pickle.load(open(cf, "rb"))
    else:
        train, val, test = make_dataset(ntr, "uniform", base + 1), make_dataset(2000, "uniform", base + 2), make_dataset(300, "uniform", base + 3)

    def featurizer(cur, tgt):
        out = []
        for c, t in zip(cur, tgt):
            out += pad(c, 9) + pad(t, 9)
        return tuple(out)
    proto = lab.Proto("exec:raw", featurizer, [1] * (5 * T))
    dataset = proto.dataset
    search = lambda m, t, cache: lab.lab_search(m, proto, t, BUDGET, cache=cache)
    verify = lambda t, p: [run(list(p), a) for a in t["ins"]] == t["outs"]
else:
    import reglang as R
    K, T, HC = R.NT, 64, [R.NT + 1, R.NT + 1, R.MAXLEN]
    base = 9000 + 10 * seed
    train, val, test = R.make_dataset(ntr, base + 1), R.make_dataset(2000, base + 2), R.make_dataset(300, base + 3)

    class RawProto(R.RProto):
        def __init__(self):
            self.kind, self.cards = "raw", None

        def row(self, task, prefix, st):
            out = []
            for s, x, tg in zip(st, task["ins"], task["outs"]):
                out += pad(x, 8) + pad(s[0], 16) + pad(s[1], 8) + pad(s[2], 8) + pad(s[3], 8) + pad(tg, 16)
            d = len(prefix)
            return tuple(out) + (prefix[-1] if d else R.START, prefix[-2] if d > 1 else R.START, d)
    proto = RawProto()
    dataset = proto.dataset
    search = lambda m, t, cache: R.rl_search(m, proto, t, BUDGET, cache=cache)
    verify = lambda t, p: [R.run_body(list(p), x)[0] for x in t["ins"]] == t["outs"]

t0 = time.time()
X, y = dataset(train)
Xv, yv = dataset(val)
nV = 5 * T
print(f"# {lang} seed {seed}: raw rows {X.shape} in {time.time()-t0:.0f}s", flush=True)


class Wrap:                                   # tabular views of the same raw numbers for the non-set learners
    def __init__(self, kind):
        self.kind = kind

    def tab(self, A):
        V = A[:, :nV]
        if self.kind == "gbt":                # numbers as numbers (pad = -999), history as categories
            return np.concatenate([np.where(V == PADV, -999, np.clip(V, -999, 999)), A[:, nV:]], axis=1)
        return np.concatenate([np.where(V == PADV, 0, np.clip(V, -CLIP, CLIP) + CLIP + 1), A[:, nV:]], axis=1)   # one-hot MLP

    def fit(self, X, y, Xv, yv):
        if self.kind == "gbt":
            self.m = klearn.BoostedK(K, numeric=nV, seed=seed).fit(self.tab(X), y, self.tab(Xv), yv)
        else:
            self.m = klearn.NeuralK(K, seed=seed).fit(self.tab(X), y, self.tab(Xv), yv, [2 * CLIP + 2] * nV + HC)
        return self

    def p(self, row):
        return self.m.p(self.tab(np.asarray(row)[None, :])[0])


fname = f"results3_raw_{lang}_{seed}{tag}.json"
out = json.load(open(fname)) if os.path.exists(fname) else {"seed": seed, "lang": lang, "n_train": ntr, "ref_len": [len(t["prog"]) for t in test], "results": {}}
for name in models:
    t0 = time.time()
    if name in ("gbt", "mlp"):
        m = Wrap(name).fit(X, y, Xv, yv)
    else:
        m = RawNet(name, K, T, HC, d=32 if name == "deepsets" else 48, seed=seed, time_limit=900).fit(X, y, Xv, yv)
    fit_s = time.time() - t0
    cache, res, t0 = {}, [], time.time()
    for t in test:
        c, p = search(m, t, cache)
        assert c is None or verify(t, p)
        res.append((c, None if p is None else [int(s) for s in p]))
    ss = time.time() - t0
    key = {"gbt": "raw/boosted_trees", "mlp": "raw/onehot_mlp", "deepsets": "raw/deepsets", "transformer": "raw/transformer"}[name]
    out["results"][key] = {"cands": [r[0] for r in res], "progs": [r[1] for r in res], "fit_s": fit_s, "search_s": ss,
                           "epochs": len(getattr(m, "hist", [])), "params": getattr(m, "n_params", None)}
    c = np.array([r[0] if r[0] is not None else 10**9 for r in res])
    print(f"raw {lang} seed {seed} {key:20s} solved@100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} | fit {fit_s:.0f}s search {ss:.0f}s "
          f"epochs {out['results'][key]['epochs']} params {out['results'][key]['params']}", flush=True)
    json.dump(out, open(fname, "w"))
