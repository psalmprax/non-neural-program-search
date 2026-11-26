"""Eleventh study (scale test): guides for the DeepCoder-style language (deepcoder.py).

As in DeepCoder, a guide reads the input-output examples and predicts which of the 38 functions the
program uses; best-first search enumerates programs in that order. Guides:
   blind     uniform
   trees     boosted trees (one per function) on generated features (feature programs over the
             language's own list functions, study-4 style); no neural network, no hand-written features
   nn        DeepCoder's neural architecture on raw examples: every value embedded, examples padded to
             length 10, three dense layers, averaged over examples, 38 sigmoid outputs
   match     training-free matching of the task's features against each function's behaviour (study 8)
   tm        Tsetlin machine on bits of the same generated features (tsetlin.py)
   trees*match, nn*match, tm*match   hybrids p_guide * p_match ** 0.25 (study 9)
   a&b(&c)   ensemble: geometric mean of the guides' presence probabilities (equal weights)
   a|b(|c)   ensemble: average of the guides' presence probabilities
Usage: python3 run11.py <seed> <arms> [n_train] [tag]
Seeds 3-5 confirmatory, 100 development. Test tasks have 3-5 lines; training tasks 1-5.
"""
import paths  # results are read from and written to ../results
import json, os, sys, time

import numpy as np

import deepcoder as DC

seed, arms = int(sys.argv[1]), sys.argv[2].split(",")
ntr = int(sys.argv[3]) if len(sys.argv) > 3 else 30000
tag = sys.argv[4] if len(sys.argv) > 4 else ""
BUDGET = int(os.environ.get("BUDGET", 10000))
base = 200000 + 1000 * seed
t0 = time.time()
train, val = DC.make_dataset(ntr, base + 1), DC.make_dataset(2000, base + 2)
test = DC.make_dataset(300, base + 3, (3, 4, 5))
feat, nfeat, _ = DC.make_featurizer()
F = lambda ts: np.array([DC.task_features(t, feat, nfeat) for t in ts], dtype=np.float32)
Y = lambda ts: np.array([DC.presence(t) for t in ts], dtype=np.float32)
Xtr, Ytr, Xva, Yva, Xte = F(train), Y(train), F(val), Y(val), F(test)
print(f"# seed {seed}: {ntr} training tasks, features {Xtr.shape[1]} in {time.time()-t0:.0f}s", flush=True)
fname = f"results11_{seed}{tag}.json"
out = json.load(open(fname)) if os.path.exists(fname) else {"seed": seed, "ref_len": [len(t["prog"]) for t in test], "results": {}}
P = {}


def trees():
    import lightgbm as lgb
    t0 = time.time()
    pr = np.zeros((len(test), DC.NF))
    for f in range(DC.NF):
        dtr = lgb.Dataset(Xtr, Ytr[:, f], free_raw_data=False)
        dva = lgb.Dataset(Xva, Yva[:, f], reference=dtr)
        b = lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.3,
                           bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=seed),
                      dtr, num_boost_round=300, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
        pr[:, f] = b.predict(Xte, num_iteration=b.best_iteration)
    return pr, time.time() - t0


VMAX, PADL = 64, 10


def encode(ts):
    """DeepCoder encoding: per example, 3 slots (input 1, input 2, output), each a type flag and 10 value tokens."""
    E = np.zeros((len(ts), 5, 3, PADL + 1), dtype=np.int32)
    for i, t in enumerate(ts):
        for e in range(5):
            slots = [x for x in t["ins"][e]] + [None] * (2 - len(t["ins"][e])) + [t["outs"][e]]
            for s, v in enumerate(slots):
                if v is None:
                    E[i, e, s, 0] = 0
                    E[i, e, s, 1:] = 2 * VMAX + 3
                    continue
                vals = v if isinstance(v, list) else [v]
                E[i, e, s, 0] = 1 if isinstance(v, list) else 2
                tok = [min(max(a, -VMAX), VMAX) + VMAX + (0 if -VMAX < a < VMAX else 0) for a in vals[:PADL]]
                tok = [a + 1 for a in tok]                      # 1 .. 2*VMAX+1 ; 0 = padding
                E[i, e, s, 1:] = tok + [0] * (PADL - len(tok))
    return E


