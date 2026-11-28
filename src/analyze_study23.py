"""Study 23: the registered tests P1-P10 and the descriptive results (docs/prereg_study23.md).
Usage: python3 analyze_study23.py [tag]     (tag "test": seeds 15-17; "dev": the development seed)
The tests, their arms, measures and pass marks are read from docs/prereg_study23.json."""
import glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study23.json")))
tag = sys.argv[1] if len(sys.argv) > 1 else "test"
seeds = REG["test_seeds"] if tag == "test" else [REG["dev_seed"]]
BUDGET, T, NB = REG["budget"], REG["T"], 10000
ARMS = list(REG["arms"])
ZIP3 = ("ZIPWITH(+)", "ZIPWITH(-)", "ZIPWITH(*)")

rows = {k: [] for k in ARMS}
seed_of, L, last = [], [], []
for s in seeds:
    fs = sorted(glob.glob(f"{RES}/results23_{tag}_{s}_*of*.json"))
    assert fs, f"no results for seed {s}"
    for f in fs:
        r = json.load(open(f))
        assert r["T"] == T
        n = len(r["idx"])
        seed_of += [s] * n; L += r["ref_len"]; last += r["ref_last"]
        for k in rows:
            assert len(r["arms"][k]) == n
            rows[k] += r["arms"][k]
seed_of, L, last = np.array(seed_of), np.array(L), np.array(last)
N = len(L)


def kind_of(name):
    if name in ZIP3:
        return "ZIPWITH + - *"
    if name.startswith("ZIPWITH"):
        return "ZIPWITH min max"
    return "other"


kind = np.array([kind_of(x) for x in last])
cands = {k: np.array([x["cands"] if x["cands"] is not None else 10 ** 9 for x in v]) for k, v in rows.items()}
cpu = {k: np.array([x["cpu"] if x["cpu"] is not None else 1e9 for x in v]) for k, v in rows.items()}
runs = {k: np.array([x["cands"] + x.get("hidden", 0) if x["cands"] is not None else 10 ** 9 for x in v]) for k, v in rows.items()}
gen = {k: np.array([bool(x["gen"]) for x in v]) for k, v in rows.items()}
M = {"cand": {k: cands[k] <= BUDGET for k in rows}, "time": {k: cpu[k] <= T for k in rows}, "fresh": {k: (cands[k] <= BUDGET) & gen[k] for k in rows},
     "runs": {k: runs[k] <= BUDGET for k in rows}}
long_ = L >= 4
SUB = {"L45": long_, "L45_zip": long_ & (kind == "ZIPWITH + - *"), "all": np.ones(N, bool), "L3": L == 3, "L4": L == 4, "L5": L == 5}
out = {"tag": tag, "seeds": seeds, "tasks": int(N), "by_length": {int(l): int(np.sum(L == l)) for l in (3, 4, 5)}, "T": T, "arms": {}, "tests": {}, "descriptive": {}, "by_last_line": {}}
lines = []


def say(s=""):
    print(s); lines.append(s)


def boot(d, mask, seed=23):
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


