"""Study 29: the engine with the exact pair filter; the scorer of study 28 against simple learned baselines (a fixed
order and costs from function frequencies, and per-task costs predicted from the examples before the search, as in
DeepCoder); alternation of the plain and the scored order; universal scorers pooled over vocabularies with matched
rows; 6-line bit-vectors. Registered in docs/prereg_study29.md before its test tasks exist.

  python3 run29.py tasks <voc> <tag> <seed> <n>
  python3 run29.py traces5 bv <seed> <part>/<of>     traces of 5-line bit-vector training programs (2-4 lines: study 28)
  python3 run29.py select bv <seed>                  bit-vector scorers (study 28's serve integer lists and strings)
  python3 run29.py static <voc> <seed>               function frequencies of the training programs
  python3 run29.py t0 <voc> <seed>                   the model of which functions a task's program has
  python3 run29.py pooled <seed>                     universal scorers over vocabularies, matched rows
  python3 run29.py run <voc> <tag> <k> <part>/<of> [arms=a,b] [cells=6,5] [t_max=3] [sub=name] [n_first=n]
"""
import glob
import importlib
import json
import math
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
REGFILE = os.path.join(HERE, "..", "docs", "prereg_study29.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
VOCS = ("il", "st", "bv")
HARD = {"il": 6, "st": 6, "bv": 6}
P = dict(wpen=1.0, zref=-3.0, pmax=8, t_max=3.0, n_trees=64, leaves=16, depth=4, k_sel=50, n_per_len=750,
         lam_static=1.0, lam_t0=1.0, t0_trees=200, pool_trees=192, cost_cap=64)
if REG:
    P.update(REG["settings"])
    HARD.update(REG.get("hard", {}))
PRIMARY = ("plain", "static", "t0", "gen", "gen_static", "alt")
POOLED = ("uni_m", "pool", "pool3", "pool3_id", "loo3")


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
    """n tasks per cell; a task of L lines is kept only if the exact search finds no program of L - 1 lines"""
    V = V_(voc)
    E = xe.Engine(V)
    f = f"{CACHE}/tasks29_{voc}_{tag}.pkl"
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
        log(f"tasks29 {voc} {tag} {L} lines: {kept} kept of {made} made, {time.time() - t0:.0f}s")
    pickle.dump(out, open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    json.dump({"vocabulary": voc, "seed": seed, "n": n, "cells": info}, open(f"{RES}/tasks29_{voc}_{tag}.json", "w"), indent=1)


def load_tasks(voc, tag):
    return pickle.load(open(f"{CACHE}/tasks29_{voc}_{tag}.pkl", "rb"))


def fresh(V, t, i):
    return vocab.fresh_inputs(V, t, 2600003 + 7 * i)


# ------------------------------------------------------------------------------------------------- training data
def train_tasks(voc, seed, lengths=None):
    """the training programs of study 28 (same generator and seeds), lengths 2 .. HARD - 1"""
    V = V_(voc)
    base = 200000 + 1000 * seed
    for L in (lengths or range(2, HARD[voc])):
        for i in range(P["n_per_len"]):
            yield vocab.make_task(V, random.Random((base + 970 + 10 * VOCS.index(voc) + L) * 100000 + i), L)


def traces5(voc, seed, part, of):
    """Traces of the 5-line training programs of a vocabulary whose study 28 traces stop at 4 lines; numbered after
    them, so the held-out tenth is chosen as in study 28."""
    V = V_(voc)
    E = xe.Engine(V)
    L = HARD[voc] - 1
    j0 = (L - 2) * P["n_per_len"]
    rows = {"pool": [], "uni": []}
    ys, g = [], []
    for i, t in enumerate(train_tasks(voc, seed, [L])):
        j = j0 + i
        if j % of != part:
            continue
        E.set_mode("pool", fn=True)
        X1, y1, _ = E.trace(t, maxl=len(t["prog"]))
        E.set_mode("uni")
        X2, y2, _ = E.trace(t, maxl=len(t["prog"]))
        assert np.array_equal(y1, y2)
        rows["pool"].append(X1); rows["uni"].append(X2); ys.append(y1); g.append(np.full(len(y1), j))
    np.savez_compressed(f"{CACHE}/traces29_{voc}_{seed}_L{L}_{part}of{of}.npz", Xp=np.concatenate(rows["pool"]), Xu=np.concatenate(rows["uni"]),
                        y=np.concatenate(ys), g=np.concatenate(g))
    log(f"traces29 {voc} {seed} {L} lines {part}/{of}: {sum(len(y) for y in ys):,} rows, {int(sum(y.sum() for y in ys)):,} positive")


def _load_traces(voc, seed):
    fs = sorted(glob.glob(f"{CACHE}/traces28_{voc}_{seed}_*of*.npz"))
    if voc == "bv":
        extra = sorted(glob.glob(f"{CACHE}/traces29_{voc}_{seed}_L5_*of*.npz"))
        assert extra, (voc, seed)
        fs += extra
    Z = [np.load(f) for f in fs]
    return tuple(np.concatenate([z[k] for z in Z]) for k in ("Xp", "Xu", "y", "g"))


def _fit(X, y, seed, rounds):
    import lightgbm as lgb
    return lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=P["leaves"], max_depth=P["depth"], min_data_in_leaf=50, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed), lgb.Dataset(X, y), num_boost_round=rounds)


