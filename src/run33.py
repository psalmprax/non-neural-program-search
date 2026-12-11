"""Study 33: the state model on another group's tasks, as the package ships it (decides the default).

Registered in docs/prereg_study33.md and docs/prereg_study33.json before any search of this study on the
benchmark's tasks. Study 32 found, on this project's own generator, that the package's hand-written state model
(Config(state_model="hand")) beats the package's default search at 1 s of CPU per task. This study asks the same
question on the ExeDec benchmark's DeepCoder tasks (another group's generator, another format: 3 examples, short
lists, values -50..50), with the package trained exactly as it ships: on its own generator and interpreter. The
tasks are study 24's list (they were searched in study 24 by study 23's system, not by this package's settings).

Stages:
  python3 run33.py prep <seed>       the package's per-line guide for the seed's tasks and its hand state model; cached
  python3 run33.py test <seed>       arms P and H on the seed's tasks under the benchmark's interpreter; resumable
  python3 run33.py analyze [seed ..] the registered test on the results of the test seeds (or of the seeds named)

The development seed (100) runs the same stages on study 24's development tasks (1,000 of this project's own
tasks in the benchmark's format), never on the benchmark's.
"""
import json
import os
import pickle
import resource
import sys
import time

import numpy as np

import deepcoder as DC
import distsearch as DS
import run24

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study33.json")))
ARMS = list(REG["arms"])


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


# ---------------------------------------------------------------------------------------------------- tasks
def task_list(seed):
    """(positions, tasks) of a seed. Positions are places in study 24's task list; they fix each task's fresh
    inputs (run24.fresh_inputs(task, 1000003 + position), as in study 24). A test seed takes every third of the
    benchmark's 6,000 tasks; the development seed takes study 24's 1,000 development tasks (own tasks)."""
    if seed == REG["development_seed"]:
        ts = pickle.load(open(f"{CACHE}/tasks24_dev.pkl", "rb"))
        assert len(ts) == 1000 and all(t["split"] == "OWN" for t in ts)
        n = int(os.environ.get("S33_DEV_PER_LENGTH", "200"))
        pos = [i for i, t in enumerate(ts) if t["index"] % 200 < n]
        return pos, [ts[i] for i in pos]
    assert seed in REG["test_seeds"], f"seed {seed} is neither the development seed nor a test seed"
    ts = pickle.load(open(f"{CACHE}/tasks24_test.pkl", "rb"))
    bench = [i for i, t in enumerate(ts) if t["split"] != "OWN"]
    assert bench == list(range(REG["benchmark"]["tasks"])), "study 24's list should open with the benchmark's 6,000 tasks"
    k = REG["test_seeds"].index(seed)
    pos = [i for i in bench if i % len(REG["test_seeds"]) == k]
    return pos, [ts[i] for i in pos]


def plans(seed):
    from nnps import Config, Situation, plan
    return {name: plan(Config(**a["config"]), Situation("deepcoder")) for name, a in REG["arms"].items()}


