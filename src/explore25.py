"""Before study 25 (30 November 2026): two development checks asked for by the outside reviews of study 24.
Development seed only (100); no task of the benchmark is searched or used here.

A. A second round of traces. The state model of study 24 (matched condition) learned from traces of the search
   with the guide alone. Round 2 collects traces on new tasks with that state model switched on, so the off-path
   states it learns from are the ones the guided search actually meets. Compared on the same development tasks:
     r1    study 24's matched model for seed 100 (pseudo-seed 4100): 3,000 trace tasks, guide alone
     r2    3,000 new trace tasks, traces collected with r1 on                                  (pseudo-seed 5100)
     r12   rows of r1 and r2 together                                                           (pseudo-seed 5300)
     r1x2  rows of r1 and of 3,000 more trace tasks under the guide alone: the same number of
           trace tasks as r12, no state model in the traces (the compute-matched control)       (pseudo-seed 5400)
   Labels come from the generator's own programs, as in studies 20-24 (the reference program is free for a
   task the system made itself).

B. Choosing among programs that fit. The search goes on after the first fit and keeps up to k fitting programs
   (at most `extra` more candidates); the programs are run on made-up inputs of the task's format (the reference
   is NOT used to make them) and the largest group of programs that agree is chosen.

Development tasks (benchmark format, this project's generator, under the benchmark's interpreter):
   own   the 1,000 tasks of study 24's development (200 of each length 1-5)
   gen5  5-line tasks for which no program of at most 4 lines was found by two searches of 100,000 candidates
         each (guide alone, and guide with r1), with 4 lines allowed: as far as these searches see, the tasks
         need five lines, as the benchmark's 5-line tasks do.

  python3 explore25.py tasks                        new task sets and their guide (the guide of pseudo-seed 4100)
  python3 explore25.py filter <part>/<of>           the gen5 filter
  python3 explore25.py raw2 <part>/<of>             round-2 traces
  python3 run24.py s23 raw 5200 <part>/<of>         the extra guide-alone traces
  python3 explore25.py fit r2|r12|r1x2              (and r1b, r1c, r2b, r2c, r12b, r12c, r1x2b, r1x2c: the same rows
                                                    fitted with two more seeds of the boosted trees)
  python3 explore25.py eval <part>/<of> [arms=a+b] [only=gen5]   arms none, r1, r2, r12, r1x2 on gen5 and own
  python3 explore25.py select <part>/<of> [k=5] [extra=10000]
  python3 explore25.py report
"""
import collections
import glob
import json
import os
import pickle
import random
import sys
import time

import numpy as np

import deepcoder as DC
import distsearch as DS
import engine3 as E3
import genrel as G
import run20 as R
import run21 as R21
import run23 as S
import run24 as R24

CACHE, RES, log = R.CACHE, R.RES, R.log
SEED = 100
R1, R2, R12, R1X2, X1 = 4100, 5100, 5300, 5400, 5200
ARMS = {"none": None, "r1": R1, "r2": R2, "r12": R12, "r1x2": R1X2}
# the same rows fitted again with another seed of the boosted trees: how much do two fits of one model differ?
NOISE = {"r1b": (4101, [R1]), "r2b": (5101, [R2]), "r1c": (4102, [R1]), "r2c": (5102, [R2]),
         "r1x2b": (5401, [R1, X1]), "r1x2c": (5402, [R1, X1]), "r12b": (5301, [R1, R2]), "r12c": (5302, [R1, R2])}
N_CAND5 = 1500
F_TASKS = f"{CACHE}/explore25_tasks.pkl"


def _base():
    return 200000 + 1000 * SEED