def _auc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


def select(voc, seed):
    """as study 28's select, for bit-vectors on 2- to 5-line traces"""
    assert voc == "bv"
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
    b.save_model(f"{CACHE}/scorer29_{voc}_{seed}_gen.txt")
    b = _fit(Xu[~va], y[~va], seed, P["n_trees"])
    out["auc_uni"] = _auc(y[va], b.predict(Xu[va]))
    b.save_model(f"{CACHE}/scorer29_{voc}_{seed}_uni.txt")
    out["seconds"] = time.time() - t0
    json.dump(out, open(f"{RES}/select29_{voc}_{seed}.json", "w"), indent=1)
    log(f"select29 {voc} {seed}: {len(sel)} of {npool} relations; held-out AUC: pool {out['auc_full_pool']:.3f}, gen {out['auc_gen']:.3f}, uni {out['auc_uni']:.3f}")


def gen_files(voc, seed):
    """(selection, gen scorer): study 28's for integer lists and strings, study 29's for bit-vectors"""
    s = "29" if voc == "bv" else "28"
    return f"{RES}/select{s}_{voc}_{seed}.json", f"{CACHE}/scorer{s}_{voc}_{seed}_gen.txt"


def pooled(seed):
    """Universal scorers: each vocabulary alone on the same rows it gives the pool (uni_m); all three with 64 trees
    (pool, as in study 28), with three times the trees (pool3), and with three times the trees and the vocabulary as
    a feature (pool3_id); each left-out vocabulary, with three times the trees (loo3). Each vocabulary gives the same
    number of rows (the smallest), chosen as in study 28."""
    D = {v: _load_traces(v, seed) for v in VOCS}
    m = min(len(D[v][2]) for v in VOCS)
    rng = np.random.default_rng(seed)
    take = {v: np.sort(rng.choice(len(D[v][2]), m, replace=False)) for v in VOCS}
    out = {"seed": seed, "rows_per_vocabulary": int(m), "rows": {v: int(len(D[v][2])) for v in VOCS}}

    def part(members, with_id):
        X = np.concatenate([D[v][1][take[v]] for v in members])
        if with_id:
            X = np.hstack([X, np.concatenate([np.full((m, 1), VOCS.index(v), np.float32) for v in members])])
        y = np.concatenate([D[v][2][take[v]] for v in members])
        g = np.concatenate([D[v][3][take[v]] for v in members])
        return X, y, (g % 10) == 0

    def held(v, with_id):
        va = (D[v][3] % 10) == 0
        X = D[v][1][va]
        if with_id:
            X = np.hstack([X, np.full((len(X), 1), VOCS.index(v), np.float32)])
        return X, D[v][2][va]

    specs = [(f"unim_{v}", (v,), False, P["n_trees"]) for v in VOCS]
    specs += [("pool", VOCS, False, P["n_trees"]), ("pool3", VOCS, False, P["pool_trees"]), ("pool3id", VOCS, True, P["pool_trees"])]
    specs += [(f"loo3_{v}", tuple(w for w in VOCS if w != v), False, P["pool_trees"]) for v in VOCS]
    for name, members, with_id, rounds in specs:
        t0 = time.time()
        X, y, va = part(members, with_id)
        b = _fit(X[~va], y[~va], seed, rounds)
        b.save_model(f"{CACHE}/scorer29_{name}_{seed}.txt")
        out[name] = {}
        for v in VOCS:                      # held-out AUC on each vocabulary's own held-out rows (loo3: the left-out one is unseen)
            Xh, yh = held(v, with_id)
            out[name][v] = _auc(yh, b.predict(Xh))
        out[name]["seconds"] = round(time.time() - t0)
        log(f"pooled29 {seed} {name}: {out[name]}")
    json.dump(out, open(f"{RES}/pooled29_{seed}.json", "w"), indent=1)