# ----------------------------------------------------------------------------------------------------- prep
def prep(seed):
    """The package's guide and hand state model, trained as the package trains them (its own generator and
    interpreter; the benchmark's interpreter is not switched on in this stage)."""
    from nnps.domains import DeepCoderDomain
    assert not run24.BENCH
    pos, tasks = task_list(seed)
    P = plans(seed)
    t0 = time.process_time()
    d = DeepCoderDomain(P["P"], seed, n_train=REG["training"]["n_train"], n_val=REG["training"]["n_val"], test=tasks, log=log)
    pl = d.guide()
    cpu_guide = time.process_time() - t0
    log(f"seed {seed}: per-line guide for {len(tasks)} tasks, {cpu_guide:.0f}s CPU")
    np.savez(f"{CACHE}/s33_guides_{seed}.npz", pl=pl.astype(np.float64), pos=np.array(pos))
    d.plan = P["H"]
    guide, info = d.state_guide()
    info["cpu_seconds"]["guide_for_test_tasks_and_training"] = cpu_guide
    info["peak_memory_gb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6   # of the whole preparation
    np.savez(f"{CACHE}/s33_model_{seed}_hand.npz", **guide.model.f)
    json.dump(info, open(f"{CACHE}/s33_model_{seed}_hand.json", "w"))
    log(f"seed {seed}: state model hand: {info['trees']} trees, AUC {info['auc_held_out']:.3f}, CPU {info['cpu_seconds']}, "
        f"peak memory {info['peak_memory_gb']:.2f} GB")


def state_guide(seed):
    from nnps.search import RelationStateGuide
    z = np.load(f"{CACHE}/s33_model_{seed}_hand.npz")
    flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
    return RelationStateGuide(DS.StateModel(flat, w=REG["training"]["state_weight"], form="lin", clip=8.0, rel=DS.Target))


# ----------------------------------------------------------------------------------------------------- test
def families(task):
    """Groups a task belongs to, from its reference program (for grouping results only)."""
    prog, nin = task["prog"], len(task["sig"])
    used, todo = set(), [nin + len(prog) - 1]
    while todo:
        v = todo.pop()
        if v in used:
            continue
        used.add(v)
        if v >= nin:
            todo += list(prog[v - nin][1])
    depth = {}
    for k, (_, args) in enumerate(prog):
        depth[nin + k] = 1 + max([depth.get(a, 0) for a in args])
    return {"L": len(prog), "file": task["split"],
            "W": any(len(args) == 2 and min(args) >= nin for _, args in prog),
            "U": any(j not in used for j in range(nin)),
            "N": max(depth.values()) >= 4}


def run_arm(name, task, pl, guide, budget, P):
    from nnps.search import LineProblem, LineSearchEngine, FOUND
    engine = LineSearchEngine(**(P[name].engine or {}))
    res = engine.search(LineProblem(task, pl), guide if P[name].state_model else None, budget)
    prog = res.candidates[0] if res.status == FOUND else None
    if prog is not None:
        assert DC.check(task, list(prog))                      # re-execute every solution
    return {"found": prog is not None, "prog": prog, "cpu": res.cpu_seconds, "evaluations": res.evaluations,
            "work": res.work, "guide_work": res.guide_work, "stop": res.stop_reason}


def test(seed):
    from nnps.search import SearchBudget
    pos, tasks = task_list(seed)
    z = np.load(f"{CACHE}/s33_guides_{seed}.npz")
    assert list(z["pos"]) == pos
    pl, P = z["pl"], plans(seed)
    for name, a in REG["arms"].items():
        assert dict(P[name].engine) == a["engine"] and (P[name].state_model or "off") == a["config"]["state_model"], name
    guide = state_guide(seed)
    run24.bench()                                              # the benchmark's interpreter from here on
    budget = SearchBudget(max_evaluations=REG["budget"]["max_evaluations"], max_cpu_seconds=REG["T_max"])
    f = f"{RES}/results33_{'dev' if seed == REG['development_seed'] else 'test'}_{seed}.json"
    out = json.load(open(f)) if os.path.exists(f) else {"seed": seed, "T_max": REG["T_max"], "tasks": []}
    assert out["T_max"] == REG["T_max"]
    done = len(out["tasks"])
    for i, task in enumerate(tasks):
        if i < done:
            continue
        fresh = run24.fresh_inputs(task, 1000003 + pos[i])
        order = ARMS[i % len(ARMS):] + ARMS[:i % len(ARMS)]   # rotating order of the arms within a task
        row = {"i": i, "position": pos[i], "index": task["index"], "families": families(task), "fresh": len(fresh),
               "order": order, "arms": {}}
        for name in order:
            try:
                r = run_arm(name, task, pl[i], guide, budget, P)
                if r["found"]:
                    r["prog"] = [[DC.NAMES[fn], list(args)] for fn, args in r["prog"]]
                    r["right"] = run24.right_on(task, r["prog"], fresh)
                else:
                    r["right"] = False
            except Exception as exc:                           # counted as not solved, and reported
                r = {"found": False, "right": False, "error": f"{type(exc).__name__}: {exc}"}
            row["arms"][name] = r
        out["tasks"].append(row)
        if (i + 1) % 10 == 0 or i + 1 == len(tasks):
            json.dump(out, open(f + ".tmp", "w"))
            os.replace(f + ".tmp", f)
        if (i + 1) % 100 == 0 or i + 1 == len(tasks):
            rows = out["tasks"]
            log(f"seed {seed}: {i + 1}/{len(tasks)} tasks; right within {REG['T_max']}s: " +
                "; ".join(f"{a} {np.mean([t['arms'][a]['right'] for t in rows]):.3f}" for a in ARMS))


# -------------------------------------------------------------------------------------------------- analyze
def outcome(r, T, kind):
    ok = r["found"] and r.get("cpu", 1e9) <= T
    return bool(ok and (r["right"] if kind == "right" else True))


def bootstrap(d, rng):
    d = np.asarray(d, dtype=np.float64)
    if len(d) == 0:
        return None, None, None
    means = d[rng.integers(0, len(d), size=(REG["bootstrap"]["resamples"], len(d)))].mean(axis=1)
    return float(d.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def decide(rows, margin):
    """The registered rule on the families' (mean, low, high) differences (study 32's rule)."""
    if any(high < -margin for _, _, high in rows) or all(high <= 0 for _, _, high in rows):
        return "FAIL"
    if any(low > 0 for _, low, _ in rows) and all(low > -margin for _, low, _ in rows):
        return "PASS"
    return "INCONCLUSIVE"


def load_results(seeds):
    tasks = []
    for seed in seeds:
        kind = "dev" if seed == REG["development_seed"] else "test"
        r = json.load(open(f"{RES}/results33_{kind}_{seed}.json"))
        assert len(r["tasks"]) == len(task_list(seed)[0]), f"seed {seed} is not finished"
        tasks += [dict(t, seed=seed) for t in r["tasks"]]
    return tasks


def analyze(seeds=None):
    seeds = seeds or REG["test_seeds"]
    tasks = load_results(seeds)
    margin, summary = REG["margin_points"] / 100.0, {"seeds": seeds, "tasks": len(tasks), "share": {}, "tests": {}, "subgroups": {}}
    fam = {f"L{L}": [t for t in tasks if t["families"]["L"] == L] for L in (1, 2, 3, 4, 5)}
    for g in REG["subgroups"]:
        fam[g] = [t for t in tasks if t["families"][g]]
    for name in REG["benchmark"]["files"]:
        fam[name] = [t for t in tasks if t["families"]["file"] == name]
    fam["all"] = tasks
    for T in REG["T_report"]:
        for kind in ("right", "solved"):
            for name, ts in fam.items():
                summary["share"][f"{kind} T={T} {name}"] = {a: (float(np.mean([outcome(t["arms"][a], T, kind) for t in ts])) if ts else None)
                                                             for a in ARMS}
    summary["counts"] = {name: len(ts) for name, ts in fam.items()}
    summary["errors"] = {a: sum("error" in t["arms"][a] for t in tasks) for a in ARMS}
    rng = np.random.default_rng(REG["bootstrap"]["seed"])
    T = REG["T_primary"]
    diff = lambda x, y, ts: [outcome(t["arms"][x], T, "right") - outcome(t["arms"][y], T, "right") for t in ts]
    for q, (x, y) in REG["tests"].items():
        rows, detail = [], {}
        for name in REG["gate_families"]:
            rows.append(bootstrap(diff(x, y, fam[name]), rng))
            detail[name] = dict(zip(("difference", "low95", "high95"), rows[-1]))
        summary["tests"][q] = {"arms": [x, y], "families": detail, "verdict": decide(rows, margin)}
        for g in list(REG["subgroups"]) + list(REG["benchmark"]["files"]) + ["all"]:
            summary["subgroups"][f"{q} {g}"] = dict(zip(("difference", "low95", "high95"), bootstrap(diff(x, y, fam[g]), rng)))
    name = "summary_study33.json" if seeds == REG["test_seeds"] else f"summary_study33_{'_'.join(map(str, seeds))}.json"
    json.dump(summary, open(f"{RES}/{name}", "w"), indent=1)
    for q, s in summary["tests"].items():
        log(f"{q} {s['arms'][0]} vs {s['arms'][1]}: {s['verdict']}   " +
            "; ".join(f"{k} {100 * v['difference']:+.1f} ({100 * v['low95']:+.1f} to {100 * v['high95']:+.1f})" for k, v in s["families"].items()))
    return summary


if __name__ == "__main__":
    stage = sys.argv[1]
    if stage == "prep":
        prep(int(sys.argv[2]))
    elif stage == "test":
        test(int(sys.argv[2]))
    elif stage == "analyze":
        analyze([int(s) for s in sys.argv[2:]] or None)
    else:
        raise SystemExit(__doc__)