say(f"Study 23, {tag} seeds {seeds}: {N} tasks ({', '.join(f'{int(np.sum(L == l))} of {l} lines' for l in (3, 4, 5))}); budget {BUDGET:,} candidates; time limit {T} s")
say()
say(f"{'arm':8s} {'3 lines':>8s} {'4 lines':>8s} {'5 lines':>8s} {'4-5':>6s} {'all':>6s} | {'time: 4':>8s} {'5':>6s} {'4-5':>6s} {'all':>6s} | {'fresh: 4-5':>10s} | {'runs: 4-5':>9s} | {'us/cand':>7s} {'hidden/cand':>11s}")
for k in rows:
    a = {"what": REG["arms"][k]["what"]}
    for m in M:
        a[m] = {**{f"L{l}": float(M[m][k][L == l].mean()) for l in (3, 4, 5)}, "L45": float(M[m][k][long_].mean()), "all": float(M[m][k].mean())}
    ncand = sum(x["n"] for x in rows[k])
    a["share_of_solutions_right_on_fresh_inputs"] = float(gen[k][cands[k] <= BUDGET].mean())
    a["us_per_candidate"] = 1e6 * sum(x["cpu_end"] for x in rows[k]) / ncand
    a["hidden_runs_per_candidate"] = sum(x.get("hidden", 0) for x in rows[k]) / ncand
    a["solutions_with_lines_dropped"] = sum(1 for x in rows[k] if x.get("dead"))
    a["curve"] = {str(b): {"L45": float(np.mean(cands[k][long_] <= b)), "all": float(np.mean(cands[k] <= b))} for b in (100, 200, 500, 1000, 2000, 5000, 10000)}
    a["time_curve"] = {str(t): float(np.mean(cpu[k][long_] <= t)) for t in (0.01, 0.02, 0.05, 0.112)}
    a["per_seed_L45"] = {str(s): float(M["cand"][k][long_ & (seed_of == s)].mean()) for s in seeds}
    a["per_seed_L45_time"] = {str(s): float(M["time"][k][long_ & (seed_of == s)].mean()) for s in seeds}
    out["arms"][k] = a
    c, t, f, r = a["cand"], a["time"], a["fresh"], a["runs"]
    say(f"{k:8s} {100*c['L3']:8.1f} {100*c['L4']:8.1f} {100*c['L5']:8.1f} {100*c['L45']:6.1f} {100*c['all']:6.1f} | {100*t['L4']:8.1f} {100*t['L5']:6.1f} {100*t['L45']:6.1f} {100*t['all']:6.1f} | "
        f"{100*f['L45']:10.1f} | {100*r['L45']:9.1f} | {a['us_per_candidate']:7.1f} {a['hidden_runs_per_candidate']:11.2f}")
say()
for k in rows:
    say(f"  {k:8s} {REG['arms'][k]['what']}")
say()
say(f"Registered tests ({int(long_.sum())} tasks of 4 and 5 lines, of which {int(SUB['L45_zip'].sum())} end in ZIPWITH with +, - or *; paired bootstrap over tasks within seed, {NB:,} resamples)")
for t in REG["tests"]:
    name, x, y, m, floor, mask = t["name"], t["x"], t["y"], t["measure"], t["floor"], SUB[t["subset"]]
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, mask)
    v = verdict(lo, hi, floor)
    out["tests"][name] = {"what": t["what"], "arms": f"{x} - {y}", "measure": m, "subset": t["subset"], "n": int(mask.sum()), "x": float(M[m][x][mask].mean()), "y": float(M[m][y][mask].mean()),
                          "diff": mean, "lo": lo, "hi": hi, "floor": floor, "verdict": v, "won": int(np.sum(d[mask] > 0)), "lost": int(np.sum(d[mask] < 0))}
    say(f"  {name} {x} - {y}: {100*M[m][x][mask].mean():.1f}% - {100*M[m][y][mask].mean():.1f}% = {100*mean:+.1f} points ({100*lo:+.1f} to {100*hi:+.1f})  {v}"
        f"   [{t['what']}; {int(mask.sum())} tasks; gained {int(np.sum(d[mask] > 0))}, lost {int(np.sum(d[mask] < 0))}]")
say()
say("Descriptive (no pass mark), tasks of 4 and 5 lines unless said otherwise")
DESC = [("fix - base in time", "fix", "base", "time", "L45"), ("pairs - base, candidates", "pairs", "base", "cand", "L45"), ("gen - base, candidates", "gen", "base", "cand", "L45"),
        ("gen - fix, candidates", "gen", "fix", "cand", "L45"), ("gen - pairs in time", "gen", "pairs", "time", "L45"), ("gen - base right on fresh inputs", "gen", "base", "fresh", "L45"),
        ("ownpairs - pairs in time", "ownpairs", "pairs", "time", "L45"), ("gen - ownpairs, candidates (generated against hand-written relations of one variable)", "gen", "ownpairs", "cand", "L45"),
        ("gen - ownpairs in time", "gen", "ownpairs", "time", "L45"), ("ownpairs - fix, candidates", "ownpairs", "fix", "cand", "L45"),
        ("partner - fix, candidates", "partner", "fix", "cand", "L45"), ("partner - fix, within 10,000 function runs", "partner", "fix", "runs", "L45"),
        ("both - pairs, candidates", "both", "pairs", "cand", "L45"), ("both - pairs in time", "both", "pairs", "time", "L45"), ("both - pairs, within 10,000 function runs", "both", "pairs", "runs", "L45"),
        ("pairs - partner in time", "pairs", "partner", "time", "L45"),
        ("pairs - fix in time, reference ends in ZIPWITH + - *", "pairs", "fix", "time", "L45_zip"), ("partner - fix, candidates, reference ends in ZIPWITH + - *", "partner", "fix", "cand", "L45_zip"),
        ("pairs - fix, 3 lines", "pairs", "fix", "cand", "L3"), ("pairs - fix, 4 lines", "pairs", "fix", "cand", "L4"), ("pairs - fix, 5 lines", "pairs", "fix", "cand", "L5"),
        ("pairs - fix in time, 4 lines", "pairs", "fix", "time", "L4"), ("pairs - fix in time, 5 lines", "pairs", "fix", "time", "L5"),
        ("pairs - base, all tasks", "pairs", "base", "cand", "all"), ("pairs - base in time, all tasks", "pairs", "base", "time", "all")]
