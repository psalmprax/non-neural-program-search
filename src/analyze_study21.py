"""Study 21: the registered tests G1-G5 and the descriptive results (docs/prereg_study21.md).
Usage: python3 analyze_study21.py [tag]     (tag "test": seeds 9-11; "dev": the development seed)"""
import glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study21.json")))
tag = sys.argv[1] if len(sys.argv) > 1 else "test"
seeds = REG["test_seeds"] if tag == "test" else [REG["dev_seed"]]
BUDGET, T, NB, MARGIN = 10000, REG["T"], 10000, REG["margin"]
NAMES = {"D": "no state model", "E": "hand-written relations (study 20)", "G": "generated relations, generator of studies 4 and 11 unchanged",
         "Gt": "generated, only the target is transformed (no function run on a state's variable)", "Gg": "generated, graded templates",
         "H": "hand-written and generated together"}

rows = {k: [] for k in REG["arms"]}
seed_of, L = [], []
for s in seeds:
    fs = sorted(glob.glob(f"{RES}/results21_{tag}_{s}_*of*.json"))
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
runs = {k: np.array([x["cands"] + x.get("hidden", 0) if x["cands"] is not None else 10 ** 9 for x in v]) for k, v in rows.items()}
cpu = {k: np.array([x["cpu"] if x["cpu"] is not None else 1e9 for x in v]) for k, v in rows.items()}
gen = {k: np.array([bool(x["gen"]) for x in v]) for k, v in rows.items()}
M = {"cand": {k: cands[k] <= BUDGET for k in rows}, "runs": {k: runs[k] <= BUDGET for k in rows}, "time": {k: cpu[k] <= T for k in rows},
     "fresh": {k: (cands[k] <= BUDGET) & gen[k] for k in rows}}
out = {"tag": tag, "seeds": seeds, "tasks": int(N), "by_length": {int(l): int(np.sum(L == l)) for l in (3, 4, 5)}, "T": T, "margin": MARGIN, "arms": {}, "tests": {}, "descriptive": {}}
lines = []


def say(s=""):
    print(s); lines.append(s)


def boot(d, mask, seed=21):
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


say(f"Study 21, {tag} seeds {seeds}: {N} tasks ({', '.join(f'{int(np.sum(L == l))} of {l} lines' for l in (3, 4, 5))}); budget {BUDGET:,} candidates; time limit {T} s")
say()
say(f"{'arm':4s} {'3 lines':>8s} {'4 lines':>8s} {'5 lines':>8s} {'4-5':>6s} {'all':>6s} | {'runs: 4-5':>9s} {'all':>6s} | {'time: 4-5':>9s} {'all':>6s} | {'fresh: 4-5':>10s} | {'us/cand':>7s} {'hidden/cand':>11s}  relations")
for k in rows:
    a = {"name": NAMES[k]}
    for m in M:
        a[m] = {**{f"L{l}": float(M[m][k][L == l].mean()) for l in (3, 4, 5)}, "L45": float(M[m][k][L >= 4].mean()), "all": float(M[m][k].mean())}
    ncand = sum(x["n"] for x in rows[k])
    a["share_of_solutions_right_on_fresh_inputs"] = float(gen[k][cands[k] <= BUDGET].mean())
    a["us_per_candidate"] = 1e6 * sum(x["cpu_end"] for x in rows[k]) / ncand
    a["hidden_runs_per_candidate"] = sum(x.get("hidden", 0) for x in rows[k]) / ncand
    a["curve"] = {str(b): {"L45": float(np.mean(cands[k][L >= 4] <= b)), "all": float(np.mean(cands[k] <= b))} for b in (100, 200, 500, 1000, 2000, 5000, 10000)}
    a["per_seed_L45"] = {str(s): float(M["cand"][k][(L >= 4) & (seed_of == s)].mean()) for s in seeds}
    out["arms"][k] = a
    c, r, t, f = a["cand"], a["runs"], a["time"], a["fresh"]
    say(f"{k:4s} {100*c['L3']:8.1f} {100*c['L4']:8.1f} {100*c['L5']:8.1f} {100*c['L45']:6.1f} {100*c['all']:6.1f} | {100*r['L45']:9.1f} {100*r['all']:6.1f} | {100*t['L45']:9.1f} {100*t['all']:6.1f} | "
        f"{100*f['L45']:10.1f} | {a['us_per_candidate']:7.1f} {a['hidden_runs_per_candidate']:11.2f}  {NAMES[k]}")
