"""Study 27: generated relations inside the fast search (oeg.c), and the guide on top of the value scorer.

Everything runs in oeg.c, on the tasks of study 26's format (5 examples, certified lengths).

Value scorers (all 64 boosted trees of depth 4, trained on traces of the plain search on the same 3,000 generated
tasks of 2-5 lines as study 26):
  hand   study 26's: 50 relations written for this language, and the function that made the value
  gen    50 relations chosen by the system from 292 it generates from the language (oeg.c, gen_feats): the target
         passed through each one-argument function, compared with the value by type-level comparisons. The 50 are
         the ones with the most total gain in boosted trees fitted on all 292 (training traces only).
  genx   the same 50 without the function that made the value

  python3 run27.py traces <training seed> <part>/<of>     traces with every generated relation
  python3 run27.py select <training seed>                  the 50 relations with the most gain; the gen and genx scorers
  python3 run27.py run <tag> <k> <part>/<of> [arms=...] [engine=...]
"""
import glob
import json
import os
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
import run26

CACHE, RES, log = R.CACHE, R.RES, R.log
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study27.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
K_SEL = 50
P = dict(run26.P)
# engine and guide settings chosen in development (docs/prereg_study27.md); "s26" is study 26's engine
ENGINES = {"s26": dict(oneline=False, dagbase=False), "one": dict(oneline=True, dagbase=False), "dag": dict(oneline=False, dagbase=True),
           "one+dag": dict(oneline=True, dagbase=True)}
GUIDES = {"g1": dict(gs=1.0, cmax=6, how="max"), "g05": dict(gs=0.5, cmax=6, how="max"), "g025": dict(gs=0.25, cmax=6, how="max"),
          "pres": dict(gs=1.0, cmax=6, how="presence"), "g05c2": dict(gs=0.5, cmax=2, how="max")}
if REG:
    P.update(REG.get("settings", {}))


def seeds_for(tag):
    return [100, 100, 100] if tag.startswith("dev") else REG["training_seeds"]


def costs(pl, gs, cmax, how):
    p = pl.max(0) if how == "max" else 1 - np.prod(1 - np.clip(pl, 0, 1), 0)
    p = np.clip(p, 1e-6, 1.0)
    return [int(1 + min(cmax, np.floor(gs * -np.log(x)))) for x in p]


# ------------------------------------------------------------------------------------------------- scorers
def traces(seed, part, of, n_per_len=750, max_exec=300000):
    """Study 26's training tasks and plain search, with every generated relation recorded."""
    R24.bench()
    oeg.setup()
    oeg.set_mode("pool", fn=True)
    base = 200000 + 1000 * seed
    Xs, ys, g = [], [], []
    j = 0
    for L in (2, 3, 4, 5):
        for i in range(n_per_len):
            j += 1
            if j % of != part:
                continue
            t = run25.make_task(random.Random((base + 670 + L) * 100000 + i), L, False, run26.SPEC)
            X, y, _ = oeg.trace(t, max_exec=max_exec, cap=600, capneg=200, stride=37)
            Xs.append(X); ys.append(y); g.append(np.full(len(y), j))
    X, y, g = np.concatenate(Xs), np.concatenate(ys), np.concatenate(g)
    np.savez_compressed(f"{CACHE}/traces27_{seed}_{part}of{of}.npz", X=X, y=y, g=g)
    log(f"traces27 {seed} {part}/{of}: {len(y):,} rows, {int(y.sum()):,} positive, {X.shape[1]} columns")


def _fit(X, y, seed, rounds):
    import lightgbm as lgb
    return lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=P["leaves"], max_depth=P["depth"], min_data_in_leaf=50, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed), lgb.Dataset(X, y), num_boost_round=rounds)


def select(seed):
    from sklearn.metrics import roc_auc_score
    Z = [np.load(f) for f in sorted(glob.glob(f"{CACHE}/traces27_{seed}_*of*.npz"))]
    X, y, g = (np.concatenate([z[k] for z in Z]) for k in ("X", "y", "g"))
    va = (g % 10) == 0
    npool = X.shape[1] - 1                                     # the last column is the function
    t0 = time.time()
    full = _fit(X[~va][:, :npool], y[~va], seed, 200)
    gain = full.feature_importance("gain")
    sel = [int(j) for j in np.argsort(-gain)[:K_SEL] if gain[j] > 0]
    names = oeg.pool_names()
    out = {"seed": seed, "selected": sel, "names": [names[j] for j in sel], "auc_full_pool": float(roc_auc_score(y[va], full.predict(X[va][:, :npool]))), "rows": int(len(y))}
    for name, cols in (("gen", sel + [npool]), ("genx", sel)):
        b = _fit(X[~va][:, cols], y[~va], seed, P["n_trees"])
        out[f"auc_{name}"] = float(roc_auc_score(y[va], b.predict(X[va][:, cols])))
        b.save_model(f"{CACHE}/scorer27_{seed}_{name}.txt")
    out["seconds"] = time.time() - t0
    json.dump(out, open(f"{RES}/select27_{seed}.json", "w"), indent=1)
    log(f"select27 {seed}: {len(sel)} relations; held-out AUC: full pool {out['auc_full_pool']:.3f}, gen {out['auc_gen']:.3f}, genx {out['auc_genx']:.3f}")


