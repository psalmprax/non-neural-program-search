"""Study 24, preparation. No file of the public benchmark is read here.

The public benchmark chosen for study 24 (the DeepCoder-domain test problems of the ExeDec repository) has the
vocabulary of this project's language and another format (ExeDec paper, appendix B): 3 examples per task instead of
5, lists of at most 5 elements instead of 5 to 10, values between -50 and 50 instead of -20 and 20. This module runs
the system of study 23 on tasks of that format made by this project's OWN generator, under two training conditions:

  zero-shot   guide and state model of study 23, trained on the old format, applied unchanged
  matched     guide and state model trained on tasks of the new format (same pipeline as study 23)

so that the effect of the format can be told apart from the effect of another group's task generator, which only
the benchmark itself can show. Everything here is exploratory (development seed).

Cache names: seed + 2000 = the seed's new-format tasks with the matched guide; seed + 3000 = the same tasks with
the zero-shot guide (trained exactly as run23.py prepbal trains it). run23.py's steps work on both unchanged.

  python3 run24.py prep <seed> zero|matched            tasks of the new format and one of the two guides
  python3 run24.py dev <seed> <name> cond=zero|matched [rel=hand+pairs|typed+genpairs]

The benchmark itself (after the owner's permission of 29 November; registered in docs/prereg_study24.md):

  python3 -I exedec_convert.py <folder> <cache>/exedec_tasks.json     the six files in a neutral form
  python3 run24.py tasks test|dev <own seed>           the benchmark's tasks and own tasks of the same format
  python3 run24.py guide zero|matched <seed> <tag>     a training seed's guide for those tasks
  python3 run24.py s23 raw|select|pairselect|fit ...   run23.py's training steps under the benchmark's interpreter
  python3 run24.py run <tag> zero|matched <seed> <part>/<of> [splits=NONE+OWN]   the three arms
"""
import json, os, pickle, random, sys, time
import numpy as np

import deepcoder as DC
import engine3 as E3
import run20 as R
import run23 as S

CACHE, RES, log = R.CACHE, R.RES, R.log
MATCHED, ZERO = 2000, 3000
SPECS = {"old": dict(n_ex=5, llen=(5, 10), val=(DC.LO, DC.HI), ival=(0, 8), min_out=5),
         "new": dict(n_ex=3, llen=(1, 5), val=(-50, 50), ival=(0, 5), min_out=3)}
N_FRESH = 20


# ----------------------------------------------------------------------------- the public benchmark (study 24)
RANGES = (2, 5, 10, 25, 50)
SPECS["bench"] = dict(n_ex=3, llen=(0, 5), val=(-50, 50), ival=(0, 5), min_out=3, ranges=RANGES, tries=10 ** 6)
BENCH_SPLITS = ["NONE", "LENGTH_GENERALIZATION", "COMPOSE_DIFFERENT_CONCEPTS", "SWITCH_CONCEPT_ORDER", "COMPOSE_NEW_OP", "ADD_OP_FUNCTIONALITY"]
LAMBDAS = {"(+1)": "+1", "(-1)": "-1", "(*2)": "*2", "(/2)": "/2", "(*(-1))": "*-1", "(**2)": "**2", "(*3)": "*3", "(/3)": "/3", "(*4)": "*4", "(/4)": "/4",
           "(>0)": ">0", "(<0)": "<0", "(%2==0)": "even", "(%2==1)": "odd", "(+)": "+", "(-)": "-", "(*)": "*", "(min)": "min", "(max)": "max"}
BENCH = False


