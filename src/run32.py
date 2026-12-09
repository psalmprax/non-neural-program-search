"""Study 32: the state-aware search through the package, at equal CPU time (gate of Phase 1).

Registered in docs/prereg_study32.md and docs/prereg_study32.json before any task of the test seeds was made.
Phase 1 of docs/implementation_and_validation_spec.md asks that the state-aware search of studies 20 to 22 be
selectable through the package's normal configuration and that it improve at least one fresh task family at equal
actual CPU budget without materially degrading the others. Every arm here is a package configuration (or, for the
ablation and the blind search, a stated change of one), the state models are trained by the package
(DeepCoderDomain.state_guide), and every search is nnps.search.LineSearchEngine.search with the plan's engine
settings, as DeepCoderDomain.search_one does.

Stages:
  python3 run32.py prep <seed>       guides for the test tasks and both state models, trained by the package; cached
  python3 run32.py test <seed>       every arm on every test task, task after task, arms in rotating order; resumable
  python3 run32.py analyze [seed ..] the registered tests on the results of the test seeds (or of the seeds named)

With S32_SMOKE=1 the development seed (100, and only it) runs at a fraction of the registered sizes, to check
the stages end to end before the test seeds are touched.
"""
import json
import os
import random
import sys
import time

import numpy as np

import deepcoder as DC
import distsearch as DS

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study32.json")))
ARMS = list(REG["arms"])


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def sizes(seed):
    """The registered sizes; smaller ones for a smoke run on the development seed only."""
    if os.environ.get("S32_SMOKE") == "1":
        assert seed == REG["development_seed"], "smoke runs are for the development seed only"
        return {"n_train": 3000, "trace_tasks": 60, "tasks_per_length": 20}
    return {"n_train": REG["training"]["n_train"], "trace_tasks": REG["state_model_training"]["trace_tasks_per_length"],
            "tasks_per_length": REG["tasks_per_length"]}


def test_tasks(seed):
    """150 tasks each of 3, 4 and 5 lines from seeds base + 33 to base + 35, as study 20's evaluation sets."""
    base = 200000 + 1000 * seed
    return sum([DC.make_dataset(sizes(seed)["tasks_per_length"], base + 30 + L, (L,)) for L in (3, 4, 5)], [])


def plans(seed):
    from nnps import Config, Situation, plan
    extra = {"state_trace_tasks": sizes(seed)["trace_tasks"]}
    # Arm P is Config() as it was when study 32 ran, i.e. state_model "off"; naming it keeps the study reproducible
    # if the default changes. An arm's registered config overrides it.
    return {name: plan(Config(**{"state_model": "off", **a["config"]}, **extra), Situation("deepcoder"))
            for name, a in REG["arms"].items() if "config" in a}


# ----------------------------------------------------------------------------------------------------- prep
def prep(seed):
    from nnps.domains import DeepCoderDomain
    tasks, P = test_tasks(seed), plans(seed)
    t0 = time.process_time()
    d = DeepCoderDomain(P["P"], seed, n_train=sizes(seed)["n_train"], test=tasks, log=log)
    pl = d.guide()
    log(f"seed {seed}: per-line guide for {len(tasks)} test tasks, {time.process_time() - t0:.0f}s CPU")
    np.savez(f"{CACHE}/s32_guides_{seed}.npz", pl=pl.astype(np.float64))
    for name, kind in (("H", "hand"), ("G", "generated")):
        d.plan = P[name]
        guide, info = d.state_guide()
        np.savez(f"{CACHE}/s32_model_{seed}_{kind}.npz", **guide.model.f)
        json.dump(info, open(f"{CACHE}/s32_model_{seed}_{kind}.json", "w"))
        log(f"seed {seed}: state model {kind}: {info['trees']} trees, AUC {info['auc_held_out']:.3f}, CPU {info['cpu_seconds']}")


