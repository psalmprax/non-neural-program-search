"""Study 25: a plain enumerator against the learned search, on tasks that need four or five lines.

Arms (docs/prereg_study25.md):
  bu      bottom-up search in C, no learning (oe.c, mode A): each value kept once, levels by number of lines
  exact   exhaustive search in C, no learning (oe.c, mode B): every program of 1, 2, ... lines, states kept once
  none    study 24's matched system, guide alone (engine3, Python)
  pairs   study 24's matched system, guide and state model with pair relations
The C arms run with three fixed orders of the 38 functions; the learned arms with study 24's three training
seeds (18, 19, 20).

Tasks: this project's generator in the benchmark's format, under the benchmark's interpreter, certified with the
exact search: a "4-line task" has no program of at most 3 lines that fits its examples, a "5-line task" none of
at most 4. Two kinds: "bench" (the generator of study 24) and "habits" (inputs may go unread, and an output may
equal an input in one or two of the three examples, as in the benchmark).

  python3 run25.py tasks <tag> <seed> <n per cell>        make and certify the tasks (tag dev | test)
  python3 run25.py guide <tag> <training seed>            the matched guide of study 24 for these tasks, and its
                                                          time per task
  python3 run25.py learned <tag> <training seed> <part>/<of>
  python3 run25.py oe <tag> <order> <part>/<of>           order 1, 2, 3: a fixed shuffle of the 38 functions
  python3 run25.py ambiguity <tag> <part>/<of>            mode C on the tasks
  python3 run25.py exedec <order> <part>/<of>             descriptive only: the C arms on the benchmark's 6,000 tasks
"""
import json
import os
import pickle
import random
import sys
import time

import numpy as np

import deepcoder as DC
import engine3 as E3
import oe
import run20 as R
import run23 as S
import run24 as R24

CACHE, RES, log = R.CACHE, R.RES, R.log
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study25.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
LEARNED_BUDGET = 100000
OE_TIME = 1.0
SPLITS = ("bench", "habits")
LENGTHS = (4, 5)


def order(k):
    """The k-th fixed order of the 38 functions (k = 0: the language's own order)."""
    p = list(range(DC.NF))
    if k:
        random.Random(25000 + k).shuffle(p)
    return p


# ------------------------------------------------------------------------------------------------- tasks
def make_task(rng, L, habits, sp=R24.SPECS["bench"]):
    """run24.make_task for one length; with habits=True an input may go unread and an output may equal an input
    in at most two of the examples. A computed line is never dead in either kind."""
    for _ in range(10 ** 6):
        sig = rng.choices([s for s, _ in DC.SIGS], [w for _, w in DC.SIGS])[0]
        types, prog = list(sig), []
        for _ in range(L):
            f = rng.randrange(DC.NF)
            ch = DC.arg_choices(types, f)
            if not ch:
                break
            prog.append((f, rng.choice(ch)))
            types.append(DC.FUNCS[f][2])
        if len(prog) < L:
            continue
        used = {a for _, args in prog for a in args}
        first = len(sig) if habits else 0
        if any(i not in used for i in range(first, len(types) - 1)):
            continue
        if habits and not any(i in used for i in range(len(sig))):
            continue
        exs = []
        for _ in range(sp["n_ex"]):
            ins = R24.sample_inputs(rng, sig, sp)
            env = DC.run(prog, sig, ins)
            if env is None:
                break
            exs.append((ins, env[-1]))
        if len(exs) < sp["n_ex"]:
            continue
        outs = [o for _, o in exs]
        eq = sum(any(o == x for x in ins) for ins, o in exs)
        if len({repr(o) for o in outs}) < 2 or (eq > 0 and not habits) or eq == len(exs):
            continue
        if types[-1] == DC.L_ and sum(len(o) for o in outs) < sp["min_out"]:
            continue
        return {"sig": list(sig), "prog": prog, "ins": [e[0] for e in exs], "outs": outs, "out_type": types[-1]}
    raise RuntimeError("no task")


def certified(t, L):
    """No program of at most L - 1 lines fits (exact search, no time limit)."""
    r = oe.exact(t, L - 1)
    assert not r["stopped"]
    return r["prog"] is None