say()
long_ = L >= 4
TESTS = [("G1", "Gt", "D", "cand", 0.0, "solved within 10,000 candidates; no function is run on a state's variable"),
         ("G2", "G", "D", "runs", 0.0, "solved within 10,000 function runs (candidates plus functions run for the relations)"),
         ("G3", "G", "E", "cand", -MARGIN, f"solved within 10,000 candidates; generated against hand-written, pass above -{100*MARGIN:.0f} points"),
         ("G4", "G", "D", "time", 0.0, f"solved within {T} s of CPU time"),
         ("G5", "G", "D", "fresh", 0.0, "solved within 10,000 candidates and right on 20 fresh inputs")]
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
DESC = [("E - D (hand-written, as study 20)", "E", "D", "cand", long_), ("G - D", "G", "D", "cand", long_), ("Gg - D", "Gg", "D", "cand", long_),
        ("Gt - E (target only against hand-written)", "Gt", "E", "cand", long_), ("Gg - E (graded against hand-written)", "Gg", "E", "cand", long_),
        ("Gg - G (graded against unchanged generator)", "Gg", "G", "cand", long_), ("G - Gt (what running functions on the variables adds)", "G", "Gt", "cand", long_),
        ("H - E (generated added to hand-written)", "H", "E", "cand", long_),
        ("G - E within 10,000 function runs", "G", "E", "runs", long_), ("G - E in time", "G", "E", "time", long_), ("Gt - D in time", "Gt", "D", "time", long_),
        ("Gt - E in time", "Gt", "E", "time", long_), ("E - D in time", "E", "D", "time", long_), ("G - E right on fresh inputs", "G", "E", "fresh", long_),
        ("G - D, all tasks", "G", "D", "cand", allm), ("G - E, all tasks", "G", "E", "cand", allm), ("G - E, 3 lines", "G", "E", "cand", L == 3),
        ("G - E, 4 lines", "G", "E", "cand", L == 4), ("G - E, 5 lines", "G", "E", "cand", L == 5)]
for what, x, y, m, mask in DESC:
    d = M[m][x].astype(float) - M[m][y].astype(float)
    mean, lo, hi = boot(d, mask)
    out["descriptive"][what] = {"x": float(M[m][x][mask].mean()), "y": float(M[m][y][mask].mean()), "diff": mean, "lo": lo, "hi": hi, "n": int(mask.sum())}
    say(f"  {what}: {100*M[m][x][mask].mean():.1f}% - {100*M[m][y][mask].mean():.1f}% = {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f}), {int(mask.sum())} tasks")
gainE = M["cand"]["E"][long_].mean() - M["cand"]["D"][long_].mean()
for k in ("G", "Gt", "Gg"):
    share = (M["cand"][k][long_].mean() - M["cand"]["D"][long_].mean()) / gainE
    out["descriptive"][f"share of the hand-written gain reached by {k}"] = float(share)
    say(f"  share of the hand-written gain reached by {k}: {100*share:.0f}%")
say()
say("Solved against candidates (4-5 lines / all tasks)")
for k in rows:
    say(f"  {k:3s} " + "  ".join(f"{int(b):>6,}: {100*v['L45']:4.1f} / {100*v['all']:4.1f}" for b, v in out["arms"][k]["curve"].items()))
say()
say("Per seed, 4-5 lines, solved within 10,000 candidates: " + "; ".join(f"seed {s}: " + ", ".join(f"{k} {100*out['arms'][k]['per_seed_L45'][str(s)]:.1f}" for k in rows) for s in seeds))
say("Share of solutions right on 20 fresh inputs: " + ", ".join(f"{k} {100*out['arms'][k]['share_of_solutions_right_on_fresh_inputs']:.1f}%" for k in rows))
say("Solutions re-executed: " + ", ".join(f"{k} {sum(x['prog'] is not None for x in v)}" for k, v in rows.items()) + f"; total {sum(sum(x['prog'] is not None for x in v) for v in rows.values())}")
suffix = "" if tag == "test" else f"_{tag}"
json.dump(out, open(f"{RES}/summary_study21{suffix}.json", "w"), indent=1)
open(f"{RES}/analysis_study21{suffix}_output.txt", "w").write("\n".join(lines) + "\n")
