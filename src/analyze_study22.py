"""Study 22: the registered tests F1-F5 and the descriptive results (docs/prereg_study22.md).
Usage: python3 analyze_study22.py [tag]     (tag "test": seeds 12-14; "dev": the development seed)"""
import glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study22.json")))
tag = sys.argv[1] if len(sys.argv) > 1 else "test"
seeds = REG["test_seeds"] if tag == "test" else [REG["dev_seed"]]
BUDGET, T, NB, MARGIN = 10000, REG["T"], 10000, REG["margin"]
NAMES = {"D": "no state model", "E": "hand-written relations (study 20)", "F": "generated: graded, target only, compiled",
         "Gg": "generated: graded, both sides, Python (arm Gg of study 21)"}

rows = {k: [] for k in REG["arms"]}
seed_of, L = [], []
for s in seeds:
    fs = sorted(glob.glob(f"{RES}/results22_{tag}_{s}_*of*.json"))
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
out = {"tag": tag, "seeds": seeds, "tasks": int(N), "by_length": {int(l): int(np.sum(L == l)) for l in (3, 4, 5)}, "T": T, "margin": MARGIN, "arms": {}, "tests": {}, "descriptive": {}}
lines = []


def say(s=""):
    print(s); lines.append(s)


def boot(d, mask, seed=22):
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


def verdict(lo, hi, floor=0.0):
    return "PASS" if lo > floor else "FAIL" if hi < floor else "INCONCLUSIVE"


say(f"Study 22, {tag} seeds {seeds}: {N} tasks ({', '.join(f'{int(np.sum(L == l))} of {l} lines' for l in (3, 4, 5))}); budget {BUDGET:,} candidates; time limit {T} s")
say()
say(f"{'arm':4s} {'3 lines':>8s} {'4 lines':>8s} {'5 lines':>8s} {'4-5':>6s} {'all':>6s} | {'time: 4':>8s} {'5':>6s} {'4-5':>6s} {'all':>6s} | {'fresh: 4-5':>10s} | {'us/cand':>7s} {'hidden/cand':>11s}  relations")
for k in rows:
    a = {"name": NAMES[k]}
    for m in M:
        a[m] = {**{f"L{l}": float(M[m][k][L == l].mean()) for l in (3, 4, 5)}, "L45": float(M[m][k][L >= 4].mean()), "all": float(M[m][k].mean())}
    ncand = sum(x["n"] for x in rows[k])
    a["share_of_solutions_right_on_fresh_inputs"] = float(gen[k][cands[k] <= BUDGET].mean())
    a["us_per_candidate"] = 1e6 * sum(x["cpu_end"] for x in rows[k]) / ncand
    a["hidden_runs_per_candidate"] = sum(x.get("hidden", 0) for x in rows[k]) / ncand
    a["candidates_within_T_median_unsolved"] = float(np.median([x["n"] for x in rows[k] if x["cands"] is None])) if any(x["cands"] is None for x in rows[k]) else None
    a["curve"] = {str(b): {"L45": float(np.mean(cands[k][L >= 4] <= b)), "all": float(np.mean(cands[k] <= b))} for b in (100, 200, 500, 1000, 2000, 5000, 10000)}
    a["time_curve"] = {str(t): float(np.mean(cpu[k][L >= 4] <= t)) for t in (0.01, 0.02, 0.05, 0.112)}
    a["per_seed_L45"] = {str(s): float(M["cand"][k][(L >= 4) & (seed_of == s)].mean()) for s in seeds}
    a["per_seed_L45_time"] = {str(s): float(M["time"][k][(L >= 4) & (seed_of == s)].mean()) for s in seeds}
    out["arms"][k] = a
    c, t, f = a["cand"], a["time"], a["fresh"]
    say(f"{k:4s} {100*c['L3']:8.1f} {100*c['L4']:8.1f} {100*c['L5']:8.1f} {100*c['L45']:6.1f} {100*c['all']:6.1f} | {100*t['L4']:8.1f} {100*t['L5']:6.1f} {100*t['L45']:6.1f} {100*t['all']:6.1f} | "
        f"{100*f['L45']:10.1f} | {a['us_per_candidate']:7.1f} {a['hidden_runs_per_candidate']:11.2f}  {NAMES[k]}")
say()
long_ = L >= 4
TESTS = [("F1", "F", "E", "time", -MARGIN, f"solved within {T} s of CPU time; generated against hand-written, pass above -{100*MARGIN:.0f} points"),
         ("F2", "F", "E", "cand", -MARGIN, f"solved within 10,000 candidates; generated against hand-written, pass above -{100*MARGIN:.0f} points"),
         ("F3", "F", "D", "time", 0.0, f"solved within {T} s of CPU time; against no state model"),
         ("F4", "F", "Gg", "time", 0.0, f"solved within {T} s of CPU time; against study 21's graded relations"),
         ("F5", "F", "D", "fresh", 0.0, "solved within 10,000 candidates and right on 20 fresh inputs")]