def tasks():
    """Round-2 trace tasks (5100), extra guide-alone trace tasks (5200), gen5 candidates; the matched guide of
    seed 100 trained again (same training sets as run24.guide24) and checked against the stored one."""
    from nnps.domains import DeepCoderDomain
    R24.bench()
    t0 = time.time()
    b = _base()
    r2 = sum([R24.make_dataset(R.N_TRACE, b + 270 + L, (L,), "bench") for L in (2, 3, 4, 5)], [])
    x1 = sum([R24.make_dataset(R.N_TRACE, b + 280 + L, (L,), "bench") for L in (2, 3, 4, 5)], [])
    c5 = R24.make_dataset(N_CAND5, b + 295, (5,), "bench")
    dev = pickle.load(open(f"{CACHE}/tasks24_dev.pkl", "rb"))
    d = object.__new__(DeepCoderDomain)
    d.DC, d.seed = DC, SEED
    d.feat, d.nfeat, _ = DC.make_featurizer()
    d.train = sum([R24.make_dataset(6000, b + 250 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])
    d.val = sum([R24.make_dataset(400, b + 260 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])
    t1 = time.time()
    allt = dev + r2 + x1 + c5
    pl = d.line_trees(d._F(d.train), d._F(d.val), d._F(allt)).astype(np.float32)
    same = float(np.abs(pl[:len(dev)] - np.load(f"{CACHE}/guide24_dev_matched_100.npy")).max())
    log(f"guide again: largest difference from study 24's stored guide on the 1,000 development tasks {same:.2e}")
    assert same < 1e-5
    o = len(dev)
    for p, ts in ((R2, r2), (X1, x1)):
        pickle.dump({"trace": ts}, open(f"{CACHE}/tasks_{p}.pkl", "wb"))
        np.savez(f"{CACHE}/guides_{p}.npz", pl=pl[o:o + len(ts)], pn=np.zeros((len(ts), DC.NF), dtype=np.float32), where_trace=np.array((0, len(ts))))
        o += len(ts)
    pickle.dump({"own": dev, "own_pl": pl[:len(dev)], "cand5": c5, "cand5_pl": pl[o:o + len(c5)]}, open(F_TASKS, "wb"))
    log(f"tasks: {len(r2)} round-2 trace tasks, {len(x1)} extra trace tasks, {len(c5)} 5-line candidates; tasks {t1-t0:.0f}s, guide {time.time()-t1:.0f}s")


def filter_(part, of, budget=100000):
    """Is there a program of at most 4 lines that fits? Two searches with 4 lines allowed."""
    R24.bench()
    z = pickle.load(open(F_TASKS, "rb"))
    ts, PL = z["cand5"], z["cand5_pl"].astype(np.float64)
    m = S.load_model(R1, "hand+pairs")
    DC.MAXT = 4
    out = []
    t0 = time.process_time()
    for i in range(part, len(ts), of):
        t, short = ts[i], None
        for model in (None, m):
            r = E3.search(t, PL[i][:4], budget, model=model, live=True, commute=True, root_pen=S.ROOT_PEN if model is not None else 0.0)
            if r["prog"] is not None:
                short = [[DC.NAMES[f], list(a)] for f, a in r["prog"]]
                break
        out.append((i, short))
        if len(out) % 100 == 0:
            log(f"filter {part}/{of}: {len(out)} tasks, {sum(s is None for _, s in out)} need five lines, {time.process_time()-t0:.0f}s CPU")
    json.dump(out, open(f"{RES}/explore25_filter_{part}of{of}.json", "w"))
    log(f"filter {part}/{of} done: {len(out)} tasks, {sum(s is None for _, s in out)} need five lines")


def gen5():
    z = pickle.load(open(F_TASKS, "rb"))
    keep = sorted(i for f in glob.glob(f"{RES}/explore25_filter_*of*.json") for i, s in json.load(open(f)) if s is None)
    return [z["cand5"][i] for i in keep], z["cand5_pl"][keep].astype(np.float64), keep


def raw2(part, of):
    """Traces with the round-1 state model on (as run23.raw otherwise)."""
    R24.bench()
    ts, PL = R.tasks_of(R2)["trace"], R.guides_of(R2, "trace", "lines")
    m = S.load_model(R1, "hand+pairs")
    idx = [i for i in range(len(ts)) if i % of == part]
    t0 = time.process_time()
    out = DS.collect([ts[i] for i in idx], [PL[i] for i in idx], 10000, np.random.default_rng(1000 * R2 + part), n_neg=100, raw=True,
                     rel=G.PairRel(DS.Target), engine=E3.search, live=True, commute=True, model=m, root_pen=S.ROOT_PEN)
    out["task"] = np.array(idx)[out["task"]]
    out["values"] = {i: v for i, v in zip(idx, out["values"])}
    pickle.dump(out, open(f"{CACHE}/raw_{R2}_{part}of{of}.pkl", "wb"))
    log(f"round-2 traces part {part}/{of}: {len(idx)} tasks, {len(out['y']):,} rows, {int(out['y'].sum()):,} on-path, solved {out['solved'].mean():.3f}, {time.process_time()-t0:.0f}s CPU")


def fit(name):
    if name in NOISE:
        ARMS[name], parts = NOISE[name]
    else:
        parts = {"r2": [R2], "r12": [R1, R2], "r1x2": [R1, X1]}[name]
    P = [R21.load_raw(p) for p in parts]
    X = np.concatenate([p["X"] for p in P])
    y = np.concatenate([p["y"] for p in P]).astype(int)
    g = np.concatenate([p["task"] + 100000 * j for j, p in enumerate(P)])
    t0 = time.time()
    flat, info, _ = DS.fit_state_model(X, y, g, seed=ARMS[name])
    info.update(features=int(X.shape[1]), fit_s=time.time() - t0, parts=parts)
    np.savez(f"{CACHE}/model23_{ARMS[name]}_hand+pairs.npz", **flat)
    json.dump(info, open(f"{CACHE}/model23_{ARMS[name]}_hand+pairs.json", "w"))
    log(f"model {name}: {info}")


def eval_(part, of, T=0.077, arms="", only=""):
    R24.bench()
    z = pickle.load(open(F_TASKS, "rb"))
    g5, g5pl, keep = gen5()
    sets = [("gen5", g5, g5pl), ("own", z["own"], z["own_pl"].astype(np.float64))]
    if only:
        sets = [x for x in sets if x[0] == only]
    use = {**ARMS, **{k: v[0] for k, v in NOISE.items()}}
    use = {k: use[k] for k in arms.split("+")} if arms else ARMS
    models = {k: (S.load_model(p, "hand+pairs") if p else None) for k, p in use.items()}
    f = f"{RES}/explore25_eval_{part}of{of}{'_' + arms.replace('+', '_') if arms else ''}.json"
    res = {"keep": keep, "rows": []}
    j = 0
    for name, ts, PL in sets:
        for i, t in enumerate(ts):
            j += 1
            if j % of != part:
                continue
            fresh = R24.fresh_inputs(t, 1000003 + 7 * i + (0 if name == "own" else 500000))
            row = {"set": name, "i": i, "len": len(t["prog"])}
            for k, m in models.items():
                r = S.run_new(t, PL[i], m, T)
                row[k] = {"cands": r["cands"], "cpu": r["cpu"], "len": len(r["prog"]) if r["prog"] else None,
                          "right": R24.right_on(t, r["prog"], fresh) if r["prog"] is not None else None}
            res["rows"].append(row)
            if len(res["rows"]) % 100 == 0:
                json.dump(res, open(f, "w"))
                log(f"eval {part}/{of}: {len(res['rows'])} tasks")
    json.dump(res, open(f, "w"))
    log(f"eval {part}/{of} done: {len(res['rows'])} tasks")


def made_up_inputs(task, seed, n=20):
    """Inputs of the task's format drawn without the reference program (benchmark format: lists of 0-5 elements,
    values from a range drawn per list, numbers 0-5)."""
    rng = random.Random(seed)
    return [R24.sample_inputs(rng, task["sig"], R24.SPECS["bench"]) for _ in range(n)]


def behaviour(task, prog, inputs):
    out = []
    for ins in inputs:
        env = DC.run(list(prog), task["sig"], ins)
        out.append(None if env is None else repr(env[-1]))
    return tuple(out)


def select(part, of, k=5, extra=10000, model="r1"):
    R24.bench()
    z = pickle.load(open(F_TASKS, "rb"))
    g5, g5pl, _ = gen5()
    own = [(i, t) for i, t in enumerate(z["own"]) if len(t["prog"]) >= 4]
    sets = [("gen5", list(enumerate(g5)), g5pl), ("own45", own, z["own_pl"].astype(np.float64))]
    m = S.load_model(ARMS[model], "hand+pairs")
    rows, j = [], 0
    for name, items, PL in sets:
        for i, t in items:
            j += 1
            if j % of != part:
                continue
            fits = []
            r = E3.search(t, PL[i], 10000, model=m, live=True, commute=True, root_pen=S.ROOT_PEN, fits=fits, k=int(k), extra=int(extra))
            if r["prog"] is None or r["cands"] > 10000:
                rows.append({"set": name, "i": i, "fits": []})
                continue
            fresh = R24.fresh_inputs(t, 1000003 + 7 * i + (0 if name == "own45" else 500000))
            mu = made_up_inputs(t, 77777 + 13 * i)
            fl = []
            for p, n, cpu in fits:
                p2 = E3.strip_dead(t, p) if E3.dead_lines(t, p) else p
                named = [[DC.NAMES[f], list(a)] for f, a in p2]
                fl.append({"len": len(p2), "n": n, "right": R24.right_on(t, named, fresh), "beh": behaviour(t, p2, mu)})
            rows.append({"set": name, "i": i, "fits": fl})
    json.dump({"k": k, "extra": extra, "model": model, "rows": rows}, open(f"{RES}/explore25_select_{model}_k{k}_{part}of{of}.json", "w"))
    log(f"select {part}/{of} done: {len(rows)} tasks")


def choose(fl, rule):
    """Index of the chosen program among the fits (in the order found)."""
    if rule == "first":
        return 0
    if rule == "shortest":
        return min(range(len(fl)), key=lambda j: (fl[j]["len"], j))
    beh = [f["beh"] for f in fl]
    live = [e for e in range(len(beh[0])) if any(b[e] is not None for b in beh)]        # inputs on which some program runs
    key = [tuple(b[e] for e in live) for b in beh]
    cnt = collections.Counter(key)
    if rule == "agree":
        return min(range(len(fl)), key=lambda j: (-cnt[key[j]], j))
    if rule == "agree_shortest":
        return min(range(len(fl)), key=lambda j: (fl[j]["len"], -cnt[key[j]], j))
    raise ValueError(rule)


def report():
    out = {}
    ev = [json.load(open(f)) for f in sorted(glob.glob(f"{RES}/explore25_eval_*of*.json"))]
    if ev:
        rows = sum([e["rows"] for e in ev], [])
        groups = {"gen5": lambda r: r["set"] == "gen5", "own 4-5": lambda r: r["set"] == "own" and r["len"] >= 4, "own all": lambda r: r["set"] == "own"}
        tab = {}
        for gname, cond in groups.items():
            rs = [r for r in rows if cond(r)]
            tab[gname] = {"tasks": len(rs)}
            for k in ARMS:
                fit_ = np.mean([r[k]["cands"] is not None and r[k]["cands"] <= 10000 for r in rs])
                right = np.mean([bool(r[k]["right"]) and r[k]["cands"] <= 10000 for r in rs])
                right_t = np.mean([bool(r[k]["right"]) and r[k]["cpu"] is not None and r[k]["cpu"] <= 0.077 for r in rs])
                tab[gname][k] = {"fits": round(100 * fit_, 1), "right": round(100 * right, 1), "right_equal_cpu": round(100 * right_t, 1)}
            # paired differences against r1 (bootstrap over tasks)
            rng = np.random.default_rng(0)
            base = np.array([bool(r["r1"]["right"]) and r["r1"]["cands"] <= 10000 for r in rs], dtype=float)
            for k in ("r2", "r12", "r1x2"):
                a = np.array([bool(r[k]["right"]) and r[k]["cands"] <= 10000 for r in rs], dtype=float)
                d = a - base
                bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
                tab[gname][f"{k} - r1"] = [round(100 * d.mean(), 1), round(100 * np.percentile(bs, 2.5), 1), round(100 * np.percentile(bs, 97.5), 1)]
        out["second round"] = tab
    for f in sorted(glob.glob(f"{CACHE}/model23_[45]?00_hand+pairs.json")):
        out.setdefault("models", {})[os.path.basename(f)] = json.load(open(f))
    for p in (R1, R2, X1):
        fs = sorted(glob.glob(f"{CACHE}/raw_{p}_*of*.pkl"))
        if fs:
            P = [pickle.load(open(x, "rb")) for x in fs]
            y, dep = np.concatenate([q["y"] for q in P]), np.concatenate([q["depth"] for q in P])
            out.setdefault("trace rows by depth (on-path, off-path)", {})[str(p)] = {int(d): [int(((dep == d) & (y == 1)).sum()), int(((dep == d) & (y == 0)).sum())] for d in sorted(set(dep.tolist()))}
            out.setdefault("trace tasks solved", {})[str(p)] = float(np.mean(np.concatenate([q["solved"] for q in P])))
    sel = collections.defaultdict(list)
    for f in sorted(glob.glob(f"{RES}/explore25_select_*_*of*.json")):
        z = json.load(open(f))
        sel[(z["model"], z["k"], z["extra"])] += z["rows"]
    for (model, k, extra), rows in sel.items():
        tab = {}
        for sname in ("gen5", "own45"):
            rs = [r for r in rows if r["set"] == sname]
            fitted = [r for r in rs if r["fits"]]
            t = {"tasks": len(rs), "with a fit": len(fitted), "fits per task": round(float(np.mean([len(r["fits"]) for r in fitted])), 2) if fitted else None}
            for rule in ("first", "shortest", "agree", "agree_shortest"):
                t[rule] = round(100 * sum(r["fits"][choose(r["fits"], rule)]["right"] for r in fitted) / max(len(rs), 1), 1)
            t["any of the fits (upper bound)"] = round(100 * sum(any(f["right"] for f in r["fits"]) for r in fitted) / max(len(rs), 1), 1)
            # paired: agree - first
            d = np.array([float(r["fits"][choose(r["fits"], "agree")]["right"]) - float(r["fits"][0]["right"]) for r in fitted] + [0.0] * (len(rs) - len(fitted)))
            rng = np.random.default_rng(1)
            bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
            t["agree - first"] = [round(100 * d.mean(), 1), round(100 * np.percentile(bs, 2.5), 1), round(100 * np.percentile(bs, 97.5), 1)]
            tab[sname] = t
        out[f"choosing among fits: model {model}, k {k}, extra {extra}"] = tab
    json.dump(out, open(f"{RES}/explore25_summary.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "tasks":
        tasks()
    elif cmd == "filter":
        p, o = a[0].split("/")
        filter_(int(p), int(o))
    elif cmd == "raw2":
        p, o = a[0].split("/")
        raw2(int(p), int(o))
    elif cmd == "fit":
        fit(a[0])
    elif cmd == "eval":
        p, o = a[0].split("/")
        eval_(int(p), int(o), **R.kv(a[1:]))
    elif cmd == "select":
        p, o = a[0].split("/")
        select(int(p), int(o), **R.kv(a[1:]))
    elif cmd == "report":
        report()
