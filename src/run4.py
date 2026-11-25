"""Fourth study: can the system produce its own features? (automatic feature synthesis, featsynth.py)

Usage: [TN_MAXLEN=<5|7>] python3 run4.py list <seed> <configs> [n_train] [tag]
       python3 run4.py loop <seed> <configs> [n_train] [tag]

configs, comma separated:
   hand                 the hand-written features of the third study, re-run here for timing and as a
                        reproducibility check (must reproduce the stored third-study numbers exactly)
   <pool>:<kit>:<depth>[:<K>]   synthesised features. pool = sym | full, kit = full | minimal, depth = 1 | 2,
                        K = number of features kept (default 120)

Seeds 6-8 are confirmatory and use exactly the training, validation and test tasks of the third study,
so every result pairs task by task with the third-study results. Seed 100 is development.
Learner (boosted trees), search (best-first, 1,000 candidates) and training data are the same for every
configuration; only the features differ. Feature selection sees training tasks only.
"""
import paths  # results are read from and written to ../results
import json, os, pickle, sys, time
import numpy as np
import klearn
import featsynth as FS

lang, seed, configs = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
ntr = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
tag = sys.argv[5] if len(sys.argv) > 5 else ""
BUDGET, K_FEATS, TOP_MI = 1000, 120, 300

if lang == "list":
    from dsl import make_dataset, MAXLEN, NPRIM, run, NAMES
    import bidir, autofeat
    from dsl import FEAT_CARD
    NCLS, HIST, SEL_N, STATIC = NPRIM, 3, 2500, ()
    base = (2000 if seed < 100 else 0) + 10 * seed
    cf = f"cache3_L{MAXLEN}_{seed}_{ntr}.pkl"
    if os.path.exists(cf):
        train, val, test = pickle.load(open(cf, "rb"))
    else:
        train, val, test = make_dataset(ntr, "uniform", base + 1), make_dataset(2000, "uniform", base + 2), make_dataset(300, "uniform", base + 3)
        pickle.dump((train, val, test), open(cf, "wb"))
    fname = f"results4_list_L{MAXLEN}_{seed}{tag}.json"
    label = f"list L{MAXLEN}"
    HAND = autofeat.both
    make_kit = FS.list_kit

    class P:                                           # the forward protocol of the third study with a pluggable featurizer
        def __init__(self, F):
            self.f = F if F is HAND else (lambda cur, tgt: F([cur], tgt))

        def dataset(self, tasks):
            bidir.FEATURIZE = self.f
            return bidir.dataset(tasks, False)

        def search(self, m, t, cache):
            bidir.FEATURIZE = self.f
            return bidir.search(m, t, BUDGET, False, cache=cache)
    learner = lambda hand: klearn.BoostedK(NPRIM, seed=seed)
    verify = lambda t, p: len(p) <= MAXLEN and [run(list(p), a) for a in t["ins"]] == t["outs"]
    show = lambda p: [NAMES[s] for s in p]
else:
    import reglang as R
    NCLS, HIST, SEL_N, STATIC = R.NT, 3, 1200, (4,)
    base = 9000 + 10 * seed
    train, val, test = R.make_dataset(ntr, base + 1), R.make_dataset(2000, base + 2), R.make_dataset(300, base + 3)
    fname = f"results4_loop_{seed}{tag}.json"
    label = "loop"
    HAND = "trace"
    make_kit = lambda depth: FS.loop_kit(max_len=1 + depth)

    class SynthProto(R.RProto):
        """Same objects as the third-study trace protocol (emitted list, the two variable traces, the
        guard-selected elements) plus the input, described by synthesised features instead of the grammar."""

        def __init__(self, F):
            self.kind, self.F = "synth", F
            self.cards = F.cards + [R.NT + 1, R.NT + 1, R.MAXLEN]

        def row(self, task, prefix, st):
            d = len(prefix)
            objs = [[s[j] for s in st] for j in range(4)] + [task["ins"]]
            return self.F(objs, task["outs"]) + (prefix[-1] if d else R.START, prefix[-2] if d > 1 else R.START, d)

    class P:
        def __init__(self, F):
            self.proto = R.RProto("trace") if F is HAND else SynthProto(F)

        def dataset(self, tasks):
            return self.proto.dataset(tasks)

        def search(self, m, t, cache):
            return R.rl_search(m, self.proto, t, BUDGET, cache=cache)
    learner = lambda hand: klearn.BoostedK(R.NT, feature_fraction=0.5 if hand else 0.8, seed=seed)
    verify = lambda t, p: R.grammatical(list(p)) and [R.run_body(list(p), x)[0] for x in t["ins"]] == t["outs"]
    show = lambda p: [R.NAMES[s] for s in p]

out = json.load(open(fname)) if os.path.exists(fname) else {"seed": seed, "lang": lang, "n_train": ntr, "ref_len": [len(t["prog"]) for t in test], "results": {}}
L = np.array(out["ref_len"])
kits = {}
for cfg in configs:
    extra = {}
    if cfg == "hand":
        proto = P(HAND)
    else:
        parts = cfg.split(":")
        kind, profile, depth = parts[0], parts[1], int(parts[2])
        K = int(parts[3]) if len(parts) > 3 else K_FEATS            # optional 4th field: number of features kept
        if depth not in kits:
            kits[depth] = make_kit(depth)
        kit = kits[depth]
        sel, log = FS.select(train[:SEL_N], kit, kind, lambda F: P(F) if lang == "list" else SynthProto(F), NCLS, HIST,
                             static=STATIC, K=K, top_mi=TOP_MI, seed=seed, profile=profile)
        F = FS.Featurizer(sel, kit, STATIC)
        proto = P(F)
        extra = {"select": log, "features": [FS.describe(s, kit) for s in sel], "n_features": len(sel), "n_transforms_per_node": F.n_transforms}
    t0 = time.time()
    X, y = proto.dataset(train)
    Xv, yv = proto.dataset(val)
    rows_s = time.time() - t0
    t0 = time.time()
    m = learner(cfg == "hand").fit(X, y, Xv, yv)
    fit_s = time.time() - t0
    cache, cands, progs, secs = {}, [], [], []
    for t in test:
        t0 = time.time()
        c, p = proto.search(m, t, cache)
        secs.append(time.time() - t0)
        cands.append(c)
        progs.append(p)
        assert c is None or verify(t, p)                 # every reported solution is re-executed
    out["results"][cfg] = dict(cands=cands, progs=[None if p is None else show(p) for p in progs], secs=secs, rows=int(len(y) + len(yv)),
                               cols=int(X.shape[1]), rows_s=rows_s, fit_s=fit_s, search_s=float(sum(secs)),
                               val_nll=klearn.nll_rows_k(m, Xv[:3000], yv[:3000], NCLS), **extra)
    c = np.array([x if x is not None else 10 ** 9 for x in cands])
    nc = sum(min(x, BUDGET) for x in c)
    print(f"{label} seed {seed} {cfg:16s} @100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} long(5+) {np.mean(c[L>=5]<=1000):.3f} | "
          f"{X.shape[1]-HIST} feats, rows {1e6*rows_s/(len(y)+len(yv)):.0f} us/row, fit {fit_s:.0f}s, search {sum(secs):.0f}s ({1e6*sum(secs)/nc:.0f} us/cand)"
          + (f" | pool {extra['select']['pool']} in {extra['select']['pool_s']:.0f}s + select {extra['select']['select_s']:.0f}s" if extra else ""), flush=True)
    if extra:
        print("#    top:", "; ".join(extra["select"]["top"][:8]), flush=True)
    json.dump(out, open(fname, "w"))