def nn():
    import jax
    import jax.numpy as jnp
    t0 = time.time()
    Etr, Eva, Ete = encode(train), encode(val), encode(test)
    V, D, H = 2 * VMAX + 4, 20, 256
    k = jax.random.split(jax.random.PRNGKey(seed), 6)
    Pm = {"emb": jax.random.normal(k[0], (V, D)) * 0.1, "typ": jax.random.normal(k[1], (3, D)) * 0.1,
          "W1": jax.random.normal(k[2], (3 * (PADL + 1) * D, H)) * (1 / (3 * (PADL + 1) * D)) ** 0.5, "b1": jnp.zeros(H),
          "W2": jax.random.normal(k[3], (H, H)) * (2 / H) ** 0.5, "b2": jnp.zeros(H),
          "W3": jax.random.normal(k[4], (H, H)) * (2 / H) ** 0.5, "b3": jnp.zeros(H),
          "W4": jax.random.normal(k[5], (H, DC.NF)) * (1 / H) ** 0.5, "b4": jnp.zeros(DC.NF)}

    def fwd(Pm, E):
        x = jnp.concatenate([Pm["typ"][E[..., :1]], Pm["emb"][E[..., 1:]]], axis=-2)   # (B,5,3,11,D)
        x = x.reshape(E.shape[0], 5, -1)
        h = jax.nn.relu(x @ Pm["W1"] + Pm["b1"])
        h = jax.nn.relu(h @ Pm["W2"] + Pm["b2"])
        h = jax.nn.relu(h @ Pm["W3"] + Pm["b3"])
        return h.mean(1) @ Pm["W4"] + Pm["b4"]

    def loss(Pm, E, Yb):
        z = fwd(Pm, E)
        return jnp.mean(jnp.maximum(z, 0) - z * Yb + jnp.log1p(jnp.exp(-jnp.abs(z))))

    @jax.jit
    def step(Pm, m, v, t, E, Yb):
        l, g = jax.value_and_grad(loss)(Pm, E, Yb)
        m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
        v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
        Pm = jax.tree_util.tree_map(lambda p, a, b: p - 1e-3 * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), Pm, m, v)
        return Pm, m, v
    ev = jax.jit(loss)
    m = jax.tree_util.tree_map(jnp.zeros_like, Pm)
    v = jax.tree_util.tree_map(jnp.zeros_like, Pm)
    rng = np.random.default_rng(seed)
    best, bad, bestP, t = 1e9, 0, Pm, 0
    for ep in range(60):
        perm = rng.permutation(len(train))
        for i in range(0, len(train) - 127, 128):
            t += 1
            Pm, m, v = step(Pm, m, v, float(t), jnp.asarray(Etr[perm[i:i + 128]]), jnp.asarray(Ytr[perm[i:i + 128]]))
        vl = float(np.mean([float(ev(Pm, jnp.asarray(Eva[i:i + 500]), jnp.asarray(Yva[i:i + 500]))) for i in range(0, len(val), 500)]))
        if vl < best - 1e-4:
            best, bad, bestP = vl, 0, Pm
        else:
            bad += 1
            if bad >= 4:
                break
    z = np.concatenate([np.asarray(fwd(bestP, jnp.asarray(Ete[i:i + 100]))) for i in range(0, len(test), 100)])
    return 1 / (1 + np.exp(-z)), time.time() - t0


def match(beta=0.03):
    """No training. Agreement between the task's (input slot, output) features and each function's behaviour
    description, rare agreements weighted more; the better-matching input slot counts."""
    R = DC.descriptions(feat)                                  # NF x batteries x nfeat
    W = np.zeros(R.shape)
    for j in range(R.shape[2]):
        for b in range(R.shape[1]):
            vals, cnt = np.unique(R[:, b, j], return_counts=True)
            share = dict(zip(vals.tolist(), (cnt / DC.NF).tolist()))
            W[:, b, j] = [-np.log(share[x]) for x in R[:, b, j].tolist()]
    pr = np.zeros((len(test), DC.NF))
    for i, t in enumerate(test):
        sc = []
        for s in range(len(t["sig"])):
            x = Xte[i, s * nfeat:(s + 1) * nfeat]
            sc.append(((R == x[None, None, :]) * W).sum(2).mean(1))
        z = beta * np.max(sc, axis=0)
        z = np.exp(z - z.max())
        pr[i] = z / z.sum()
    return pr, 0.0


