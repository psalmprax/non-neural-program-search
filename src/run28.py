"""Study 28: the method of studies 26-27 in three new vocabularies (integer lists with large values, strings,
bit-vectors), and one scorer for all of them.

Per vocabulary, the same procedure (nothing carried over from DeepCoder but the method):
  traces    the plain search on generated tasks one to (hard length - 2) lines shorter than the hard cell, with every
            generated relation (and, in a second pass over the same searches, the universal features)
  select    the 50 generated relations with the most gain; scorers: "gen" (the 50 and the function that made the
            value), "uni" (the universal features), both 64 trees of depth 4
  pooled    "uni_pool": universal features trained on the traces of all three vocabularies;
            "uni_loo": the same trained on the two other vocabularies only (the vocabulary itself never seen)
  run       arms plain, gen, uni, uni_pool, uni_loo on certified tasks of the hard length and one line less

  python3 run28.py tasks <voc> <tag> <seed> <n per cell>
  python3 run28.py traces <voc> <seed> <part>/<of>
  python3 run28.py select <voc> <seed>
  python3 run28.py pooled <seed>
  python3 run28.py run <voc> <tag> <k> <part>/<of> [arms=...] [zref=...] [sub=...]
"""
import glob
import importlib
import json
import os
import pickle
import random
import sys
import time

import numpy as np

import vocab
import xe

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
REGFILE = os.path.join(HERE, "..", "docs", "prereg_study28.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
VOCS = ("il", "st", "bv")
HARD = {"il": 6, "st": 6, "bv": 5}                 # the length where the plain search has mostly not finished in 1 s (development)
P = dict(wpen=1.0, zref=-2.0, pmax=8, t_max=3.0, n_trees=64, leaves=16, depth=4, k_sel=50, n_per_len=750)
if REG:
    P.update(REG["settings"])
    HARD.update(REG.get("hard", {}))


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def V_(voc):
    return importlib.import_module("voc_" + voc)


def cells(voc):
    return [HARD[voc], HARD[voc] - 1]


def seeds_for(tag):
    return [100, 100, 100] if tag.startswith("dev") else REG["training_seeds"]


# ------------------------------------------------------------------------------------------------- tasks
def tasks(voc, tag, seed, n, off=950):
    V = V_(voc)
    E = xe.Engine(V)
    f = f"{CACHE}/tasks28_{voc}_{tag}.pkl"
    assert not os.path.exists(f), f
    base = 200000 + 1000 * seed
    out, info = [], {}
    for L in cells(voc):
        rng = random.Random(base + off + 10 * VOCS.index(voc) + L)
        kept = made = 0
        t0 = time.time()
        while kept < n:
            t = vocab.make_task(V, rng, L)
            made += 1
            r = E.exact(t, L - 1)
            assert not r["stopped"]
            if r["prog"] is None:
                out.append(dict(t, length=L, index=kept))
                kept += 1
        info[str(L)] = {"made": made, "kept": kept, "seconds": round(time.time() - t0)}
        log(f"tasks28 {voc} {tag} {L} lines: {kept} kept of {made} made, {time.time() - t0:.0f}s")
    pickle.dump(out, open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    json.dump({"vocabulary": voc, "seed": seed, "n": n, "cells": info}, open(f"{RES}/tasks28_{voc}_{tag}.json", "w"), indent=1)


def load_tasks(voc, tag):
    return pickle.load(open(f"{CACHE}/tasks28_{voc}_{tag}.pkl", "rb"))


def fresh(V, t, i):
    return vocab.fresh_inputs(V, t, 2600003 + 7 * i)


# ------------------------------------------------------------------------------------------------- scorers
def train_tasks(voc, seed):
    V = V_(voc)
    base = 200000 + 1000 * seed
    for L in range(2, HARD[voc]):
        for i in range(P["n_per_len"]):
            yield vocab.make_task(V, random.Random((base + 970 + 10 * VOCS.index(voc) + L) * 100000 + i), L)


def traces(voc, seed, part, of):
    V = V_(voc)
    E = xe.Engine(V)
    rows = {"pool": [], "uni": []}
    ys, g = [], []
    for j, t in enumerate(train_tasks(voc, seed)):
        if j % of != part:
            continue
        E.set_mode("pool", fn=True)
        X1, y1, _ = E.trace(t, maxl=len(t["prog"]))
        E.set_mode("uni")
        X2, y2, _ = E.trace(t, maxl=len(t["prog"]))
        assert np.array_equal(y1, y2)
        rows["pool"].append(X1); rows["uni"].append(X2); ys.append(y1); g.append(np.full(len(y1), j))
    np.savez_compressed(f"{CACHE}/traces28_{voc}_{seed}_{part}of{of}.npz", Xp=np.concatenate(rows["pool"]), Xu=np.concatenate(rows["uni"]),
                        y=np.concatenate(ys), g=np.concatenate(g))
    log(f"traces28 {voc} {seed} {part}/{of}: {sum(len(y) for y in ys):,} rows, {int(sum(y.sum() for y in ys)):,} positive")


def _load_traces(voc, seed):
    Z = [np.load(f) for f in sorted(glob.glob(f"{CACHE}/traces28_{voc}_{seed}_*of*.npz"))]
    return tuple(np.concatenate([z[k] for z in Z]) for k in ("Xp", "Xu", "y", "g"))


def _fit(X, y, seed, rounds):
    import lightgbm as lgb
    return lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=P["leaves"], max_depth=P["depth"], min_data_in_leaf=50, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed), lgb.Dataset(X, y), num_boost_round=rounds)


