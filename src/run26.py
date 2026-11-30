"""Study 26: learned guidance inside the fast bottom-up search (oeg.c), against the same search without it.

Arms, all in the same C search (oeg.c), each run with one of three fixed orders of the functions; the learned arms
with the guide and value scorer of the training seed that goes with that order:
  plain       every function costs 1, no value scorer
  guide       function costs from the per-line guide of the task (its time for the task is added to the clock)
  val         every function costs 1; the value scorer's penalty on each new value
  guide+val   both

Tasks: 5 examples (lists of 0 to 5 elements, numbers 0 to 5, values within -50..50, the benchmark's interpreter),
certified by the exact search of oe.c to need their length. Cells: "bench 6" and "bench 5" (the generator of
study 24 with 5 examples), "habits 6" (inputs may go unread, an output may equal an input in up to 4 examples).
The learned parts are trained on generated tasks of 2 to 5 lines (not certified), so 6-line tasks are also a test
of length generalization.

  python3 run26.py tasks <tag> <seed> <n per cell>
  python3 run26.py guide <tag> <training seed>        the per-line guide trained on 5-example tasks; its time per task
  python3 run26.py traces <training seed> <part>/<of>  value traces of the plain search on training tasks
  python3 run26.py scorer <training seed>             64 trees on the traces
  python3 run26.py run <tag> <k> <part>/<of>          the four arms with order k and training seed SEEDS[k]
"""
import glob
import json
import os
import pickle
import random
import sys
import time

import numpy as np

import deepcoder as DC
import oe
import oeg
import run20 as R
import run24 as R24
import run25

CACHE, RES, log = R.CACHE, R.RES, R.log
SPEC = dict(R24.SPECS["bench"], n_ex=5)
CELLS = (("bench", 6), ("bench", 5), ("habits", 6))
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study26.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
# settings fixed in development (seed 100); see docs/prereg_study26.md
P = dict(gs=1.0, cmax=6, wpen=1.0, zref=-2.0, pmax=8, t_max=3.0, n_trees=64, leaves=16, depth=4)
if REG:
    P.update(REG["settings"])
ARMS = ("plain", "guide", "val", "guide+val")


def seeds_for(tag):
    return [100, 100, 100] if tag == "dev" else REG["training_seeds"]


# ------------------------------------------------------------------------------------------------- tasks
def make_task(rng, L, habits):
    sp = SPEC
    if not habits:
        return run25.make_task(rng, L, False, sp)
    while True:                                   # outputs may equal an input in up to 4 of the 5 examples
        t = run25.make_task(rng, L, True, dict(sp, n_ex=5))
        return t