def tasks(tag, seed, n):
    R24.bench()
    oe.setup()
    f = f"{CACHE}/tasks25_{tag}.pkl"
    assert not os.path.exists(f), f
    base = 200000 + 1000 * seed
    out, info = [], {}
    t0 = time.time()
    for si, split in enumerate(SPLITS):
        for L in LENGTHS:
            rng = random.Random(base + 500 + 10 * si + L)
            kept = tried = 0
            while kept < n:
                t = make_task(rng, L, split == "habits")
                tried += 1
                if certified(t, L):
                    out.append(dict(t, split=split, index=kept))
                    kept += 1
            info[f"{split} {L}"] = {"made": tried, "kept": kept}
            log(f"tasks {tag} {split} {L} lines: {kept} kept of {tried} made")
    pickle.dump(out, open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    json.dump({"seed": seed, "n": n, "cells": info, "seconds": time.time() - t0}, open(f"{RES}/tasks25_{tag}.json", "w"), indent=1)


def load_tasks(tag):
    return pickle.load(open(f"{CACHE}/tasks25_{tag}.pkl", "rb"))


def fresh(t, i):
    return R24.fresh_inputs(t, 2500003 + 7 * i)


# ------------------------------------------------------------------------------------------------- the guide
def guide(tag, seed, n_per_len=6000, n_val=400, n_time=100):
    """Study 24's matched guide of a training seed (same training sets as run24.guide24), for the tasks of a tag;
    and the CPU time it takes for one task on its own (features, then the 38 boosted-tree models on 5 lines)."""
    import lightgbm as lgb
    from nnps.domains import DeepCoderDomain
    R24.bench()
    ts = load_tasks(tag)
    d = object.__new__(DeepCoderDomain)
    d.DC, d.seed = DC, seed
    d.feat, d.nfeat, _ = DC.make_featurizer()
    base = 200000 + 1000 * seed
    d.train = sum([R24.make_dataset(n_per_len, base + 250 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])
    d.val = sum([R24.make_dataset(n_val, base + 260 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])
    Xtr, Xva, Xte = d._F(d.train), d._F(d.val), d._F(ts)

    def rows(tt, X):
        Rr, Yl = [], []
        for i, t in enumerate(tt):
            for k, (f, _) in enumerate(t["prog"]):
                Rr.append(np.append(X[i], k))
                y = np.zeros(DC.NF, dtype=np.float32); y[f] = 1
                Yl.append(y)
        return np.array(Rr, dtype=np.float32), np.array(Yl)
    # the same models as DeepCoderDomain.line_trees, kept so that one task can be timed on its own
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
    np.save(f"{CACHE}/guide25_{tag}_{seed}.npy", pl)
    # one task at a time: features of its examples, then every model on its 5 rows
    tm = []
    for t in ts[:n_time]:
        c0 = time.process_time()
        x = d._F([t])
        q = np.vstack([np.append(x[0], k) for k in range(DC.MAXT)]).astype(np.float32)
        for b, it in models:
            b.predict(q, num_iteration=it)
        tm.append(time.process_time() - c0)
    json.dump({"seed": seed, "tasks_timed": len(tm), "median_s": float(np.median(tm)), "mean_s": float(np.mean(tm))}, open(f"{RES}/guide25_{tag}_{seed}_time.json", "w"))
    log(f"guide {tag} {seed}: {len(ts)} tasks; one task on its own takes {np.median(tm)*1000:.1f} ms (median), {np.mean(tm)*1000:.1f} ms (mean)")


# ------------------------------------------------------------------------------------------------- runs
def _named(prog):
    return [[DC.NAMES[f], list(a)] for f, a in prog]


def learned(tag, seed, part, of):
    """Arms none and pairs: engine3 until it has tried 100,000 candidates and used OE_TIME CPU seconds (both); the
    first fit's candidates and CPU time are kept, so every smaller budget can be read off."""
    R24.bench()
    ts = load_tasks(tag)
    PL = np.load(f"{CACHE}/guide25_{tag}_{seed}.npy").astype(np.float64)
    models = {"none": None, "pairs": S.load_model(seed + R24.BM, "hand+pairs")}
    f = f"{RES}/results25_{tag}_learned_{seed}_{part}of{of}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"tag": tag, "seed": seed, "idx": [], "arms": {k: [] for k in models}}
    done = set(res["idx"])
    for i in range(part, len(ts), of):
        if i in done:
            continue
        t, fr = ts[i], fresh(ts[i], i)
        for k, m in models.items():
            r = E3.search(t, PL[i], LEARNED_BUDGET, time_limit=OE_TIME, model=m, live=True, commute=True, root_pen=S.ROOT_PEN if m is not None else 0.0)
            row = {"cands": r["cands"], "cpu": r["cpu"], "n": r["n"], "cpu_end": r["cpu_end"], "lines": None, "right": None}
            if r["prog"] is not None:
                assert DC.check(t, list(r["prog"]))
                p = E3.strip_dead(t, r["prog"]) if E3.dead_lines(t, r["prog"]) else r["prog"]
                row["lines"], row["right"] = len(p), R24.right_on(t, _named(p), fr)
            res["arms"][k].append(row)
        res["idx"].append(i)
        if len(res["idx"]) % 20 == 0:
            json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
            log(f"learned {tag} {seed} {part}/{of}: {len(res['idx'])} tasks")
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"learned {tag} {seed} {part}/{of} done: {len(res['idx'])} tasks")


def oe_runs(tag, k, part, of):
    """Arms bu and exact with one order of the functions, each up to OE_TIME CPU seconds."""
    R24.bench()
    oe.setup()
    ts = load_tasks(tag)
    pm = order(k)
    f = f"{RES}/results25_{tag}_oe_{k}_{part}of{of}.json"
    res = {"tag": tag, "order": k, "perm": pm, "idx": [], "arms": {"bu": [], "exact": []}}
    for i in range(part, len(ts), of):
        t, fr = ts[i], fresh(ts[i], i)
        for arm in ("bu", "exact"):
            r = oe.bottomup(t, 5, time_limit=OE_TIME, perm=pm) if arm == "bu" else oe.exact(t, 5, time_limit=OE_TIME, perm=pm)
            row = {"exec_fit": r["exec_fit"], "cpu": r["cpu"] if r["prog"] else None, "exec": r["exec"], "cpu_end": r["cpu"], "lines": r["lines"], "right": None}
            if r["prog"] is not None:
                assert DC.check(t, r["prog"]) and len(r["prog"]) == r["lines"]
                row["right"] = R24.right_on(t, _named(r["prog"]), fr)
            res["arms"][arm].append(row)
        res["idx"].append(i)
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"oe {tag} order {k} {part}/{of} done: {len(res['idx'])} tasks")


def ambiguity(tag, part, of, cap=30.0, n=0, n5=50):
    """Mode C: how many different programs of the shortest length fit the three examples, counted by their values on
    the 20 fresh inputs (exact up to the time cap); and whether the reference program's values are among them.
    Registered: every 4-line task, the first n5 of each 5-line cell, cap 30 s (n: the first n of every cell)."""
    R24.bench()
    oe.setup()
    ts = load_tasks(tag)
    out = []
    for i in range(part, len(ts), of):
        t = ts[i]
        if (n and t["index"] >= n) or (len(t["prog"]) == 5 and t["index"] >= n5):
            continue
        L = len(t["prog"])
        r = oe.exact(t, L, fresh=fresh(t, i), count=True, time_limit=cap)
        out.append({"i": i, "split": t["split"], "len": L, "lines": r["lines"], "distinct": r["distinct"], "ref_seen": r["ref_seen"],
                    "finished": not r["stopped"], "cpu": r["cpu"], "exec": r["exec"]})
    json.dump(out, open(f"{RES}/results25_{tag}_ambiguity_{part}of{of}.json", "w"))
    log(f"ambiguity {tag} {part}/{of}: {len(out)} tasks, {sum(o['finished'] for o in out)} finished")


def exedec(k, part, of):
    """Descriptive: both C arms on the benchmark's 6,000 tasks (study 24 searched them all), with study 24's fresh
    inputs; and the exact search's length against the reference program's (it may never be longer)."""
    R24.bench()
    oe.setup()
    ts = pickle.load(open(f"{CACHE}/tasks24_test.pkl", "rb"))
    pm = order(k)
    res = []
    for i in range(part, len(ts), of):
        t = ts[i]
        if t["split"] == "OWN":
            continue
        fr = R24.fresh_inputs(t, 1000003 + i)
        row = {"i": i, "split": t["split"], "len": len(t["prog"])}
        for arm in ("bu", "exact"):
            r = oe.bottomup(t, 5, time_limit=OE_TIME, perm=pm) if arm == "bu" else oe.exact(t, 5, time_limit=OE_TIME, perm=pm)
            row[arm] = {"lines": r["lines"], "exec_fit": r["exec_fit"], "cpu": r["cpu"] if r["prog"] else None,
                        "right": R24.right_on(t, _named(r["prog"]), fr) if r["prog"] else None}
            if r["prog"] is not None:
                assert DC.check(t, r["prog"])
        res.append(row)
    json.dump(res, open(f"{RES}/results25_exedec_{k}_{part}of{of}.json", "w"))
    log(f"exedec order {k} {part}/{of}: {len(res)} tasks")


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "tasks":
        tasks(a[0], int(a[1]), int(a[2]))
    elif cmd == "guide":
        guide(a[0], int(a[1]))
    elif cmd == "learned":
        p, o = a[2].split("/")
        learned(a[0], int(a[1]), int(p), int(o))
    elif cmd == "oe":
        p, o = a[2].split("/")
        oe_runs(a[0], int(a[1]), int(p), int(o))
    elif cmd == "ambiguity":
        p, o = a[1].split("/")
        ambiguity(a[0], int(p), int(o), **R.kv(a[2:]))
    elif cmd == "exedec":
        p, o = a[1].split("/")
        exedec(int(a[0]), int(p), int(o))