def _auc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


def select(voc, seed):
    V = V_(voc)
    E = xe.Engine(V)
    Xp, Xu, y, g = _load_traces(voc, seed)
    va = (g % 10) == 0
    npool = Xp.shape[1] - 1
    t0 = time.time()
    full = _fit(Xp[~va][:, :npool], y[~va], seed, 200)
    gain = full.feature_importance("gain")
    sel = [int(j) for j in np.argsort(-gain)[:P["k_sel"]] if gain[j] > 0]
    names = E.pool_names()
    out = {"vocabulary": voc, "seed": seed, "rows": int(len(y)), "positive": int(y.sum()), "pool": npool, "selected": sel, "names": [names[j] for j in sel],
           "auc_full_pool": _auc(y[va], full.predict(Xp[va][:, :npool]))}
    cols = sel + [npool]
    b = _fit(Xp[~va][:, cols], y[~va], seed, P["n_trees"])
    out["auc_gen"] = _auc(y[va], b.predict(Xp[va][:, cols]))
    b.save_model(f"{CACHE}/scorer28_{voc}_{seed}_gen.txt")
    b = _fit(Xu[~va], y[~va], seed, P["n_trees"])
    out["auc_uni"] = _auc(y[va], b.predict(Xu[va]))
    b.save_model(f"{CACHE}/scorer28_{voc}_{seed}_uni.txt")
    out["seconds"] = time.time() - t0
    json.dump(out, open(f"{RES}/select28_{voc}_{seed}.json", "w"), indent=1)
    log(f"select28 {voc} {seed}: {len(sel)} of {npool} relations; held-out AUC: pool {out['auc_full_pool']:.3f}, gen {out['auc_gen']:.3f}, uni {out['auc_uni']:.3f}")


def pooled(seed):
    """Universal scorers on the traces of several vocabularies: all three, and each leave-one-out. Each vocabulary
    contributes the same number of rows (the smallest), so none dominates."""
    D = {v: _load_traces(v, seed) for v in VOCS}
    m = min(len(D[v][2]) for v in VOCS)
    rng = np.random.default_rng(seed)
    take = {v: np.sort(rng.choice(len(D[v][2]), m, replace=False)) for v in VOCS}
    out = {"seed": seed, "rows_per_vocabulary": int(m)}
    for name, members in [("pool", VOCS)] + [(f"loo_{v}", tuple(w for w in VOCS if w != v)) for v in VOCS]:
        X = np.concatenate([D[v][1][take[v]] for v in members])
        y = np.concatenate([D[v][2][take[v]] for v in members])
        g = np.concatenate([D[v][3][take[v]] for v in members])
        va = (g % 10) == 0
        b = _fit(X[~va], y[~va], seed, P["n_trees"])
        b.save_model(f"{CACHE}/scorer28_{name}_{seed}.txt")
        # held-out AUC on each vocabulary's own held-out rows (for loo: the left-out vocabulary is wholly unseen)
        out[name] = {v: _auc(D[v][2][(D[v][3] % 10) == 0], b.predict(D[v][1][(D[v][3] % 10) == 0])) for v in VOCS}
    json.dump(out, open(f"{RES}/pooled28_{seed}.json", "w"), indent=1)
    log(f"pooled28 {seed}: {out}")