def state_guide(seed, kind):
    from nnps.search import RelationStateGuide
    import genrel as G
    z = np.load(f"{CACHE}/s32_model_{seed}_{kind}.npz")
    flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
    info = json.load(open(f"{CACHE}/s32_model_{seed}_{kind}.json"))
    relations = DS.Target if kind == "hand" else G.FastGradedRel(info["selection"])
    return RelationStateGuide(DS.StateModel(flat, w=REG["state_weight"], form="lin", clip=8.0, rel=relations))


# ----------------------------------------------------------------------------------------------------- test
def right_on_fresh_inputs(task, prog, rng_seed):
    """Does a found program give the reference program's output on 20 fresh inputs? (study 20's D5 check)"""
    rng = random.Random(rng_seed)
    n = tries = 0
    while n < REG["fresh_inputs"] and tries < 50 * REG["fresh_inputs"]:
        tries += 1
        ins = DC.sample_inputs(rng, task["sig"])
        ref = DC.run(list(task["prog"]), task["sig"], ins)
        if ref is None:                                        # the reference leaves the value range: not a valid input
            continue
        n += 1
        got = DC.run(list(prog), task["sig"], ins)
        if got is None or got[-1] != ref[-1]:
            return False
    return True


def families(task):
    """Groups a task belongs to, from its reference program (used for grouping results only)."""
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
    return {"L": len(prog),
            "W": any(len(args) == 2 and min(args) >= nin for _, args in prog),
            "U": any(j not in used for j in range(nin)),
            "N": max(depth.values()) >= 4}


def arm_settings(seed):
    """Engine settings and state model of every arm: from the package's plan where the arm is a package
    configuration, from the registration otherwise (the ablation A and the blind search B)."""
    P, out = plans(seed), {}
    for name, a in REG["arms"].items():
        if "config" in a:
            out[name] = {"engine": dict(P[name].engine), "state_model": P[name].state_model or None}
            assert out[name]["engine"] == a["engine"], (name, out[name]["engine"], a["engine"])
        else:
            out[name] = {"engine": dict(a["engine"]), "state_model": None}
        out[name]["prior"] = a.get("prior", "guide")
    return out


def run_arm(name, task, pl, guides, budget, settings):
    """One search; returns a dict that holds what the analysis needs."""
    from nnps.search import LineProblem, LineSearchEngine, FOUND
    s = settings[name]
    engine = LineSearchEngine(**s["engine"])
    prior = np.ones(DC.NF) if s["prior"] == "uniform" else pl
    guide = guides[s["state_model"]] if s["state_model"] else None
    res = engine.search(LineProblem(task, prior), guide, budget)
    prog = res.candidates[0] if res.status == FOUND else None
    if prog is not None:
        assert DC.check(task, list(prog))                      # re-execute every solution
    return {"found": prog is not None, "prog": prog, "cpu": res.cpu_seconds, "evaluations": res.evaluations,
            "work": res.work, "guide_work": res.guide_work, "stop": res.stop_reason}