def bench():
    """Switch this process to the benchmark's interpreter, as far as its 6,000 reference programs show it:
    every value of a run lies between -50 and 50 (the paper's range; no reference program leaves it anywhere),
    and Take and Drop accept a negative number the way a Python slice does (22 reference programs need that).
    Everything else already agrees: 5,978 reference programs give the file's outputs without the switch and all
    6,000 with it. Access keeps this project's stricter rule (index from 0 to length - 1): the 5 uses in the
    files do not show what a negative index does there, and the stricter rule cannot produce a program that the
    benchmark's interpreter would reject."""
    global BENCH
    _keep_original()
    DC.FUNCS[DC.NAMES.index("TAKE")] = ("TAKE", (DC.I_, DC.L_), DC.L_, lambda n, x: x[:n])
    DC.FUNCS[DC.NAMES.index("DROP")] = ("DROP", (DC.I_, DC.L_), DC.L_, lambda n, x: x[n:])
    DC.CAP = 50
    BENCH = True


_ORIG = None


def _keep_original():
    global _ORIG
    if _ORIG is None:
        _ORIG = (DC.FUNCS[DC.NAMES.index("TAKE")], DC.FUNCS[DC.NAMES.index("DROP")], DC.CAP)


def unbench():
    """Undo bench() (for test files that switch the interpreter for their own tests only)."""
    global BENCH
    if _ORIG is not None:
        DC.FUNCS[DC.NAMES.index("TAKE")], DC.FUNCS[DC.NAMES.index("DROP")], DC.CAP = _ORIG
    BENCH = False


def bench_tasks():
    """The benchmark's tasks in this project's form (from exedec_convert.py's output). A task whose inputs are
    (number, list) is turned into (list, number): the same task with its two inputs renamed."""
    assert BENCH, "call bench() first"
    f = f"{CACHE}/tasks_exedec.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    ty = lambda v: DC.L_ if isinstance(v, list) else DC.I_
    out = []
    for t in json.load(open(f"{CACHE}/exedec_tasks.json")):
        sig = [ty(v) for v in t["ins"][0]]
        ren = {0: 1, 1: 0} if sig == [DC.I_, DC.L_] else {}
        ins = [[ex[1], ex[0]] for ex in t["ins"]] if ren else [list(ex) for ex in t["ins"]]
        if ren:
            sig = [DC.L_, DC.I_]
        types, prog = list(sig), []
        for op, lam, args in t["prog"]:
            fi = DC.NAMES.index(op.upper() if lam is None else f"{op.upper()}({LAMBDAS[lam]})")
            args = tuple(ren.get(a, a) for a in args)
            assert tuple(types[a] for a in args) == DC.FUNCS[fi][1]
            prog.append((fi, args)); types.append(DC.FUNCS[fi][2])
        task = {"sig": sig, "prog": prog, "ins": ins, "outs": t["outs"], "out_type": types[-1], "split": t["split"], "index": t["index"], "renamed": bool(ren)}
        assert tuple(sig) in [s for s, _ in DC.SIGS] and DC.check(task, prog), (t["split"], t["index"])
        out.append(task)
    pickle.dump(out, open(f, "wb"))
    return out


def fresh_inputs(task, seed, n=N_FRESH, max_tries=6000):
    """Up to n new inputs on which the task's reference program runs (inside the value range), with its outputs.
    Lists have 0 to 5 elements; their values come from a range drawn per list (2, 5, 10, 25 or 50 either side
    of zero), because a uniform draw from -50..50 leaves the value range in most programs that multiply."""
    rng, out, seen = random.Random(seed), [], set()
    for _ in range(max_tries):
        ins = []
        for t in task["sig"]:
            if t == DC.L_:
                r = rng.choice(RANGES)
                ins.append([rng.randint(-r, r) for _ in range(rng.randint(0, 5))])
            else:
                ins.append(rng.randint(0, 5))
        key = repr(ins)
        if key in seen:
            continue
        seen.add(key)
        env = DC.run(list(task["prog"]), task["sig"], ins)
        if env is None:
            continue
        out.append((ins, env[-1]))
        if len(out) == n:
            break
    return out


def right_on(task, prog, fresh):
    """Does a found program (list of [name, args]) give the reference program's output on every fresh input?"""
    mine = [(DC.NAMES.index(f), tuple(a)) for f, a in prog]
    for ins, ref in fresh:
        got = DC.run(mine, task["sig"], ins)
        if got is None or got[-1] != ref:
            return False
    return True


