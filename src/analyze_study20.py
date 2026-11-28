"""Study 20: the registered tests D1-D5 and the descriptive results (docs/prereg_study20.md).
Usage: python3 analyze_study20.py [tag]     (tag "test": seeds 6-8; "dev": the development seed)"""
import glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study20.json")))
tag = sys.argv[1] if len(sys.argv) > 1 else "test"
seeds = REG["test_seeds"] if tag == "test" else [REG["dev_seed"]]
BUDGET, T, NB = 10000, REG["T"], 10000
NAMES = {"A0": "per-line trees & network, engine of studies 11-16", "A": "per-line trees & network", "B": "per-line trees & network + state model",
         "C": "per-line trees & network + state model trained on short programs", "D": "per-line trees (no network)", "E": "per-line trees + state model (no network)"}

rows = {k: [] for k in REG["arms"]}
seed_of, L = [], []
for s in seeds:
    fs = sorted(glob.glob(f"{RES}/results20_{tag}_{s}_*of*.json"))
    assert fs, f"no results for seed {s}"
    for f in fs:
        r = json.load(open(f))
        assert r["T"] == T
        n = len(r["idx"])
        seed_of += [s] * n; L += r["ref_len"]
        for k in rows:
            assert len(r["arms"][k]) == n
            rows[k] += r["arms"][k]
seed_of, L = np.array(seed_of), np.array(L)
N = len(L)
cands = {k: np.array([x["cands"] if x["cands"] is not None else 10 ** 9 for x in v]) for k, v in rows.items()}
cpu = {k: np.array([x["cpu"] if x["cpu"] is not None else 1e9 for x in v]) for k, v in rows.items()}
gen = {k: np.array([bool(x["gen"]) for x in v]) for k, v in rows.items()}
M = {"cand": {k: cands[k] <= BUDGET for k in rows}, "time": {k: cpu[k] <= T for k in rows}, "fresh": {k: (cands[k] <= BUDGET) & gen[k] for k in rows}}
out = {"tag": tag, "seeds": seeds, "tasks": int(N), "by_length": {int(l): int(np.sum(L == l)) for l in (3, 4, 5)}, "T": T, "arms": {}, "tests": {}, "descriptive": {}}
lines = []


def say(s=""):
    print(s); lines.append(s)


def boot(d, mask, seed=20):
    """Mean of d over the masked tasks with a 95% interval: paired bootstrap over tasks, resampled within seed."""
    rng = np.random.default_rng(seed)
    parts = [np.where(mask & (seed_of == s))[0] for s in seeds]
    parts = [p for p in parts if len(p)]
    tot = sum(len(p) for p in parts)
    acc = np.zeros(NB)
    for p in parts:
        x = d[p].astype(np.float64)
        acc += x[rng.integers(0, len(p), (NB, len(p)))].sum(1)
    lo, hi = np.percentile(acc / tot, [2.5, 97.5])
    return float(d[mask].mean()), float(lo), float(hi)


def verdict(lo, hi):
    return "PASS" if lo > 0 else "FAIL" if hi < 0 else "INCONCLUSIVE"


say(f"Study 20, {tag} seeds {seeds}: {N} tasks ({', '.join(f'{int(np.sum(L == l))} of {l} lines' for l in (3, 4, 5))}); budget {BUDGET:,} candidates; time limit {T} s")
say()
say(f"{'arm':4s} {'3 lines':>8s} {'4 lines':>8s} {'5 lines':>8s} {'4-5':>7s} {'all':>7s} | {'in time: 4-5':>12s} {'all':>6s} | {'fresh: 4-5':>10s} {'all':>6s} | {'right/solved':>12s} | {'us/cand':>7s}  guide")
for k in rows:
    a = {"name": NAMES[k]}
    for m in M:
        a[m] = {**{f"L{l}": float(M[m][k][L == l].mean()) for l in (3, 4, 5)}, "L45": float(M[m][k][L >= 4].mean()), "all": float(M[m][k].mean())}
    a["share_of_solutions_right_on_fresh_inputs"] = float(gen[k][cands[k] <= BUDGET].mean())
    a["us_per_candidate"] = 1e6 * sum(x["cpu_end"] for x in rows[k]) / sum(x["n"] for x in rows[k])
    a["curve"] = {str(b): {"L45": float(np.mean(cands[k][L >= 4] <= b)), "all": float(np.mean(cands[k] <= b))} for b in (100, 200, 500, 1000, 2000, 5000, 10000)}
    a["per_seed_L45"] = {str(s): float(M["cand"][k][(L >= 4) & (seed_of == s)].mean()) for s in seeds}
    out["arms"][k] = a
    c, t, f = a["cand"], a["time"], a["fresh"]
    say(f"{k:4s} {100*c['L3']:8.1f} {100*c['L4']:8.1f} {100*c['L5']:8.1f} {100*c['L45']:7.1f} {100*c['all']:7.1f} | {100*t['L45']:12.1f} {100*t['all']:6.1f} | {100*f['L45']:10.1f} {100*f['all']:6.1f} | "
        f"{100*a['share_of_solutions_right_on_fresh_inputs']:12.1f} | {a['us_per_candidate']:7.1f}  {NAMES[k]}")