def test(seed):
    from nnps.search import SearchBudget
    tasks = test_tasks(seed)
    pl = np.load(f"{CACHE}/s32_guides_{seed}.npz")["pl"]
    guides = {"hand": state_guide(seed, "hand"), "generated": state_guide(seed, "generated")}
    budget = SearchBudget(max_evaluations=10 ** 9, max_cpu_seconds=REG["T_max"])
    settings = arm_settings(seed)
    f = f"{RES}/results32_test_{seed}.json"
    out = json.load(open(f)) if os.path.exists(f) else {"seed": seed, "T_max": REG["T_max"], "tasks": []}
    done = len(out["tasks"])
    for i, task in enumerate(tasks):
        if i < done:
            continue
        k = i % len(ARMS)
        order = ARMS[k:] + ARMS[:k]                            # rotating order of the arms within a task
        row = {"i": i, "families": families(task), "order": order, "arms": {}}
        for name in order:
            try:
                r = run_arm(name, task, pl[i], guides, budget, settings)
                r["right"] = right_on_fresh_inputs(task, r["prog"], 7919 * seed + i) if r["found"] else False
                r["prog"] = [[DC.NAMES[fn], list(args)] for fn, args in r["prog"]] if r["found"] else None
            except Exception as exc:                           # counted as not solved, and reported
                r = {"found": False, "right": False, "error": f"{type(exc).__name__}: {exc}"}
            row["arms"][name] = r
        out["tasks"].append(row)
        if (i + 1) % 10 == 0 or i + 1 == len(tasks):
            json.dump(out, open(f + ".tmp", "w"))
            os.replace(f + ".tmp", f)
        if (i + 1) % 75 == 0 or i + 1 == len(tasks):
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
    """The registered rule on the families' (mean, low, high) differences."""
    if any(high < -margin for _, _, high in rows) or all(high <= 0 for _, _, high in rows):
        return "FAIL"
    if any(low > 0 for _, low, _ in rows) and all(low > -margin for _, low, _ in rows):
        return "PASS"
    return "INCONCLUSIVE"


def analyze(seeds=None):
    seeds = seeds or REG["test_seeds"]
    tasks = []
    for seed in seeds:
        f = f"{RES}/results32_test_{seed}.json"
        r = json.load(open(f))
        assert len(r["tasks"]) == 3 * sizes(seed)["tasks_per_length"], f"seed {seed} is not finished"
        tasks += [dict(t, seed=seed) for t in r["tasks"]]
    margin, summary = REG["margin_points"] / 100.0, {"tasks": len(tasks), "share": {}, "tests": {}, "subgroups": {}}
    fam = {f"L{L}": [t for t in tasks if t["families"]["L"] == L] for L in (3, 4, 5)}
    for g in REG["subgroups"]:
        fam[g] = [t for t in tasks if t["families"][g]]
    fam["all"] = tasks
    for T in REG["T_report"]:
        for kind in ("right", "solved"):
            for name, ts in fam.items():
                summary["share"][f"{kind} T={T} {name}"] = {a: (float(np.mean([outcome(t["arms"][a], T, kind) for t in ts])) if ts else None)
                                                             for a in ARMS}
    summary["counts"] = {name: len(ts) for name, ts in fam.items()}
    summary["errors"] = {a: sum("error" in t["arms"][a] for t in tasks) for a in ARMS}
    rng = np.random.default_rng(REG["bootstrap"]["seed"])
    for q, (x, y) in REG["tests"].items():
        rows, detail = [], {}
        for name in REG["gate_families"]:
            d = [outcome(t["arms"][x], REG["T_primary"], "right") - outcome(t["arms"][y], REG["T_primary"], "right") for t in fam[name]]
            rows.append(bootstrap(d, rng))
            detail[name] = dict(zip(("difference", "low95", "high95"), rows[-1]))
        summary["tests"][q] = {"arms": [x, y], "families": detail, "verdict": decide(rows, margin)}
        for g in REG["subgroups"]:
            d = [outcome(t["arms"][x], REG["T_primary"], "right") - outcome(t["arms"][y], REG["T_primary"], "right") for t in fam[g]]
            summary["subgroups"][f"{q} {g}"] = dict(zip(("difference", "low95", "high95"), bootstrap(d, rng)))
    name = "summary_study32.json" if seeds == REG["test_seeds"] else f"summary_study32_{'_'.join(map(str, seeds))}.json"
    json.dump(summary, open(f"{RES}/{name}", "w"), indent=1)
    for q, s in summary["tests"].items():
        log(f"{q} {s['arms'][0]} vs {s['arms'][1]}: {s['verdict']}   " +
            "; ".join(f"{k} {100 * v['difference']:+.1f} ({100 * v['low95']:+.1f} to {100 * v['high95']:+.1f})" for k, v in s["families"].items()))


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