def use_scorer(E, voc, seed, arm):
    import lightgbm as lgb
    if arm == "gen":
        sel = json.load(open(f"{RES}/select28_{voc}_{seed}.json"))["selected"]
        E.set_model(lgb.Booster(model_file=f"{CACHE}/scorer28_{voc}_{seed}_gen.txt"))
        E.set_mode("gen", fn=True, sel=sel)
    elif arm == "uni":
        E.set_model(lgb.Booster(model_file=f"{CACHE}/scorer28_{voc}_{seed}_uni.txt"))
        E.set_mode("uni")
    elif arm == "uni_pool":
        E.set_model(lgb.Booster(model_file=f"{CACHE}/scorer28_pool_{seed}.txt"))
        E.set_mode("uni")
    elif arm == "uni_loo":
        E.set_model(lgb.Booster(model_file=f"{CACHE}/scorer28_loo_{voc}_{seed}.txt"))
        E.set_mode("uni")
    else:
        raise ValueError(arm)


# ------------------------------------------------------------------------------------------------- runs
def arm_spec(name):
    """'plain', or '<scorer>' or '<scorer>@z<zref>' (development only); anything after '#' only names a batch"""
    base, _, z = name.split("#")[0].partition("@z")
    return base, (float(z) if z else None)


def run(voc, tag, k, part, of, arms="plain,gen,uni,uni_pool,uni_loo", zref=None, t_max=None, sub=""):
    V = V_(voc)
    E = xe.Engine(V)
    E.set_lazy(True)                                  # universal features: only the kinds the trees read (speed only; test_xe.py)
    ts = load_tasks(voc, tag)
    seed = seeds_for(tag)[k - 1]
    pm = vocab.order(V, k)
    t_max = P["t_max"] if t_max is None else float(t_max)
    zdef = P["zref"] if zref is None else float(zref)
    if REG and not tag.startswith("dev"):
        zdef = REG["zref"][voc]
    arms = arms.split(",")
    f = f"{RES}/results28_{voc}_{tag}{'_' + sub if sub else ''}_{k}_{part}of{of}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"vocabulary": voc, "tag": tag, "order": k, "seed": seed, "settings": P, "zref": zdef, "idx": [],
                                                       "arms": {a: [] for a in arms}}
    done = set(res["idx"])
    for i in range(part, len(ts), of):
        if i in done:
            continue
        t, fr = ts[i], fresh(V, ts[i], i)
        L = len(t["prog"])
        for arm in arms:
            base, z = arm_spec(arm)
            if base != "plain":
                use_scorer(E, voc, seed, base)
            r = E.search(t, model=base != "plain", wpen=P["wpen"], zref=zdef if z is None else z, pmax=P["pmax"], maxl=L, time_limit=t_max, perm=pm)
            row = {"exec_fit": r["exec_fit"], "cpu": r["cpu"] if r["prog"] else None, "exec": r["exec"], "cpu_end": r["cpu"], "lines": r["lines"],
                   "scored": r["scored"], "right": None, "guide": 0.0}
            if r["prog"] is not None:
                assert vocab.check(V, t, r["prog"]) and len(r["prog"]) == r["lines"], (voc, i, arm)
                row["right"] = vocab.right_on(V, t, r["prog"], fr)
            res["arms"][arm].append(row)
        res["idx"].append(i)
        if len(res["idx"]) % 10 == 0:
            json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"run28 {voc} {tag} order {k} {part}/{of} done: {len(res['idx'])} tasks, arms {arms}")


def kv(args):
    out = {}
    for a in args:
        k, v = a.split("=", 1)
        out[k] = v
    return out


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "tasks":
        tasks(a[0], a[1], int(a[2]), int(a[3]), **{k: int(v) for k, v in kv(a[4:]).items()})
    elif cmd == "traces":
        p, o = a[2].split("/")
        traces(a[0], int(a[1]), int(p), int(o))
    elif cmd == "select":
        select(a[0], int(a[1]))
    elif cmd == "pooled":
        pooled(int(a[0]))
    elif cmd == "run":
        p, o = a[3].split("/")
        run(a[0], a[1], int(a[2]), int(p), int(o), **kv(a[4:]))
