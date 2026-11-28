"""Study 20: a state model ("distance, not direction") inside the search of the DeepCoder-style language.

The guides of studies 11-16 order candidate lines by which function is likely at which line; the search never
looks at what a line produced, beyond dropping duplicates. Here a second model reads the state a line produced
next to the target and the search adds its cost to the state's children (distsearch.py). One candidate is still
one executed line.

Task sets of a seed (base = 200000 + 1000 * seed; +1 and +2 are the studies' training and validation sets):
  eval    150 tasks each of 3, 4 and 5 lines (base + 33, 34, 35)      development (seed 100) or test
  trace   750 tasks each of 2, 3, 4 and 5 lines (base + 42 .. 45)     the search's traces for the state model
  old     the studies' 300 tasks (base + 3), development seed only: the guides must reproduce study 16

Stages:
  python3 run20.py prep <seed>                               guides (lines, lines&nn) for the seed's task sets
  python3 run20.py traces <seed> <guide> <tag> <part>/<of> [key=value ...]   traces on the trace tasks
  python3 run20.py fit <seed> <guide> <tag> [variant]        state model from the traces
  python3 run20.py dev <seed> <name> [key=value ...]         one configuration on development tasks
  python3 run20.py regtraces <seed> <part>/<of>              the registered traces (docs/prereg_study20.json)
  python3 run20.py regfit <seed>                             the registered state models (all, short)
  python3 run20.py test <seed> <part>/<of> [tag=dev]         the registered arms on the seed's eval tasks
"""
import glob, json, os, pickle, sys, time
import numpy as np

import deepcoder as DC
import distsearch as DS

CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
DEV_SEED = 100
N_EVAL, N_TRACE = 150, 750
BUDGET = 10000


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def tasks_of(seed):
    f = f"{CACHE}/tasks_{seed}.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    base = 200000 + 1000 * seed
    sets = {"eval": sum([DC.make_dataset(N_EVAL, base + 30 + L, (L,)) for L in (3, 4, 5)], []),
            "trace": sum([DC.make_dataset(N_TRACE, base + 40 + L, (L,)) for L in (2, 3, 4, 5)], [])}
    if seed == DEV_SEED:
        sets["old"] = DC.make_dataset(300, base + 3, (3, 4, 5))
    os.makedirs(CACHE, exist_ok=True)
    pickle.dump(sets, open(f + ".tmp", "wb"))
    os.replace(f + ".tmp", f)
    return sets


def guides_of(seed, which, guide):
    """Probability per line and function, shape (tasks, lines, functions), for one task set of the seed."""
    z = np.load(f"{CACHE}/guides_{seed}.npz")
    sl = slice(*[int(x) for x in z["where_" + which]])
    pl, pn = z["pl"][sl].astype(np.float64), z["pn"][sl].astype(np.float64)
    if guide == "lines":
        return pl
    c6 = lambda p: np.clip(p, 1e-6, 1)
    return np.sqrt(c6(pl) * c6(pn)[:, None, :])                 # lines&nn, as in study 16