say(f"Registered tests ({int(long_.sum())} tasks of 4 and 5 lines; paired bootstrap over tasks within seed, {NB:,} resamples)")
for name, x, y, m, floor, what in TESTS:
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, long_)
    v = verdict(lo, hi, floor)
    out["tests"][name] = {"what": what, "arms": f"{x} - {y}", "x": float(M[m][x][long_].mean()), "y": float(M[m][y][long_].mean()), "diff": mean, "lo": lo, "hi": hi, "floor": floor, "verdict": v,
                          "won": int(np.sum(d[long_] > 0)), "lost": int(np.sum(d[long_] < 0))}
    say(f"  {name} {x} - {y}: {100*M[m][x][long_].mean():.1f}% - {100*M[m][y][long_].mean():.1f}% = {100*mean:+.1f} points ({100*lo:+.1f} to {100*hi:+.1f})  {v}"
        f"   [{what}; tasks gained {int(np.sum(d[long_] > 0))}, lost {int(np.sum(d[long_] < 0))}]")
say()
say("Descriptive (no pass mark), tasks of 4 and 5 lines unless said otherwise")
allm = np.ones(N, bool)
DESC = [("E - D (hand-written, as studies 20 and 21)", "E", "D", "cand", long_), ("F - D", "F", "D", "cand", long_), ("F - Gg (target only and compiled against both sides in Python)", "F", "Gg", "cand", long_),
        ("Gg - E (as in study 21)", "Gg", "E", "cand", long_), ("E - D in time", "E", "D", "time", long_), ("Gg - E in time", "Gg", "E", "time", long_),
        ("F - E right on fresh inputs", "F", "E", "fresh", long_), ("F - E, all tasks", "F", "E", "cand", allm), ("F - E in time, all tasks", "F", "E", "time", allm),
        ("F - E, 3 lines", "F", "E", "cand", L == 3), ("F - E, 4 lines", "F", "E", "cand", L == 4), ("F - E, 5 lines", "F", "E", "cand", L == 5),
        ("F - E in time, 4 lines", "F", "E", "time", L == 4), ("F - E in time, 5 lines", "F", "E", "time", L == 5)]
for what, x, y, m, mask in DESC:
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, mask)
    out["descriptive"][what] = {"x": float(M[m][x][mask].mean()), "y": float(M[m][y][mask].mean()), "diff": mean, "lo": lo, "hi": hi, "n": int(mask.sum())}
    say(f"  {what}: {100*M[m][x][mask].mean():.1f}% - {100*M[m][y][mask].mean():.1f}% = {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f}), {int(mask.sum())} tasks")
# arm E's relations are Python code and take 22% of its time (measured in development); the same arm with that time taken away
TE = T / 0.78
d = M["time"]["F"].astype(float) - (cpu["E"] <= TE).astype(float)
mean, lo, hi = boot(d, long_)
out["descriptive"]["F within T against E within T / 0.78 (E's relation time removed)"] = {"x": float(M["time"]["F"][long_].mean()), "y": float((cpu["E"] <= TE)[long_].mean()), "diff": mean, "lo": lo, "hi": hi, "T_E": TE}
say(f"  F within {T} s against E within {TE:.3f} s (E's relation time removed): {100*M['time']['F'][long_].mean():.1f}% - {100*(cpu['E'] <= TE)[long_].mean():.1f}% = {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f})")
say()
say("Solved against candidates (4-5 lines / all tasks)")
for k in rows:
    say(f"  {k:3s} " + "  ".join(f"{int(b):>6,}: {100*v['L45']:4.1f} / {100*v['all']:4.1f}" for b, v in out["arms"][k]["curve"].items()))
say("Solved against CPU time, 4-5 lines")
for k in rows:
    say(f"  {k:3s} " + "  ".join(f"{t} s: {100*v:4.1f}" for t, v in out["arms"][k]["time_curve"].items()))
say()
say("Per seed, 4-5 lines, within 10,000 candidates: " + "; ".join(f"seed {s}: " + ", ".join(f"{k} {100*out['arms'][k]['per_seed_L45'][str(s)]:.1f}" for k in rows) for s in seeds))
say("Per seed, 4-5 lines, within the time limit: " + "; ".join(f"seed {s}: " + ", ".join(f"{k} {100*out['arms'][k]['per_seed_L45_time'][str(s)]:.1f}" for k in rows) for s in seeds))
say("Share of solutions right on 20 fresh inputs: " + ", ".join(f"{k} {100*out['arms'][k]['share_of_solutions_right_on_fresh_inputs']:.1f}%" for k in rows))
say("Solutions re-executed: " + ", ".join(f"{k} {sum(x['prog'] is not None for x in v)}" for k, v in rows.items()) + f"; total {sum(sum(x['prog'] is not None for x in v) for v in rows.values())}")
suffix = "" if tag == "test" else f"_{tag}"
json.dump(out, open(f"{RES}/summary_study22{suffix}.json", "w"), indent=1)
open(f"{RES}/analysis_study22{suffix}_output.txt", "w").write("\n".join(lines) + "\n")