def sample_inputs(rng, sig, sp):
    if sp.get("ranges"):                                       # a range per list: small values are common, as they must be under a value bound of 50
        out = []
        for t in sig:
            if t == DC.L_:
                r = rng.choice(sp["ranges"])
                out.append([rng.randint(-r, r) for _ in range(rng.randint(*sp["llen"]))])
            else:
                out.append(rng.randint(*sp["ival"]))
        return out
    return [[rng.randint(*sp["val"]) for _ in range(rng.randint(*sp["llen"]))] if t == DC.L_ else rng.randint(*sp["ival"]) for t in sig]


def make_task(rng, T_choices, sp, max_tries=5000):
    """deepcoder.make_task with the format as a parameter; with the old format it gives the same tasks."""
    for _ in range(sp.get("tries", max_tries)):
        sig = rng.choices([s for s, _ in DC.SIGS], [w for _, w in DC.SIGS])[0]
        T = rng.choice(T_choices)
        types, prog = list(sig), []
        for _ in range(T):
            f = rng.randrange(DC.NF)
            ch = DC.arg_choices(types, f)
            if not ch:
                break
            prog.append((f, rng.choice(ch)))
            types.append(DC.FUNCS[f][2])
        if len(prog) < T:
            continue
        used = {a for _, args in prog for a in args}
        if any(i not in used for i in range(len(types) - 1)):            # no dead code, every input used
            continue
        exs = []
        for _ in range(sp["n_ex"]):
            ins = sample_inputs(rng, sig, sp)
            env = DC.run(prog, sig, ins)
            if env is None:
                break
            exs.append((ins, env[-1]))
        if len(exs) < sp["n_ex"]:
            continue
        outs = [o for _, o in exs]
        if len({repr(o) for o in outs}) < 2 or any(o == x for ins, o in exs for x in ins):
            continue
        if types[-1] == DC.L_ and sum(len(o) for o in outs) < sp["min_out"]:
            continue
        return {"sig": list(sig), "prog": prog, "ins": [e[0] for e in exs], "outs": outs, "out_type": types[-1]}
    raise RuntimeError("no task")


def make_dataset(n, seed, T_choices, spec):
    rng = random.Random(seed)
    return [make_task(rng, T_choices, SPECS[spec]) for _ in range(n)]


def generalizes(task, prog, rng_seed, spec):
    """Does a found program give the reference program's output on N_FRESH fresh inputs of the task's format?"""
    rng, sp = random.Random(rng_seed), SPECS[spec]
    mine = [(DC.NAMES.index(f), tuple(a)) for f, a in prog]
    n = tries = 0
    while n < N_FRESH and tries < 50 * N_FRESH:
        tries += 1
        ins = sample_inputs(rng, task["sig"], sp)
        ref = DC.run(list(task["prog"]), task["sig"], ins)
        if ref is None:
            continue
        n += 1
        got = DC.run(mine, task["sig"], ins)
        if got is None or got[-1] != ref[-1]:
            return False
    return True


def new_tasks(seed):
    base = 200000 + 1000 * seed
    return {"eval": sum([make_dataset(R.N_EVAL, base + 130 + L, (L,), "new") for L in (3, 4, 5)], []),
            "trace": sum([make_dataset(R.N_TRACE, base + 140 + L, (L,), "new") for L in (2, 3, 4, 5)], [])}