def tasks(tag, seed, n, off=600):
    R24.bench()
    oe.setup()
    f = f"{CACHE}/tasks26_{tag}.pkl"
    assert not os.path.exists(f), f
    base = 200000 + 1000 * seed
    out, info = [], {}
    for split, L in CELLS:
        rng = random.Random(base + off + (10 if split == "habits" else 0) + L)    # off: 600 in study 26; study 27 adds a second development set
        kept = tried = 0
        t0 = time.time()
        while kept < n:
            t = make_task(rng, L, split == "habits")
            tried += 1
            if run25.certified(t, L):
                out.append(dict(t, split=split, index=kept))
                kept += 1
        info[f"{split} {L}"] = {"made": tried, "kept": kept, "seconds": round(time.time() - t0)}
        log(f"tasks26 {tag} {split} {L} lines: {kept} kept of {tried} made, {time.time()-t0:.0f}s")
    pickle.dump(out, open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    json.dump({"seed": seed, "n": n, "cells": info}, open(f"{RES}/tasks26_{tag}.json", "w"), indent=1)


def load_tasks(tag):
    return pickle.load(open(f"{CACHE}/tasks26_{tag}.pkl", "rb"))


def fresh(t, i):
    return R24.fresh_inputs(t, 2600003 + 7 * i)


# ------------------------------------------------------------------------------------------------- the guide
def guide(tag, seed, n_per_len=6000, n_val=400, n_time=100):
    """The per-line guide of studies 16-24, trained on 5-example tasks of 1 to 5 lines (training seed), for the tasks
    of a tag; and the CPU time it takes for one task on its own."""
    import lightgbm as lgb
    from nnps.domains import DeepCoderDomain
    R24.bench()
    ts = load_tasks(tag)
    d = object.__new__(DeepCoderDomain)
    d.DC, d.seed = DC, seed
    d.feat, d.nfeat, _ = DC.make_featurizer()
    base = 200000 + 1000 * seed
    mk = lambda n, s, L: [run25.make_task(random.Random(s * 100 + i), L, False, SPEC) for i in range(n)]
    d.train = sum([mk(n_per_len, base + 650 + L, L) for L in (1, 2, 3, 4, 5)], [])
    d.val = sum([mk(n_val, base + 660 + L, L) for L in (1, 2, 3, 4, 5)], [])
    Xtr, Xva, Xte = d._F(d.train), d._F(d.val), d._F(ts)

    def rows(tt, X):
        Rr, Yl = [], []
        for i, t in enumerate(tt):
            for k, (f, _) in enumerate(t["prog"]):
                Rr.append(np.append(X[i], k))
                y = np.zeros(DC.NF, dtype=np.float32); y[f] = 1
                Yl.append(y)
        return np.array(Rr, dtype=np.float32), np.array(Yl)
    Rt, Yt = rows(d.train, Xtr)
    Rv, Yv = rows(d.val, Xva)
    Q = np.concatenate([np.hstack([Xte, np.full((len(Xte), 1), k, dtype=np.float32)]) for k in range(DC.MAXT)])
    out, models = np.zeros((DC.MAXT * len(Xte), DC.NF)), []
    for f in range(DC.NF):
        dtr = lgb.Dataset(Rt, Yt[:, f], free_raw_data=False)
        dva = lgb.Dataset(Rv, Yv[:, f], reference=dtr)
        b = lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.3, bagging_fraction=0.8,
                           bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=seed),
                      dtr, num_boost_round=300, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
        out[:, f] = b.predict(Q, num_iteration=b.best_iteration)
        models.append((b, b.best_iteration))
    pl = out.reshape(DC.MAXT, len(Xte), DC.NF).transpose(1, 0, 2).astype(np.float32)
    np.save(f"{CACHE}/guide26_{tag}_{seed}.npy", pl)
    tm = []
    for t in ts[:n_time]:
        c0 = time.process_time()
        x = d._F([t])
        q = np.vstack([np.append(x[0], k) for k in range(DC.MAXT)]).astype(np.float32)
        for b, it in models:
            b.predict(q, num_iteration=it)
        tm.append(time.process_time() - c0)
    json.dump({"seed": seed, "tasks_timed": len(tm), "median_s": float(np.median(tm)), "mean_s": float(np.mean(tm))}, open(f"{RES}/guide26_{tag}_{seed}_time.json", "w"))
    log(f"guide26 {tag} {seed}: {len(ts)} tasks; one task on its own {np.median(tm)*1000:.1f} ms (median)")


def costs(pl, gs=None, cmax=None):
    """Function costs from the guide: 1 + gs * -log(the function's highest probability over the lines), capped."""
    gs = P["gs"] if gs is None else gs
    cmax = P["cmax"] if cmax is None else cmax
    p = np.clip(pl.max(0), 1e-6, 1.0)
    return [int(1 + min(cmax, np.floor(gs * -np.log(x)))) for x in p]


# ------------------------------------------------------------------------------------------------- value scorer
def traces(seed, part, of, n_per_len=750, max_exec=300000):
    """Training traces: the plain search on generated 5-example tasks of 2 to 5 lines; a value is positive when it
    equals a line of the task's program."""
    R24.bench()
    oeg.setup()
    base = 200000 + 1000 * seed
    Xs, ys, g = [], [], []
    j = 0
    for L in (2, 3, 4, 5):
        for i in range(n_per_len):
            j += 1
            if j % of != part:
                continue
            t = run25.make_task(random.Random((base + 670 + L) * 100000 + i), L, False, SPEC)
            X, y, _ = oeg.trace(t, max_exec=max_exec, cap=600, capneg=200, stride=37)
            Xs.append(X); ys.append(y); g.append(np.full(len(y), j))
    X, y, g = np.concatenate(Xs), np.concatenate(ys), np.concatenate(g)
    np.savez(f"{CACHE}/traces26_{seed}_{part}of{of}.npz", X=X, y=y, g=g)
    log(f"traces26 {seed} {part}/{of}: {len(y):,} rows, {int(y.sum()):,} positive")


