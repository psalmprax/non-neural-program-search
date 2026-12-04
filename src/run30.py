"""Study 30: the method on BUSTLE's string language and on tasks people wrote (BUSTLE's 38, SyGuS's 89), registered
in docs/prereg_study30.md before any of those task files is opened.

  python3 run30.py synth <seed> <part>/<of>          synthetic training tasks and their traces
  python3 run30.py fit <seed>                        the scorer on them
  python3 run30.py devtasks <n>                      synthetic development tasks (seed 100)
  python3 run30.py run <set> <arm> <k> [t_max=30]    a task set: dev, bustle, sygus; arm plain or scored; run k
"""
import glob
import json
import os
import pickle
import random
import sys
import time

import numpy as np

import bustle
import sx

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
BENCH = os.environ.get("NNPS_BENCH30", "/home/claude/google-research/crossbeam/crossbeam/data")
REGFILE = os.path.join(HERE, "..", "docs", "prereg_study30.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
P = dict(n_tasks=6000, nex_train=4, nex_test=6, enum_exec=300000, wmin=3, wmax=9, cap=600, capneg=200, stride=37, trace_exec=300000,
         n_trees=64, leaves=16, depth=4, wpen=1.0, zref=-3.0, pmax=8, t_max=30.0, maxb=64, max_values=20000000, max_bytes=3000000000)
if REG:
    P.update(REG["settings"])
DUMMY = "\x01" * 99                      # a target no value can equal (no input has this character)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def lit(prog, consts):
    """constants as their values, so the program does not depend on the order of a constant list"""
    if prog[0] == "const":
        return ("lit", consts[prog[1]])
    if prog[0] == "in":
        return prog
    return (prog[0], [lit(k, consts) for k in prog[1]])


def ev(prog, row, filt=True):
    """a program on one example; None where an operation raises, or (filt) where a value fails BUSTLE's
    small-value filter, which is a device of the search: held-out examples are run without it"""
    if prog[0] == "lit":
        return prog[1]
    if prog[0] == "in":
        return row[prog[1]]
    a = [ev(k, row, filt) for k in prog[1]]
    if any(x is None for x in a) or "".join(bustle.typ(x) for x in a) != bustle.OPS[prog[0]][1]:
        return None
    try:
        v = bustle.apply(prog[0], a)
    except bustle.Bad:
        return None
    return v if not filt or bustle.small(v) else None


def subprograms(prog):
    if prog[0] in ("lit", "in"):
        return []
    return [prog] + [s for k in prog[1] for s in subprograms(k)]


def show(prog, names=None):
    if prog[0] == "lit":
        return repr(prog[1])
    if prog[0] == "in":
        return names[prog[1]] if names is not None and prog[1] < len(names) else f"in{prog[1] + 1}"
    return f"{bustle.OPS[prog[0]][0]}({', '.join(show(k, names) for k in prog[1])})"


def synth_task(E, rng):
    """a synthetic task as BUSTLE makes training data: random inputs from its generator, the plain search run on
    them, and one string value of weight wmin..wmax chosen as the target; its subexpressions are the positives"""
    while True:
        nin = rng.choice([1, 1, 2, 2, 3])
        rows = bustle.gen_inputs(rng, nin, P["nex_train"] + P["nex_test"])
        tr, te = rows[:P["nex_train"]], rows[P["nex_train"]:]
        consts0 = bustle.constants(tr, [0] * len(tr))
        r = E.search(tr, [DUMMY] * len(tr), consts0, max_exec=P["enum_exec"], maxb=P["wmax"] + 1)
        ids, ws = E.candidates("S", P["wmin"], P["wmax"])
        by_w = {}
        for vid, w in zip(ids, ws):
            by_w.setdefault(w, []).append(vid)
        if not by_w:
            continue
        w = rng.choice(sorted(by_w))
        vid = rng.choice(by_w[w])
        _, _, _, (_, vals) = E.value(vid, len(tr))
        if any(v in row for v, row in zip(vals, tr)):         # not one of the inputs
            continue
        prog = lit(E.program(vid, 0, len(consts0)), consts0)
        outs = [ev(prog, row) for row in tr]
        touts = [ev(prog, row) for row in te]
        if any(o is None for o in outs + touts):
            continue
        return {"train_in": tr, "train_out": outs, "test_in": te, "test_out": touts, "prog": prog, "weight": w}


def synth(seed, part, of):
    E = sx.Engine()
    rng = random.Random(300000 + 1000 * seed + part)
    X, Y, G, tasks = [], [], [], []
    n = P["n_tasks"] // of
    t0 = time.time()
    for j in range(n):
        t = synth_task(E, rng)
        consts = bustle.constants(t["train_in"], t["train_out"])
        pos = [[ev(s, row) for row in t["train_in"]] for s in subprograms(t["prog"])[1:]]
        pos = [p for p in pos if all(v is not None for v in p)]
        r = E.search(t["train_in"], t["train_out"], consts, max_exec=P["trace_exec"], maxb=P["maxb"], trace=(pos, P["cap"], P["capneg"], P["stride"]))
        X.append(r["X"]); Y.append(r["y"]); G.append(np.full(len(r["y"]), part * n + j))
        tasks.append({k: t[k] for k in ("train_in", "train_out", "test_in", "test_out", "weight")} | {"prog": show(t["prog"])})
    np.savez_compressed(f"{CACHE}/traces30_{seed}_{part}of{of}.npz", X=np.concatenate(X), y=np.concatenate(Y), g=np.concatenate(G))
    json.dump(tasks, open(f"{CACHE}/synth30_{seed}_{part}of{of}.json", "w"))
    yy = np.concatenate(Y)
    log(f"synth30 {seed} {part}/{of}: {n} tasks, {len(yy):,} rows, {int(yy.sum()):,} positive, {time.time() - t0:.0f}s")


def _fit(X, y, seed, rounds):
    import lightgbm as lgb
    return lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=P["leaves"], max_depth=P["depth"], min_data_in_leaf=50, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed), lgb.Dataset(X, y), num_boost_round=rounds)