def use_scorer(seed, kind):
    """Load a scorer into oeg.c and set its feature mode."""
    import lightgbm as lgb
    if kind == "hand":
        b = lgb.Booster(model_file=f"{CACHE}/scorer26_{seed}.txt")
        oeg.set_model(b)
        return "hand", []
    sel = json.load(open(f"{RES}/select27_{seed}.json"))["selected"]
    b = lgb.Booster(model_file=f"{CACHE}/scorer27_{seed}_{kind}.txt")
    oeg.set_model(b)
    return "gen", sel


# ------------------------------------------------------------------------------------------------- runs
ARMS = {"plain": (None, None), "val_hand": ("hand", None), "val_gen": ("gen", None), "val_genx": ("genx", None),
        "guide+val_hand": ("hand", "g1"), "guide+val_gen": ("gen", "g1")}


def arm_spec(name):
    """'plain', 'val_<scorer>', 'guide', 'guide+val_<scorer>', each optionally '@<guide setting>'."""
    base, _, gset = name.partition("@")
    scorer = base.split("val_")[1] if "val_" in base else None
    guide = (gset or "g1") if base.startswith("guide") else None
    return scorer, guide


def run(tag, k, part, of, arms="plain,val_hand,val_gen", engine="s26", t_max=None, sub=""):
    R24.bench()
    oe.setup(); oeg.setup()
    ts = run26.load_tasks(tag)
    seed = seeds_for(tag)[k - 1]
    pl = np.load(f"{CACHE}/guide26_{tag}_{seed}.npy")
    gtime = json.load(open(f"{RES}/guide26_{tag}_{seed}_time.json"))["median_s"]
    pm = run25.order(k)
    eng = ENGINES[engine]
    t_max = P["t_max"] if t_max is None else float(t_max)
    arms = arms.split(",")
    f = f"{RES}/results27_{tag}{'_' + sub if sub else ''}_{engine}_{k}_{part}of{of}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"tag": tag, "order": k, "seed": seed, "engine": engine, "guide_s": gtime, "settings": P, "idx": [], "arms": {a: [] for a in arms}}
    done = set(res["idx"])
    loaded = None
    for i in range(part, len(ts), of):
        if i in done:
            continue
        t, fr = ts[i], run26.fresh(ts[i], i)
        L = len(t["prog"])
        for arm in arms:
            scorer, guide = arm_spec(arm)
            if scorer and loaded != scorer:
                mode, sel = use_scorer(seed, scorer)
                loaded = scorer
            if scorer:
                oeg.set_mode(mode, fn=(scorer != "genx"), sel=sel, **eng)
            else:
                oeg.set_mode("hand", **eng)
            cost = costs(pl[i], **GUIDES[guide]) if guide else None
            r = oeg.search(t, cost=cost, model=scorer is not None, wpen=P["wpen"], zref=P["zref"], pmax=P["pmax"], maxl=L, time_limit=t_max, perm=pm)
            row = {"exec_fit": r["exec_fit"], "cpu": r["cpu"] if r["prog"] else None, "exec": r["exec"], "cpu_end": r["cpu"], "lines": r["lines"],
                   "scored": r["scored"], "right": None, "guide": gtime if guide else 0.0}
            if r["prog"] is not None:
                assert DC.check(t, r["prog"]) and len(r["prog"]) == r["lines"]
                row["right"] = R24.right_on(t, run26._named(r["prog"]), fr)
            res["arms"][arm].append(row)
        res["idx"].append(i)
        if len(res["idx"]) % 10 == 0:
            json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"run27 {tag} {engine} order {k} {part}/{of} done: {len(res['idx'])} tasks, arms {arms}")


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "traces":
        p, o = a[1].split("/")
        traces(int(a[0]), int(p), int(o))
    elif cmd == "select":
        select(int(a[0]))
    elif cmd == "run":
        p, o = a[2].split("/")
        run(a[0], int(a[1]), int(p), int(o), **R.kv(a[3:]))