for what, x, y, m, sub in DESC:
    mask = SUB[sub]
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, mask)
    out["descriptive"][what] = {"x": float(M[m][x][mask].mean()), "y": float(M[m][y][mask].mean()), "diff": mean, "lo": lo, "hi": hi, "n": int(mask.sum())}
    say(f"  {what}: {100*M[m][x][mask].mean():.1f}% - {100*M[m][y][mask].mean():.1f}% = {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f}), {int(mask.sum())} tasks")
say()
say("By the last line of the reference program, tasks of 4 and 5 lines: solved within 10,000 candidates | within the time limit")
say(f"  {'last line':18s} {'tasks':>5s}  " + "  ".join(f"{k:>13s}" for k in rows))
for g in ("ZIPWITH + - *", "ZIPWITH min max", "other"):
    mask = long_ & (kind == g)
    out["by_last_line"][g] = {"n": int(mask.sum()), **{k: {"cand": float(M["cand"][k][mask].mean()), "time": float(M["time"][k][mask].mean())} for k in rows}}
    say(f"  {g:18s} {int(mask.sum()):5d}  " + "  ".join(f"{100*M['cand'][k][mask].mean():5.1f} | {100*M['time'][k][mask].mean():5.1f}" for k in rows))
say()
say("Solved against candidates (4-5 lines / all tasks)")
for k in rows:
    say(f"  {k:8s} " + "  ".join(f"{int(b):>6,}: {100*v['L45']:4.1f} / {100*v['all']:4.1f}" for b, v in out["arms"][k]["curve"].items()))
say("Solved against CPU time, 4-5 lines")
for k in rows:
    say(f"  {k:8s} " + "  ".join(f"{t} s: {100*v:4.1f}" for t, v in out["arms"][k]["time_curve"].items()))
say()
say("Per seed, 4-5 lines, within 10,000 candidates: " + "; ".join(f"seed {s}: " + ", ".join(f"{k} {100*out['arms'][k]['per_seed_L45'][str(s)]:.1f}" for k in rows) for s in seeds))
say("Per seed, 4-5 lines, within the time limit: " + "; ".join(f"seed {s}: " + ", ".join(f"{k} {100*out['arms'][k]['per_seed_L45_time'][str(s)]:.1f}" for k in rows) for s in seeds))
say("Share of solutions right on 20 fresh inputs: " + ", ".join(f"{k} {100*out['arms'][k]['share_of_solutions_right_on_fresh_inputs']:.1f}%" for k in rows))
say("Solutions from which lines the answer does not need were dropped: " + ", ".join(f"{k} {out['arms'][k]['solutions_with_lines_dropped']}" for k in rows if k != "base"))
say("Solutions re-executed: " + ", ".join(f"{k} {sum(x['prog'] is not None for x in v)}" for k, v in rows.items()) + f"; total {sum(sum(x['prog'] is not None for x in v) for v in rows.values())}")
suffix = "" if tag == "test" else f"_{tag}"
json.dump(out, open(f"{RES}/summary_study23{suffix}.json", "w"), indent=1)
open(f"{RES}/analysis_study23{suffix}_output.txt", "w").write("\n".join(lines) + "\n")