def line_guide(seed, train_spec, tasks, n_per_len=6000, n_val=400):
    """The per-line guide of run23.py prepbal, trained on tasks of the given format, for any list of tasks."""
    from nnps import Config, Situation, plan
    from nnps.domains import DeepCoderDomain
    d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), seed, log=lambda m: None)
    base = 200000 + 1000 * seed
    if train_spec == "old":                                    # exactly the training sets of run23.py prepbal
        d.train = sum([DC.make_dataset(n_per_len, base + 50 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
        d.val = sum([DC.make_dataset(n_val, base + 60 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
    else:
        d.train = sum([make_dataset(n_per_len, base + 150 + L, (L,), train_spec) for L in (1, 2, 3, 4, 5)], [])
        d.val = sum([make_dataset(n_val, base + 160 + L, (L,), train_spec) for L in (1, 2, 3, 4, 5)], [])
    return d.line_trees(d._F(d.train), d._F(d.val), d._F(tasks))


def prep(seed, cond):
    """Tasks of the new format for the seed and one of the two guides. zero: the guide is also asked for the old
    evaluation tasks, where it must equal the guide study 23 used."""
    t0 = time.time()
    f = f"{CACHE}/tasks24_{seed}.pkl"
    if not os.path.exists(f):
        pickle.dump(new_tasks(seed), open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    sets = pickle.load(open(f, "rb"))
    if cond == "matched":
        allt = sets["eval"] + sets["trace"]
        pl = line_guide(seed, "new", allt)
        where = {"eval": (0, len(sets["eval"])), "trace": (len(sets["eval"]), len(allt))}
        p = seed + MATCHED
        pickle.dump(sets, open(f"{CACHE}/tasks_{p}.pkl", "wb"))
    else:
        old = R.tasks_of(seed)["eval"]
        pl = line_guide(seed, "old", sets["eval"] + old)
        ref = R.guides_of(seed + S.BAL, "eval", "lines")
        same = float(np.abs(pl[len(sets["eval"]):] - ref).max())
        log(f"zero-shot guide of seed {seed} on the old evaluation tasks: largest difference from study 23's guide {same:.2e}")
        assert same < 1e-6
        pl, where, p = pl[:len(sets["eval"])], {"eval": (0, len(sets["eval"]))}, seed + ZERO
        pickle.dump({"eval": sets["eval"]}, open(f"{CACHE}/tasks_{p}.pkl", "wb"))
    np.savez(f"{CACHE}/guides_{p}.npz", pl=pl.astype(np.float32), pn=np.zeros((len(pl), DC.NF), dtype=np.float32), **{"where_" + k: np.array(v) for k, v in where.items()})
    log(f"prep {seed} {cond}: {time.time()-t0:.0f}s")


def dev(seed, name, cond="matched", rel="", T=0.112, lens="345"):
    """One arm on the seed's new-format evaluation tasks. zero: guide and state model of study 23 (trained on the
    old format); matched: guide and state model trained on the new format. Every solution is re-executed and
    then run against the reference program on fresh inputs."""
    tp = seed + (MATCHED if cond == "matched" else ZERO)
    mp = seed + (MATCHED if cond == "matched" else S.BAL)
    ts, PL = R.tasks_of(tp)["eval"], R.guides_of(tp, "eval", "lines")
    idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens)]
    m = S.load_model(mp, rel) if rel else None
    res = []
    for i in idx:
        r = S.run_new(ts[i], PL[i], m, T)
        r["gen"] = generalizes(ts[i], r["prog"], 7919 * seed + i, "new") if r["prog"] is not None else None
        res.append(r)
    L = np.array([len(ts[i]["prog"]) for i in idx])
    ok = np.array([r["prog"] is not None and r["cands"] <= 10000 for r in res])
    right = np.array([bool(r["gen"]) and r["cands"] <= 10000 if r["prog"] is not None else False for r in res])
    intime = np.array([r["prog"] is not None and r["cpu"] <= T for r in res])
    s = {"fits": {f"L{l}": float(ok[L == l].mean()) for l in (3, 4, 5)}, "right": {f"L{l}": float(right[L == l].mean()) for l in (3, 4, 5)},
         "fits_L45": float(ok[L >= 4].mean()), "right_L45": float(right[L >= 4].mean()), "right_in_time_L45": float((right & intime)[L >= 4].mean()),
         "share_of_fits_that_are_right": float(right.sum() / max(ok.sum(), 1)), "us_per_cand": 1e6 * sum(r["cpu_end"] for r in res) / sum(r["n"] for r in res)}
    json.dump({"config": dict(seed=seed, cond=cond, rel=rel, T=T), "idx": idx, "summary": s, "res": res}, open(f"{RES}/dev24_{seed}_{name}.json", "w"))
    log(f"dev24 {seed} {name:14s} fits 4-5: {s['fits_L45']:.3f}  right on fresh inputs 4-5: {s['right_L45']:.3f}  (3/4/5 lines right: "
        + "/".join(f"{s['right'][k]:.3f}" for k in ("L3", "L4", "L5")) + f")  right in time: {s['right_in_time_L45']:.3f}  fits that are right: {s['share_of_fits_that_are_right']:.3f}  us/cand {s['us_per_cand']:.1f}")


# ----------------------------------------------------------------------------- study 24: the pipeline on the benchmark
BM = 4000                                                      # cache name of a seed's matched training: seed + 4000
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study24.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
ARMS = {"none": "", "pairs": "hand+pairs", "gen": "typed+genpairs"}


def own_tasks(seed, n=200):
    """This project's own tasks in the benchmark's format: n of each length 1 to 5."""
    assert BENCH
    base = 200000 + 1000 * seed
    return sum([make_dataset(n, base + 230 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])


def test_tasks(tag, own_seed=None):
    """tag "test": the benchmark's 6,000 tasks in file order, then 1,000 own tasks of a fresh seed (split "OWN").
    tag "dev": 1,000 own tasks of the development seed only. Made once, under the benchmark's interpreter."""
    f = f"{CACHE}/tasks24_{tag}.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    assert BENCH and own_seed is not None
    own = [dict(t, split="OWN", index=i, renamed=False) for i, t in enumerate(own_tasks(own_seed))]
    ts = (bench_tasks() if tag == "test" else []) + own
    pickle.dump(ts, open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    return ts


def guide24(cond, seed, tag, n_per_len=6000, n_val=400):
    """The per-line guide of one training seed for the tasks of a tag. zero: trained exactly as run23.py prepbal
    trains it (old format, this project's interpreter) and checked against the guide study 23 stored. matched:
    trained on this project's own tasks in the benchmark's format, under the benchmark's interpreter; the
    seed's trace tasks for the state model are made and guided in the same step."""
    from nnps.domains import DeepCoderDomain
    t0 = time.time()
    ts = pickle.load(open(f"{CACHE}/tasks24_{tag}.pkl", "rb"))
    d = object.__new__(DeepCoderDomain)                        # the methods only: features and line trees
    d.DC, d.seed = DC, seed
    d.feat, d.nfeat, _ = DC.make_featurizer()
    base = 200000 + 1000 * seed
    if cond == "zero":
        assert not BENCH
        d.train = sum([DC.make_dataset(n_per_len, base + 50 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
        d.val = sum([DC.make_dataset(n_val, base + 60 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
        more = R.tasks_of(seed)["eval"]
    else:
        bench()
        d.train = sum([make_dataset(n_per_len, base + 250 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])
        d.val = sum([make_dataset(n_val, base + 260 + L, (L,), "bench") for L in (1, 2, 3, 4, 5)], [])
        more = sum([make_dataset(R.N_TRACE, base + 240 + L, (L,), "bench") for L in (2, 3, 4, 5)], [])
    t1 = time.time()
    pl = d.line_trees(d._F(d.train), d._F(d.val), d._F(ts + more))
    if cond == "zero":
        same = float(np.abs(pl[len(ts):] - R.guides_of(seed + S.BAL, "eval", "lines")).max())
        log(f"zero-shot guide of seed {seed}: largest difference from study 23's guide on that study's tasks {same:.2e}")
        assert same < 1e-6
    else:
        p = seed + BM
        pickle.dump({"trace": more}, open(f"{CACHE}/tasks_{p}.pkl", "wb"))
        np.savez(f"{CACHE}/guides_{p}.npz", pl=pl[len(ts):].astype(np.float32), pn=np.zeros((len(more), DC.NF), dtype=np.float32), where_trace=np.array((0, len(more))))
    np.save(f"{CACHE}/guide24_{tag}_{cond}_{seed}.npy", pl[:len(ts)].astype(np.float32))
    log(f"guide {cond} {seed} for {tag}: {len(ts)} tasks, tasks {t1-t0:.0f}s, features and trees {time.time()-t1:.0f}s")


def run24(tag, cond, seed, part, of, splits="", T=None, out=""):
    """The three arms on the tasks of a tag with one training seed's guide and state models, arm after arm in one
    process, under the benchmark's interpreter. zero: guide and models of study 23 for that seed. matched: guide
    and models trained on this project's own tasks in the benchmark's format. Every solution is re-executed on
    its examples and then compared with the reference program on 20 fresh inputs."""
    bench()
    T = float(T) if T is not None else REG["T"]
    ts = pickle.load(open(f"{CACHE}/tasks24_{tag}.pkl", "rb"))
    PL = np.load(f"{CACHE}/guide24_{tag}_{cond}_{seed}.npy").astype(np.float64)
    keep = set(splits.split("+")) if splits else None
    idx = [i for i, t in enumerate(ts) if (keep is None or t["split"] in keep)]
    idx = [i for j, i in enumerate(idx) if j % of == part]
    mp = seed + (S.BAL if cond == "zero" else BM)
    models = {k: (S.load_model(mp, rel) if rel else None) for k, rel in ARMS.items()}
    f = f"{RES}/results24_{out or tag}_{cond}_{seed}_{part}of{of}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"tag": tag, "cond": cond, "seed": seed, "T": T, "idx": [], "split": [], "index": [], "ref_len": [], "arms": {k: [] for k in ARMS}}
    assert res["T"] == T
    done = len(res["idx"])
    for j, i in enumerate(idx):
        if j < done:
            continue
        t = ts[i]
        fresh = fresh_inputs(t, 1000003 + i)
        for k in ARMS:
            r = S.run_new(t, PL[i], models[k], T)
            r["right"] = right_on(t, r["prog"], fresh) if r["prog"] is not None else None
            res["arms"][k].append(r)
        res["idx"].append(i); res["split"].append(t["split"]); res["index"].append(t["index"]); res["ref_len"].append(len(t["prog"]))
        if (j + 1) % 25 == 0 or j + 1 == len(idx):
            json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
        if (j + 1) % 500 == 0 or j + 1 == len(idx):
            log(f"{tag} {cond} {seed} part {part}/{of}: {j+1}/{len(idx)} tasks; right on fresh inputs: "
                + ", ".join(f"{k} {np.mean([bool(x['right']) and x['cands'] <= 10000 for x in v]):.3f}" for k, v in res["arms"].items()))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "prep":
        prep(int(a[0]), a[1])
    elif cmd == "dev":
        dev(int(a[0]), a[1], **R.kv(a[2:]))
    elif cmd == "tasks":                                       # tasks <tag> <own seed>
        bench()
        ts = test_tasks(a[0], int(a[1]))
        import collections
        log(f"tasks {a[0]}: {len(ts)}; by split {dict(collections.Counter(t['split'] for t in ts))}")
    elif cmd == "guide":                                       # guide zero|matched <seed> <tag>
        guide24(a[0], int(a[1]), a[2])
    elif cmd == "s23":                                         # a step of run23.py under the benchmark's interpreter
        bench()
        if a[0] == "raw":
            p, o = a[2].split("/")
            S.raw(int(a[1]), int(p), int(o))
        elif a[0] == "select":
            import explore23
            explore23.typed_select(int(a[1]))
        elif a[0] == "pairselect":
            S.pairselect(int(a[1]))
        elif a[0] == "fit":
            S.fit(int(a[1]), a[2])
    elif cmd == "run":                                         # run <tag> zero|matched <seed> <part>/<of> [splits=A+B] [T=..] [out=..]
        p, o = a[3].split("/")
        run24(a[0], a[1], int(a[2]), int(p), int(o), **R.kv(a[4:]))
