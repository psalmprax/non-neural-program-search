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

  python3 run24.py prep <seed>                         tasks of the new format and both guides
  python3 run24.py dev <seed> <name> cond=zero|matched [rel=hand+pairs|typed+genpairs]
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


def sample_inputs(rng, sig, sp):
    return [[rng.randint(*sp["val"]) for _ in range(rng.randint(*sp["llen"]))] if t == DC.L_ else rng.randint(*sp["ival"]) for t in sig]


def make_task(rng, T_choices, sp, max_tries=5000):
    """deepcoder.make_task with the format as a parameter; with the old format it gives the same tasks."""
    for _ in range(max_tries):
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


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "prep":
        prep(int(a[0]), a[1])
    elif cmd == "dev":
        dev(int(a[0]), a[1], **R.kv(a[2:]))