def prep(seed):
    from nnps import Config, Situation, plan
    from nnps.domains import DeepCoderDomain
    t0 = time.time()
    sets = tasks_of(seed)
    names = [k for k in ("old", "eval", "trace") if k in sets]
    allt, where, n = [], {}, 0
    for k in names:
        where[k] = (n, n + len(sets[k])); n += len(sets[k]); allt += sets[k]
    log(f"seed {seed}: tasks {dict((k, len(sets[k])) for k in names)} in {time.time()-t0:.0f}s")
    d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), seed, log=lambda m: None)
    Xtr, Ytr, Xva, Yva = d._F(d.train), d._Y(d.train), d._F(d.val), d._Y(d.val)
    Xall = d._F(allt)
    t1 = time.time()
    pl = d.line_trees(Xtr, Xva, Xall)
    t2 = time.time()
    d.test = allt
    pn = d.nn(Ytr, Yva)
    t3 = time.time()
    log(f"seed {seed}: features {t1-t0:.0f}s, line trees {t2-t1:.0f}s, network {t3-t2:.0f}s")
    np.savez(f"{CACHE}/guides_{seed}.npz", pl=pl.astype(np.float32), pn=pn.astype(np.float32), **{"where_" + k: np.array(v) for k, v in where.items()})
    if seed == DEV_SEED:                                        # the guides must give study 16's candidates on its 300 tasks
        from nnps.domains import search_lines
        old = json.load(open(f"{RES}/results16_scale_{seed}.json"))["results"]
        for g in ("lines", "lines&nn"):
            PL = guides_of(seed, "old", g)
            mine = [search_lines(t, PL[i], BUDGET)[0] for i, t in enumerate(sets["old"][:60])]
            log(f"  study-16 check, {g}: first 60 tasks {'IDENTICAL' if mine == old[g]['cands'][:60] else 'DIFFERENT'}")


def kv(args):
    out = {}
    for a in args:
        k, v = a.split("=")
        try:
            out[k] = int(v)
        except ValueError:
            try:
                out[k] = float(v)
            except ValueError:
                out[k] = v
    return out


def load_model(seed, guide, tag, variant="all", **cost):
    z = np.load(f"{CACHE}/model_{seed}_{guide}_{tag}_{variant}.npz")
    flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
    return DS.StateModel(flat, **cost)


def traces(seed, guide, tag, part, of, budget=2000, n_neg=30, lenient=0, model="", variant="all", w=1.0, form="lin", bias=0.0, clip=8.0, tasks="trace",
           dedup="pair", last_type=0):
    """Traces of the search on the trace tasks under `guide` (and, with model=<tag>, under that state model)."""
    sets = tasks_of(seed)
    ts, PL = sets[tasks], guides_of(seed, tasks, guide)
    idx = [i for i in range(len(ts)) if i % of == part]
    m = load_model(seed, guide, model, variant, w=w, form=form, bias=bias, clip=clip) if model else None
    t0 = time.process_time()
    R = DS.collect([ts[i] for i in idx], [PL[i] for i in idx], budget, np.random.default_rng(1000 * seed + part), n_neg=n_neg, lenient=bool(lenient), model=m,
                   dedup=dedup, last_type=bool(last_type))
    R["task"] = np.array(idx)[R["task"]]
    R["task_ids"] = np.array(idx)
    R["ref_len"] = np.array([len(ts[i]["prog"]) for i in idx])
    np.savez(f"{CACHE}/traces_{seed}_{guide}_{tag}_{part}of{of}.npz", **R)
    log(f"traces {seed} {guide} {tag} part {part}/{of}: {len(idx)} tasks, {len(R['y']):,} rows, {int(R['y'].sum()):,} on-path, "
        f"solved {R['solved'].mean():.3f}, {time.process_time()-t0:.0f}s CPU")


def load_traces(seed, guide, tags):
    P = []
    for tag in tags.split("+"):
        fs = sorted(glob.glob(f"{CACHE}/traces_{seed}_{guide}_{tag}_*of*.npz"))
        assert fs, f"no traces {seed} {guide} {tag}"
        for f in fs:
            z = np.load(f)
            rl = dict(zip(z["task_ids"].tolist(), z["ref_len"].tolist()))
            P.append({"X": z["X"], "y": z["y"], "task": z["task"], "depth": z["depth"], "src": z["src"], "ref_len": np.array([rl[t] for t in z["task"].tolist()])})
    return {k: np.concatenate([p[k] for p in P]) for k in P[0]}