# ------------------------------------------------------------------------------------------------- baselines
def static(voc, seed):
    """how often each function occurs in the training programs"""
    V = V_(voc)
    n = [0] * len(V.FUNCS)
    for t in train_tasks(voc, seed):
        for f, _ in t["prog"]:
            n[f] += 1
    json.dump({"vocabulary": voc, "seed": seed, "counts": n, "names": [x[0] for x in V.FUNCS]}, open(f"{RES}/static29_{voc}_{seed}.json", "w"), indent=1)
    log(f"static29 {voc} {seed}: counts {n}")


def costs_from(p, lam, k, V):
    """cost 1 + round(lam * log2(p_max / p_f)) (at most cost_cap); order: most likely first, ties in the k-th order"""
    pm = max(p)
    cost = [min(P["cost_cap"], 1 + int(round(lam * math.log2(pm / max(q, 1e-9))))) for q in p]
    pos = {f: i for i, f in enumerate(vocab.order(V, k))}
    return cost, sorted(range(len(p)), key=lambda f: (-p[f], pos[f]))


def static_costs(voc, seed, k, lam=None):
    V = V_(voc)
    n = json.load(open(f"{RES}/static29_{voc}_{seed}.json"))["counts"]
    tot = sum(n)
    p = [(c + 1) / (tot + len(n)) for c in n]
    return costs_from(p, P["lam_static"] if lam is None else lam, k, V)


def t0_features(E, V, task):
    """before the search, from the examples alone: the input count, output type and input types, then the 69
    universal features of each input (as if it were a value of the search; -9 for a missing input)"""
    sig = task["sig"]
    head = [len(sig), float(task["out_type"] == "L")] + [(0.0 if sig[j] == "L" else 1.0) if j < len(sig) else -1.0 for j in range(2)]
    parts = [np.array(head, np.float32)]
    for j in range(2):
        if j < len(sig):
            parts.append(E.rel([ins[j] for ins in task["ins"]], sig[j], task)[1])
        else:
            parts.append(np.full(E.nuni, -9.0, np.float32))
    x = np.concatenate(parts)
    nf = len(V.FUNCS)
    return np.hstack([np.repeat(x[None], nf, 0), np.arange(nf, dtype=np.float32)[:, None]])


def t0(voc, seed):
    """one model over (task, function) rows: is the function in the task's program?"""
    V = V_(voc)
    E = xe.Engine(V)
    X, y, g = [], [], []
    t_start = time.time()
    for j, t in enumerate(train_tasks(voc, seed)):
        X.append(t0_features(E, V, t))
        have = {f for f, _ in t["prog"]}
        y.append(np.array([f in have for f in range(len(V.FUNCS))], np.int8))
        g.append(np.full(len(V.FUNCS), j))
    X, y, g = np.concatenate(X), np.concatenate(y), np.concatenate(g)
    va = (g % 10) == 0
    b = _fit(X[~va], y[~va], seed, P["t0_trees"])
    b.save_model(f"{CACHE}/t0model29_{voc}_{seed}.txt")
    out = {"vocabulary": voc, "seed": seed, "rows": int(len(y)), "auc": _auc(y[va], b.predict(X[va])), "seconds": round(time.time() - t_start)}
    json.dump(out, open(f"{RES}/t0model29_{voc}_{seed}.json", "w"), indent=1)
    log(f"t0model29 {voc} {seed}: {out}")


# ------------------------------------------------------------------------------------------------- runs
class Arms:
    """the scorers and costs of one vocabulary and training seed, parsed once"""

    def __init__(self, E, voc, seed):
        self.E, self.voc, self.seed, self.V = E, voc, seed, V_(voc)
        self.models, self.t0m = {}, None

    def _booster(self, path):
        import lightgbm as lgb
        return lgb.Booster(model_file=path)

    def scorer(self, arm):
        E, voc, seed = self.E, self.voc, self.seed
        base = "gen" if arm in ("gen", "gen_static", "alt") else arm
        if base not in self.models:
            if base == "gen":
                sf, mf = gen_files(voc, seed)
                self.models[base] = (E.prepare_model(self._booster(mf)), ("gen", json.load(open(sf))["selected"]))
            else:
                name = {"uni_m": f"unim_{voc}", "pool": "pool", "pool3": "pool3", "pool3_id": "pool3id", "loo3": f"loo3_{voc}"}[base]
                fixed = {E.nuni: float(VOCS.index(voc))} if base == "pool3_id" else None
                self.models[base] = (E.prepare_model(self._booster(f"{CACHE}/scorer29_{name}_{seed}.txt"), fixed), ("uni", None))
        args, (mode, sel) = self.models[base]
        E.load_model(args)
        if mode == "gen":
            E.set_mode("gen", fn=True, sel=sel)
        else:
            E.set_mode("uni")

    def t0_costs(self, task, k, lam=None):
        """per-task costs and order; returns them with the CPU seconds they took (charged to the search)"""
        c0 = time.process_time()
        if self.t0m is None:
            self.t0m = self._booster(f"{CACHE}/t0model29_{self.voc}_{self.seed}.txt")
            self.t0m.predict(t0_features(self.E, self.V, task))       # the first call sets LightGBM up; not charged
            c0 = time.process_time()
        p = self.t0m.predict(t0_features(self.E, self.V, task))
        cost, order = costs_from(list(p), P["lam_t0"] if lam is None else lam, k, self.V)
        return cost, order, time.process_time() - c0


