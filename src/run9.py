"""Ninth study: hybrid guides over many operations. Same data and test tasks as study 6 (run6.py).
Base guides are trained once; hybrids combine them with each other or with training-free matching.

Usage: python3 run9.py <seed> <K> <arms> [n_train] [tag] [cold]
arms: base guides perop, tt, nn_desc, match; hybrids written as
   mix(A,B,lam)  -> (1-lam) p_A + lam p_B          e.g. mix(tt,match,0.2)
   prod(A,B,lam) -> p_A * p_B**lam, renormalised   e.g. prod(tt,match,0.5)
"""
import paths  # results are read from and written to ../results
import json, os, random, re, sys, time

import numpy as np

import manyops as M
import manylearn as ML

seed, K = int(sys.argv[1]), int(sys.argv[2])
arms = re.findall(r"[a-z_]+\([^)]*\)|[a-z_]+", sys.argv[3])
ntr = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
tag = sys.argv[5] if len(sys.argv) > 5 else ""
cold = len(sys.argv) > 6 and sys.argv[6] == "cold"
BUDGET = 1000
BETA_GEN = float(os.environ.get("BETA_GEN", 0.5))
lang = M.Lang(K)
base = 100000 + 1000 * seed + K + (500 if cold else 0)          # identical to run6.py: same tasks
if cold:
    held = sorted(random.Random(base).sample(range(K), K // 5))
    trained = [k for k in range(K) if k not in set(held)]
    train = M.make_dataset(lang, ntr, base + 1, allowed=trained)
    val = M.make_dataset(lang, 2000, base + 2, allowed=trained)
    test = M.make_dataset(lang, 300, base + 3, need=held)
else:
    held, trained = [], list(range(K))
    train, val, test = M.make_dataset(lang, ntr, base + 1), M.make_dataset(lang, 2000, base + 2), M.make_dataset(lang, 300, base + 3)
D, Dc = M.descriptors(lang)
X, y = M.dataset(lang, train)
Xv, yv = M.dataset(lang, val)
cards = M.row_cards(lang)
fname = f"results9_K{K}_{seed}{'_cold' if cold else ''}{tag}.json"
out = json.load(open(fname)) if os.path.exists(fname) else {"seed": seed, "K": K, "cold": cold, "ref_len": [len(t["prog"]) for t in test], "results": {}}
L = np.array(out["ref_len"])
BASE = {}
USE_GEN = "matchgen" in sys.argv[3]
if USE_GEN:                      # generated features: the 24 primitives as transforms, generic kit with exact differences
    import featsynth as FS
    _kit = FS.list_kit()
    GEN_POOL = os.environ.get("GEN_POOL", "sym")       # sym: same transform on both sides; full: also one-sided
    if GEN_POOL == "symfix":
        # sym pool over the 24 primitives, plus one target-side fixed-point test per operation of the language:
        # "is T(target) == target" for every T (cached per task, so no cost per search step)
        _specs = FS.build_pool(_kit, "sym", "full+val") + [("FIX", 0, 1, T, FS.IDT) for T in range(24, K)]
        _kit = FS.Kit(lang.funcs, lang.names, ["cur"])
    else:
        _specs = FS.build_pool(_kit, GEN_POOL, "full+val")
    _Frow, _Fdesc = FS.Featurizer(_specs, _kit), FS.Featurizer(_specs, _kit)
    G = len(_specs)
    gen_row = lambda cur, tgt: _Frow([cur], tgt)
    gen_desc = lambda cur, tgt: _Fdesc([cur], tgt)
    NS = len(M.SIT_CARD)
    ROWFN = lambda cur, tgt: M.situation(cur, tgt) + gen_row(cur, tgt)
    HAND_IDX = list(range(NS)) + [NS + G, NS + G + 1]
    print(f"# generated features: {G} (pool {GEN_POOL}, kit full+val, 24 primitive transforms)", flush=True)
else:
    ROWFN, HAND_IDX = None, None


def base_guide(name):
    if name not in BASE:
        t0 = time.time()
        if name == "perop":
            m = ML.PerOpTrees(K, trained, seed=seed).fit(X, y, Xv, yv)
        elif name == "tt":
            m = ML.TwoTower(K, trained, cards, D, Dc, encoder="tt", op_inputs="desc", seed=seed, r=32, norm=0, init=0.01, lr=1e-3).fit(X, y, Xv, yv)
        elif name == "nn_desc":
            m = ML.TwoTower(K, trained, cards, D, Dc, encoder="mlp", op_inputs="desc", seed=seed).fit(X, y, Xv, yv)
        elif name == "tt_drop":                  # id dropout 0.3: forces the description path to carry the score
            m = ML.TwoTower(K, trained, cards, D, Dc, encoder="tt", op_inputs="desc", seed=seed, r=32, norm=0, init=0.01, lr=1e-3,
                            iddrop=0.3).fit(X, y, Xv, yv)
        elif name == "nn_drop":
            m = ML.TwoTower(K, trained, cards, D, Dc, encoder="mlp", op_inputs="desc", seed=seed, iddrop=0.3).fit(X, y, Xv, yv)
        elif name == "match":
            m = ML.Match(lang, len(M.SIT_CARD), beta=0.5)
        elif name == "matchgen":
            m = ML.Cols(ML.Match(lang, G, beta=BETA_GEN, featurize=gen_desc), list(range(NS, NS + G)))
        else:
            raise ValueError(name)
        if HAND_IDX is not None and name != "matchgen":
            m = ML.Cols(m, HAND_IDX)
        BASE[name] = m
        print(f"# trained {name} in {time.time()-t0:.0f}s", flush=True)
    return BASE[name]


def make(arm):
    m = re.fullmatch(r"(mix|prod)\(([a-z_]+),([a-z_]+),([0-9.]+)\)", arm)
    if m:
        return ML.Mix(base_guide(m.group(2)), base_guide(m.group(3)), float(m.group(4)), m.group(1))
    return base_guide(arm)


for arm in arms:
    g = make(arm)
    cache, cands, progs, secs = {}, [], [], []
    for t in test:
        ts = time.time()
        c, p = M.search(lang, g, t, BUDGET, cache=cache, rowfn=ROWFN)
        secs.append(time.time() - ts)
        if c is not None:
            assert len(p) <= M.MAXLEN and [lang.run(list(p), a) for a in t["ins"]] == t["outs"]
        cands.append(c)
        progs.append(None if p is None else [lang.names[s] for s in p])
    c = np.array([x if x is not None else 10 ** 9 for x in cands])
    out["results"][arm] = {"cands": cands, "progs": progs, "secs": secs, "search_s": float(sum(secs))}
    print(f"K={K} seed {seed}{' cold' if cold else ''} {arm:22s} @100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} "
          f"(3-4 steps {np.mean(c[L>=3]<=1000):.3f}) | search {sum(secs):.0f}s", flush=True)
    json.dump(out, open(fname, "w"))