def fit(seed, guide, tags, variant="all", out=None):
    """variant "all": every row; "short": only tasks of at most 3 lines and states of at most 2 lines."""
    R = load_traces(seed, guide, tags)
    keep = np.ones(len(R["y"]), bool) if variant == "all" else (R["ref_len"] <= 3) & (R["depth"] <= 2)
    flat, info, _ = DS.fit_state_model(R["X"][keep].astype(np.float64), R["y"][keep].astype(int), R["task"][keep], seed=seed)
    info.update(variant=variant, tasks=int(len(np.unique(R["task"][keep]))), by_depth={int(d): [int(np.sum(keep & (R["depth"] == d) & (R["y"] == 1))), int(np.sum(keep & (R["depth"] == d) & (R["y"] == 0)))] for d in range(1, 5)})
    out = out or tags
    np.savez(f"{CACHE}/model_{seed}_{guide}_{out}_{variant}.npz", **flat)
    json.dump(info, open(f"{CACHE}/model_{seed}_{guide}_{out}_{variant}.json", "w"))
    log(f"model {seed} {guide} {out} {variant}: {info}")


def run_arm(task, PL, model, time_limit, **engine):
    r = DS.search(task, PL, budget=BUDGET, time_limit=time_limit, model=model, **engine)
    if r["prog"] is not None:
        assert DC.check(task, list(r["prog"]))                 # re-execute every solution
        r["prog"] = [[DC.NAMES[f], list(a)] for f, a in r["prog"]]
    return r


def summary(res, ref_len, T=None):
    L = np.array(ref_len[:len(res)])
    c = np.array([r["cands"] if r["cands"] is not None else 10 ** 9 for r in res])
    s = {f"L{l}": float(np.mean(c[L == l] <= BUDGET)) for l in (3, 4, 5) if np.any(L == l)}
    s["L45"] = float(np.mean(c[L >= 4] <= BUDGET)) if np.any(L >= 4) else None
    s["all"], s["at1000"] = float(np.mean(c <= BUDGET)), float(np.mean(c <= 1000))
    s["us_per_cand"] = 1e6 * sum(r["cpu_end"] for r in res) / max(sum(r["n"] for r in res), 1)
    if any(r.get("hidden") for r in res):
        s["hidden_per_cand"] = sum(r["hidden"] for r in res) / max(sum(r["n"] for r in res), 1)
    if T is not None:
        t = np.array([r["cpu"] if r["cpu"] is not None else 1e9 for r in res])
        s["L45_time"], s["all_time"] = float(np.mean(t[L >= 4] <= T)), float(np.mean(t <= T))
    return s


def dev(seed, name, guide="lines&nn", model="", mguide="", variant="all", w=1.0, form="lin", bias=0.0, clip=8.0, lens="45", n=100, T=0.0, which="eval",
        dedup="pair", last_type=0, accumulate=0):
    """One configuration on development tasks: the first n tasks of each length in `lens` (budget 10,000)."""
    sets = tasks_of(seed)
    ts, PL = sets[which], guides_of(seed, which, guide)
    if which == "eval":
        idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens) and (i % N_EVAL) < n]
    else:
        idx = list(range(min(n, len(ts))))
    m = load_model(seed, mguide or guide, model, variant, w=w, form=form, bias=bias, clip=clip) if model else None
    res = [run_arm(ts[i], PL[i], m, T or None, dedup=dedup, last_type=bool(last_type), accumulate=bool(accumulate)) for i in idx]
    s = summary(res, [len(ts[i]["prog"]) for i in idx], T or None)
    cfg = dict(guide=guide, model=model, mguide=mguide, variant=variant, w=w, form=form, bias=bias, clip=clip, lens=str(lens), n=n, T=T, which=which,
               dedup=dedup, last_type=last_type, accumulate=accumulate)
    json.dump({"config": cfg, "idx": idx, "summary": s, "res": res}, open(f"{RES}/dev20_{seed}_{name}.json", "w"))
    log(f"dev {name:14s} " + " ".join(f"{k} {v:.3f}" if v is not None and k != "us_per_cand" else f"{k} {v:.0f}" if v is not None else "" for k, v in s.items()) + f"   {cfg}")