def run(voc, tag, k, part, of, arms=",".join(PRIMARY), cells=None, t_max=None, sub="", n_first=None, lam_static=None, lam_t0=None):
    V = V_(voc)
    E = xe.Engine(V)
    E.set_lazy(True)
    ts = load_tasks(voc, tag)
    seed = seeds_for(tag)[k - 1]
    pm = vocab.order(V, k)
    t_max = P["t_max"] if t_max is None else float(t_max)
    if lam_static is not None:
        P["lam_static"] = float(lam_static)
    if lam_t0 is not None:
        P["lam_t0"] = float(lam_t0)
    cells = [int(c) for c in cells.split(",")] if cells else None
    n_first = int(n_first) if n_first else None
    A = Arms(E, voc, seed)
    arms = arms.split(",")
    f = f"{RES}/results29_{voc}_{tag}{'_' + sub if sub else ''}_{k}_{part}of{of}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"vocabulary": voc, "tag": tag, "order": k, "seed": seed, "settings": dict(P), "t_max": t_max,
                                                       "idx": [], "arms": {a: [] for a in arms}}
    done = set(res["idx"])
    for i in range(part, len(ts), of):
        t = ts[i]
        L = len(t["prog"])
        if i in done or (cells and L not in cells) or (n_first and t["index"] >= n_first):
            continue
        fr = fresh(V, t, i)
        for arm in arms:
            base, _, lam = arm.partition("@")             # 'static@0.5' etc.: another lambda (development only)
            lam = float(lam) if lam else None
            cost, perm, pre = None, pm, 0.0
            model = base not in ("plain", "static", "t0")
            E.set_alt(base == "alt")
            if model:
                A.scorer(base)
            if base in ("static", "gen_static"):
                cost, perm = static_costs(voc, seed, k, lam)
            elif base == "t0":
                cost, perm, pre = A.t0_costs(t, k, lam)
            r = E.search(t, cost=cost, model=model, wpen=P["wpen"], zref=P["zref"], pmax=P["pmax"], maxl=L, time_limit=max(1e-3, t_max - pre), perm=perm)
            tot = pre + r["cpu"]
            row = {"order": k, "exec_fit": r["exec_fit"], "cpu": tot if r["prog"] else None, "cpu_end": tot, "pre": pre, "exec": r["exec"], "lines": r["lines"],
                   "scored": r["scored"], "ran_out": r["ran_out"], "cheaper_dropped": r["cheaper_dropped"], "right": None}
            if r["prog"] is not None:
                assert vocab.check(V, t, r["prog"]) and len(r["prog"]) == r["lines"], (voc, i, arm)
                row["right"] = vocab.right_on(V, t, r["prog"], fr)
            res["arms"][arm].append(row)
        E.set_alt(False)
        res["idx"].append(i)
        if len(res["idx"]) % 10 == 0:
            json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"run29 {voc} {tag} order {k} {part}/{of} done: {len(res['idx'])} tasks, arms {arms}")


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
    elif cmd == "traces5":
        p, o = a[2].split("/")
        traces5(a[0], int(a[1]), int(p), int(o))
    elif cmd == "select":
        select(a[0], int(a[1]))
    elif cmd == "static":
        static(a[0], int(a[1]))
    elif cmd == "t0":
        t0(a[0], int(a[1]))
    elif cmd == "pooled":
        pooled(int(a[0]))
    elif cmd == "run":
        p, o = a[3].split("/")
        run(a[0], a[1], int(a[2]), int(p), int(o), **kv(a[4:]))