def scorer(seed):
    import lightgbm as lgb
    fs = sorted(glob.glob(f"{CACHE}/traces26_{seed}_*of*.npz"))
    Z = [np.load(f) for f in fs]
    X, y, g = (np.concatenate([z[k] for z in Z]) for k in ("X", "y", "g"))
    va = (g % 10) == 0
    t0 = time.time()
    b = lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=P["leaves"], max_depth=P["depth"], min_data_in_leaf=50, feature_fraction=0.8,
                       bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed),
                  lgb.Dataset(X[~va], y[~va]), num_boost_round=P["n_trees"])
    from sklearn.metrics import roc_auc_score
    auc = float(roc_auc_score(y[va], b.predict(X[va])))
    b.save_model(f"{CACHE}/scorer26_{seed}.txt")
    # the C trees give LightGBM's raw score
    oeg.set_model(b)
    raw = b.predict(X[va][:2000], raw_score=True)
    info = {"seed": seed, "rows": int(len(y)), "positive": int(y.sum()), "auc_heldout": auc, "fit_s": time.time() - t0}
    json.dump(info, open(f"{RES}/scorer26_{seed}.json", "w"), indent=1)
    log(f"scorer26 {seed}: {info}; raw score range {raw.min():.2f}..{raw.max():.2f}")


def load_scorer(seed):
    import lightgbm as lgb
    b = lgb.Booster(model_file=f"{CACHE}/scorer26_{seed}.txt")
    oeg.set_model(b)
    return b


# ------------------------------------------------------------------------------------------------- runs
def _named(prog):
    return [[DC.NAMES[f], list(a)] for f, a in prog]


def run(tag, k, part, of, arms=ARMS, t_max=None):
    R24.bench()
    oe.setup(); oeg.setup()
    ts = load_tasks(tag)
    seed = seeds_for(tag)[k - 1]
    pl = np.load(f"{CACHE}/guide26_{tag}_{seed}.npy")
    gtime = json.load(open(f"{RES}/guide26_{tag}_{seed}_time.json"))["median_s"]
    load_scorer(seed)
    pm = run25.order(k)
    t_max = P["t_max"] if t_max is None else t_max
    f = f"{RES}/results26_{tag}_{k}_{part}of{of}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"tag": tag, "order": k, "seed": seed, "guide_s": gtime, "settings": P, "idx": [], "arms": {a: [] for a in arms}}
    done = set(res["idx"])
    for i in range(part, len(ts), of):
        if i in done:
            continue
        t, fr = ts[i], fresh(ts[i], i)
        L = len(t["prog"])
        for arm in arms:
            cost = costs(pl[i]) if "guide" in arm else None
            r = oeg.search(t, cost=cost, model="val" in arm, wpen=P["wpen"], zref=P["zref"], pmax=P["pmax"], maxl=L, time_limit=t_max, perm=pm)
            row = {"exec_fit": r["exec_fit"], "cpu": r["cpu"] if r["prog"] else None, "exec": r["exec"], "cpu_end": r["cpu"], "lines": r["lines"],
                   "scored": r["scored"], "right": None}
            if r["prog"] is not None:
                assert DC.check(t, r["prog"]) and len(r["prog"]) == r["lines"]
                row["right"] = R24.right_on(t, _named(r["prog"]), fr)
            res["arms"][arm].append(row)
        res["idx"].append(i)
        if len(res["idx"]) % 10 == 0:
            json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"run26 {tag} order {k} {part}/{of} done: {len(res['idx'])} tasks")


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "tasks":
        tasks(a[0], int(a[1]), int(a[2]))
    elif cmd == "guide":
        guide(a[0], int(a[1]))
    elif cmd == "traces":
        p, o = a[1].split("/")
        traces(int(a[0]), int(p), int(o))
    elif cmd == "scorer":
        scorer(int(a[0]))
    elif cmd == "run":
        p, o = a[2].split("/")
        run(a[0], int(a[1]), int(p), int(o), **R.kv(a[3:]))