def fit(seed):
    from sklearn.metrics import roc_auc_score
    Z = [np.load(f) for f in sorted(glob.glob(f"{CACHE}/traces30_{seed}_*of*.npz"))]
    X, y, g = (np.concatenate([z[k] for z in Z]) for k in ("X", "y", "g"))
    va = g % 10 == 0
    b = _fit(X[~va], y[~va], seed, P["n_trees"])
    auc = float(roc_auc_score(y[va], b.predict(X[va])))
    b = _fit(X, y, seed, P["n_trees"])
    b.save_model(f"{CACHE}/scorer30_{seed}.txt")
    out = {"seed": seed, "rows": int(len(y)), "positive": int(y.sum()), "held-out AUC (tenth of the tasks)": auc}
    json.dump(out, open(f"{RES}/fit30_{seed}.json", "w"), indent=1)
    log(f"fit30 {seed}: {out}")


def rand_prog(rng, nin, w, consts, t="S"):
    """a random typed program of weight w: inputs and constants weigh 1, an operation 1 plus its arguments"""
    if w == 1:
        if t == "S":
            return ("in", rng.randrange(nin)) if rng.random() < 0.75 or not [c for c in consts if isinstance(c, str)] else \
                ("lit", rng.choice([c for c in consts if isinstance(c, str)]))
        if t == "I":
            return ("lit", rng.choice([c for c in consts if isinstance(c, int) and not isinstance(c, bool)]))
        return None
    fs = [f for f, o in enumerate(bustle.OPS) if o[2] == t and len(o[1]) <= w - 1]
    if not fs:
        return None
    f = rng.choice(fs)
    k = len(bustle.OPS[f][1])
    cuts = sorted(rng.sample(range(1, w - 1), k - 1)) if k > 1 else []
    parts = [b - a for a, b in zip([0] + cuts, cuts + [w - 1])]
    kids = [rand_prog(rng, nin, p, consts, a) for p, a in zip(parts, bustle.OPS[f][1])]
    return None if any(x is None for x in kids) else (f, kids)


def devtasks(n):
    """synthetic development tasks (seed 100): random programs of weight 8 to 14 on BUSTLE-generated inputs, kept
    when the plain search does not find a fitting program within 0.5 CPU seconds"""
    E = sx.Engine()
    rng = random.Random(400100)
    out = []
    while len(out) < n:
        nin = rng.choice([1, 1, 2, 2, 3])
        rows = bustle.gen_inputs(rng, nin, P["nex_train"] + P["nex_test"])
        tr, te = rows[:P["nex_train"]], rows[P["nex_train"]:]
        prog = rand_prog(rng, nin, rng.randint(8, 14), bustle.constants(tr, [0] * len(tr)))
        if prog is None:
            continue
        outs, touts = [ev(prog, row) for row in tr], [ev(prog, row) for row in te]
        if any(o is None for o in outs + touts) or len(set(outs)) < 2 or any(o in row for o, row in zip(outs, tr)) or not all(outs):
            continue
        r = E.search(tr, outs, bustle.constants(tr, outs), time_limit=0.5, maxb=P["maxb"])
        if r["found"]:
            continue
        out.append({"train_in": tr, "train_out": outs, "test_in": te, "test_out": touts, "name": f"dev{len(out)}", "prog": show(prog)})
    json.dump(out, open(f"{CACHE}/tasks30_dev.json", "w"))
    log(f"devtasks30: {n}")