# ------------------------------------------------------------------------ the registered protocol (docs/prereg_study20.*)
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study20.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
N_FRESH = 20


def generalizes(task, prog, rng_seed):
    """Does a found program (list of [name, args]) give the reference program's output on N_FRESH fresh inputs?"""
    import random
    rng = random.Random(rng_seed)
    mine = [(DC.NAMES.index(f), tuple(a)) for f, a in prog]
    n = tries = 0
    while n < N_FRESH and tries < 50 * N_FRESH:
        tries += 1
        ins = DC.sample_inputs(rng, task["sig"])
        ref = DC.run(list(task["prog"]), task["sig"], ins)
        if ref is None:                                        # the reference program leaves the value range: not a valid input
            continue
        n += 1
        got = DC.run(mine, task["sig"], ins)
        if got is None or got[-1] != ref[-1]:
            return False
    return True


def registered_traces(seed, part, of):
    t = REG["trace"]
    traces(seed, t["guide"], t["tag"], part, of, budget=t["budget"], n_neg=t["n_neg"], dedup=t["dedup"], last_type=t["last_type"])


def registered_fit(seed):
    t = REG["trace"]
    for variant in ("all", "short"):
        fit(seed, t["guide"], t["tag"], variant)


def test(seed, part, of, which="eval", tag="test"):
    """Every registered arm on every task, arm after arm in one process, so that the CPU times of a task's arms are
    measured under the same conditions. Resumable; one result file per part."""
    sets = tasks_of(seed)
    ts = sets[which]
    idx = [i for i in range(len(ts)) if i % of == part]
    PLs = {g: guides_of(seed, which, g) for g in {a["guide"] for a in REG["arms"].values()}}
    models = {}
    for name, a in REG["arms"].items():
        models[name] = load_model(seed, REG["trace"]["guide"], REG["trace"]["tag"], a["variant"], **REG["cost"]) if a.get("variant") else None
    f = f"{RES}/results20_{tag}_{seed}_{part}of{of}.json"
    out = json.load(open(f)) if os.path.exists(f) else {"seed": seed, "idx": [], "ref_len": [], "T": REG["T"], "arms": {k: [] for k in REG["arms"]}}
    done = len(out["idx"])
    for j, i in enumerate(idx):
        if j < done:
            continue
        for name, a in REG["arms"].items():
            r = run_arm(ts[i], PLs[a["guide"]][i], models[name], REG["T"] or None, **a["engine"])
            r["gen"] = generalizes(ts[i], r["prog"], 7919 * seed + i) if r["prog"] is not None else None
            out["arms"][name].append(r)
        out["idx"].append(i); out["ref_len"].append(len(ts[i]["prog"]))
        if (j + 1) % 10 == 0 or j + 1 == len(idx):
            json.dump(out, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
        if (j + 1) % 75 == 0 or j + 1 == len(idx):
            log(f"seed {seed} part {part}/{of}: {j+1}/{len(idx)} tasks; " + "; ".join(f"{k} {summary(v, out['ref_len'])['all']:.3f}" for k, v in out["arms"].items()))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "prep":
        prep(int(a[0]))
    elif cmd == "traces":
        p, o = a[3].split("/")
        traces(int(a[0]), a[1], a[2], int(p), int(o), **kv(a[4:]))
    elif cmd == "fit":
        fit(int(a[0]), a[1], a[2], *(a[3:4] or ["all"]), **kv(a[4:]))
    elif cmd == "dev":
        dev(int(a[0]), a[1], **kv(a[2:]))
    elif cmd == "regtraces":
        p, o = a[1].split("/")
        registered_traces(int(a[0]), int(p), int(o))
    elif cmd == "regfit":
        registered_fit(int(a[0]))
    elif cmd == "test":
        p, o = a[1].split("/")
        test(int(a[0]), int(p), int(o), **kv(a[2:]))