TM_CFG = dict(B=1024, C=200, T=30, s=6.0)                  # first setting tried on development seed 100 (shared bits)
TM_CFG.update({k: float(v) if k == "s" else int(v) for k, v in (kv.split("=") for kv in os.environ.get("TM_CFG", "").split(",") if kv)})


def tm():
    """Tsetlin machine (tsetlin.py): rules in propositional logic over bits of the generated features."""
    import tsetlin as TS
    t0 = time.time()
    g = TS.TsetlinGuide(seed=seed, **TM_CFG).fit(Xtr, Ytr, Xva, Yva, log=lambda m: print(m, flush=True))
    pr = g.predict(Xte)
    P["tm_model"] = g
    return pr, time.time() - t0


TMK_CFG = dict(K=128, C=200, T=30, s=3.0)                  # best of 5 settings on development seed 100 (logs/run11_100_tmk_dev*.log)
TMK_CFG.update({k: float(v) if k == "s" else int(v) for k, v in (kv.split("=") for kv in os.environ.get("TMK_CFG", "").split(",") if kv)})


def tmk():
    """Tsetlin machine, one per function, each on its own 128 most informative bits (tsetlin.PerLabelTsetlin)."""
    import tsetlin as TS
    t0 = time.time()
    g = TS.PerLabelTsetlin(seed=seed, **TMK_CFG).fit(Xtr, Ytr, Xva, Yva, log=lambda m: print(m, flush=True))
    return g.predict(Xte), time.time() - t0


def get(name):
    if name not in P:
        P[name] = {"trees": trees, "nn": nn, "match": match, "tm": tm, "tmk": tmk, "blind": lambda: (np.ones((len(test), DC.NF)), 0.0)}[name]()
        print(f"# {name} ready in {P[name][1]:.0f}s", flush=True)
    return P[name]


L = np.array(out["ref_len"])
for arm in arms:
    if "&" in arm or "|" in arm:                               # ensembles: "a&b" geometric mean, "a|b" average of presence probabilities
        parts = arm.replace("|", "&").split("&")
        got = [get(x) for x in parts]
        ps = [np.clip(g[0], 1e-6, 1) for g in got]
        pr = np.exp(np.mean([np.log(p) for p in ps], 0)) if "&" in arm else np.mean(ps, 0)
        fit = sum(g[1] for g in got)
    elif "*" in arm:
        a, b = arm.split("*")
        pa, fa = get(a)
        pb, _ = get(b)
        pa = pa / pa.sum(1, keepdims=True)
        pr, fit = pa * np.power(pb / pb.sum(1, keepdims=True), 0.25), fa
    else:
        pr, fit = get(arm)
    t0 = time.time()
    cands, progs = [], []
    for i, t in enumerate(test):
        c, p = DC.search(t, pr[i], BUDGET)
        if c is not None:
            assert DC.check(t, p)                                  # re-execute every solution
        cands.append(c)
        progs.append(None if p is None else [[DC.NAMES[f], list(a)] for f, a in p])
    s = time.time() - t0
    c = np.array([x if x is not None else 10 ** 9 for x in cands])
    out["results"][arm] = {"cands": cands, "progs": progs, "fit_s": fit, "search_s": s}
    print(f"seed {seed} {arm:12s} @1000 {np.mean(c<=1000):.3f} @10000 {np.mean(c<=10000):.3f} (5 lines {np.mean(c[L==5]<=10000):.3f}) | "
          f"fit {fit:.0f}s search {s:.0f}s", flush=True)
    json.dump(out, open(fname, "w"))