def load_set(name):
    if name == "dev":
        return json.load(open(f"{CACHE}/tasks30_dev.json"))
    f = {"bustle": f"{BENCH}/new/new_benchmarks.json", "sygus": f"{BENCH}/sygus/sygus_benchmarks.json"}[name]
    return bustle.load(f)


def right_on(prog, ins, outs, filt=True):
    try:
        return all(ev(prog, row, filt) == o for row, o in zip(ins, outs))
    except Exception:                                  # anything else an operation raises on a held-out example
        return False


def run(name, arm, k, t_max=None, zref=None, wpen=None, sub="", split=0):
    import lightgbm as lgb
    E = sx.Engine()
    E.set_split(bool(int(split)))                         # after study 30: off reproduces it
    E.lib.sx_set_max_values(int(P["max_values"]))        # a search that reaches either cap stops (amendment 1: memory)
    E.lib.sx_set_max_bytes(int(P["max_bytes"]))
    tasks = load_set(name)
    t_max = P["t_max"] if t_max is None else float(t_max)
    zref = P["zref"] if zref is None else float(zref)
    wpen = P["wpen"] if wpen is None else float(wpen)
    seed = 100 if name == "dev" else REG["training_seeds"][k - 1]
    model = arm != "plain"
    if model:
        E.set_model(lgb.Booster(model_file=f"{CACHE}/scorer30_{seed}.txt"))
    f = f"{RES}/results30_{name}_{arm}{'_' + sub if sub else ''}_{k}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"set": name, "arm": arm, "run": k, "seed": seed, "t_max": t_max, "zref": zref, "wpen": wpen, "rows": []}
    done = {r["name"] for r in res["rows"]}
    for i, t in enumerate(tasks):
        nm = t.get("name", str(i))
        if nm in done:
            continue
        row = {"name": nm, "inputs": len(t["train_in"][0]) if t["train_in"] else 0, "examples": len(t["train_out"]), "tests": len(t["test_out"])}
        if not t["train_out"] or not all(isinstance(o, str) for o in t["train_out"]):
            row["skipped"] = "no training examples, or an output that is not a string"
            res["rows"].append(row); continue
        if not all(isinstance(x, str) for e in t["train_in"] + t["test_in"] for x in e):
            row["skipped"] = "an input that is not a string"
            res["rows"].append(row); continue
        try:
            consts = bustle.constants(t["train_in"], t["train_out"])
            r = E.search(t["train_in"], t["train_out"], consts, time_limit=t_max, model=model, wpen=wpen, zref=zref, pmax=P["pmax"], maxb=P["maxb"])
        except (ValueError, TypeError, KeyError, IndexError) as e:      # a character beyond 16 bits, or a task the search cannot take
            row["skipped"] = f"{type(e).__name__}: {e}"
            res["rows"].append(row); continue
        row.update({"found": r["found"], "cpu": r["cpu"] if r["found"] else None, "cpu_end": r["cpu"], "exec": r["exec"], "values": r["values"],
                    "pieces": r.get("pieces", 0), "weight": r.get("weight"),
                    "value_cap_hit": r["cap"],
                    "error": r["error"], "fits": None, "right": None, "program": None})
        if r["found"]:
            prog = lit(r["prog"], consts)
            row["program"] = show(prog)
            row["fits"] = right_on(prog, t["train_in"], t["train_out"])
            if not row["fits"]:                        # C and Python disagree: counted as not solved, and reported
                row["found"], row["cpu"], row["mismatch"] = False, None, True
            else:
                row["right"] = right_on(prog, t["test_in"], t["test_out"], filt=False) if t["test_out"] else None
        res["rows"].append(row)
        json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    json.dump(res, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
    log(f"run30 {name} {arm} {k}: {sum(1 for r in res['rows'] if r.get('found'))} of {len(res['rows'])} found")


def kv(args):
    return dict(a.split("=", 1) for a in args)


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "synth":
        p, o = a[1].split("/")
        synth(int(a[0]), int(p), int(o))
    elif cmd == "fit":
        fit(int(a[0]))
    elif cmd == "devtasks":
        devtasks(int(a[0]))
    elif cmd == "run":
        run(a[0], a[1], int(a[2]), **kv(a[3:]))