say()
long_ = L >= 4
TESTS = [("D1", "B", "A", "cand", "solved within 10,000 candidates"), ("D2", "B", "A", "time", f"solved within {T} s of CPU time"),
         ("D3", "C", "A", "cand", "solved within 10,000 candidates, state model trained on short programs"),
         ("D4", "E", "A", "cand", "solved within 10,000 candidates, no network against the best guide"),
         ("D5", "B", "A", "fresh", "solved within 10,000 candidates and right on 20 fresh inputs")]
say(f"Registered tests ({int(long_.sum())} tasks of 4 and 5 lines; paired bootstrap over tasks within seed, {NB:,} resamples)")
for name, x, y, m, what in TESTS:
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, long_)
    out["tests"][name] = {"what": what, "arms": f"{x} - {y}", "x": float(M[m][x][long_].mean()), "y": float(M[m][y][long_].mean()), "diff": mean, "lo": lo, "hi": hi, "verdict": verdict(lo, hi),
                          "won": int(np.sum(d[long_] > 0)), "lost": int(np.sum(d[long_] < 0))}
    say(f"  {name} {x} - {y}: {100*M[m][x][long_].mean():.1f}% - {100*M[m][y][long_].mean():.1f}% = {100*mean:+.1f} points ({100*lo:+.1f} to {100*hi:+.1f})  {verdict(lo, hi)}"
        f"   [{what}; tasks gained {int(np.sum(d[long_] > 0))}, lost {int(np.sum(d[long_] < 0))}]")
say()
say("Descriptive (no pass mark)")
DESC = [("B - A, all tasks", "B", "A", "cand", np.ones(N, bool)), ("B - A, 3 lines", "B", "A", "cand", L == 3), ("B - A, 4 lines", "B", "A", "cand", L == 4), ("B - A, 5 lines", "B", "A", "cand", L == 5),
        ("B - A in time, all tasks", "B", "A", "time", np.ones(N, bool)), ("A - A0 (the two engine fixes), all tasks", "A", "A0", "cand", np.ones(N, bool)),
        ("A - A0, 4-5 lines", "A", "A0", "cand", long_), ("E - D (no network), 4-5 lines", "E", "D", "cand", long_), ("E - D, all tasks", "E", "D", "cand", np.ones(N, bool)),
        ("E - B (dropping the network, with state model), 4-5 lines", "E", "B", "cand", long_), ("C - B (short-programs model against full), 4-5 lines", "C", "B", "cand", long_),
        ("D - A (dropping the network, no state model), 4-5 lines", "D", "A", "cand", long_), ("B - A fresh inputs, all tasks", "B", "A", "fresh", np.ones(N, bool))]
for what, x, y, m, mask in DESC:
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, mask)
    out["descriptive"][what] = {"x": float(M[m][x][mask].mean()), "y": float(M[m][y][mask].mean()), "diff": mean, "lo": lo, "hi": hi, "n": int(mask.sum())}
    say(f"  {what}: {100*M[m][x][mask].mean():.1f}% - {100*M[m][y][mask].mean():.1f}% = {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f}), {int(mask.sum())} tasks")
say()
say("Solved against candidates (4-5 lines / all tasks)")
for k in ("A0", "A", "B", "C", "D", "E"):
    say(f"  {k:3s} " + "  ".join(f"{b:>6,}: {100*v['L45']:4.1f} / {100*v['all']:4.1f}" for b, v in ((int(b), v) for b, v in out["arms"][k]["curve"].items())))
# how many candidates the state model needs to match the baseline's 10,000
for mask, label in ((long_, "tasks of 4-5 lines"), (np.ones(N, bool), "tasks of all lengths")):
    for x, y in (("B", "A"), ("E", "A")):
        goal = np.sum(cands[y][mask] <= BUDGET)
        cs = np.sort(cands[x][mask])
        need = int(cs[goal - 1]) if goal >= 1 and cs[goal - 1] <= BUDGET else None
        out["descriptive"][f"candidates {x} needs to match {y} at 10,000, {label}"] = need
        say(f"  arm {x} solves as many {label} as arm {y} does in 10,000 candidates after {need:,} candidates" if need else f"  arm {x} never matches arm {y} on {label}")
say()
say("Per seed, 4-5 lines, solved within 10,000 candidates: " + "; ".join(f"seed {s}: " + ", ".join(f"{k} {100*out['arms'][k]['per_seed_L45'][str(s)]:.1f}" for k in rows) for s in seeds))
ncand = {k: int(sum(x["n"] for x in rows[k])) for k in rows}
out["descriptive"]["candidates executed"] = ncand
say("Candidates executed in total: " + ", ".join(f"{k} {v:,}" for k, v in ncand.items()))
suffix = "" if tag == "test" else f"_{tag}"
json.dump(out, open(f"{RES}/summary_study20{suffix}.json", "w"), indent=1)
open(f"{RES}/analysis_study20{suffix}_output.txt", "w").write("\n".join(lines) + "\n")
