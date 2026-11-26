"""Sixth study: policies over many operations. Tests S1-S3 (fixed in advance), writes summary6.json."""
import paths  # results are read from and written to ../results
import json, os

import numpy as np

rng = np.random.default_rng(0)
SEEDS = (3, 4, 5)
ARMS = [("blind", "blind search"), ("perop", "per-operation trees"), ("rank", "ranking trees (description + id)"),
        ("tt", "tensor train (description + id)"), ("nn_id", "neural net (id only)"), ("nn_desc", "neural net (description + id)")]
S = {}


def arr(c):
    return np.array([x if x is not None else -1 for x in c])


def ok(c, b=1000):
    return ((c > 0) & (c <= b)).astype(float)


def diff(a, b, label, budget=1000):
    d = ok(a, budget) - ok(b, budget)
    v = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(4000)]
    ci = [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    print(f"   {label}: {100*d.mean():+.1f} pts (95% CI {100*ci[0]:+.1f} to {100*ci[1]:+.1f}); wins {int((d>0).sum())}, losses {int((d<0).sum())} of {len(d)}")
    return {"point": float(d.mean()), "ci95": ci}


def load(K, cold):
    files = [f"results6_K{K}_{s}{'_cold' if cold else ''}.json" for s in SEEDS]
    if not all(os.path.exists(f) for f in files):
        return None
    runs = [json.load(open(f)) for f in files]
    if not all(all(a in r["results"] for a, _ in ARMS) for r in runs):
        return None
    C = {a: arr(sum((r["results"][a]["cands"] for r in runs), [])) for a, _ in ARMS}
    cost = {a: {"fit_s": float(np.mean([r["results"][a]["fit_s"] for r in runs])),
                "search_us_per_candidate": float(1e6 * sum(r["results"][a]["search_s"] for r in runs)
                                                 / sum(sum(min(c, 1000) if c else 1000 for c in r["results"][a]["cands"]) for r in runs))}
            for a, _ in ARMS}
    return runs, C, np.concatenate([r["ref_len"] for r in runs]), cost


curve = {}
for K, cold in ((24, False), (100, False), (200, False), (200, True)):
    got = load(K, cold)
    key = f"K{K}{'_cold' if cold else ''}"
    if got is None:
        print(f"\n=== {key}: results missing, skipped ===")
        continue
    runs, C, L, cost = got
    T = {"table": {}, "cost": cost}
    print(f"\n=== {K} operations{', cold start (' + str(len(runs[0]['held_out'])) + ' held out)' if cold else ''}: {len(L)} test tasks, seeds {list(SEEDS)} ===")
    for a, name in ARMS:
        T["table"][a] = {"solved100": float(ok(C[a], 100).mean()), "solved1000": float(ok(C[a]).mean()), "len3_4": float(ok(C[a])[L >= 3].mean())}
        print(f"  {name:36s} @100 {100*ok(C[a],100).mean():5.1f}%  @1000 {100*ok(C[a]).mean():5.1f}%  (3-4 steps {100*ok(C[a])[L>=3].mean():5.1f}%)"
              f"  fit {cost[a]['fit_s']:4.0f}s  search {cost[a]['search_us_per_candidate']:5.0f} us/candidate")
        curve.setdefault(a, {})[key] = T["table"][a]["solved1000"]
    T["tt_minus_perop"] = diff(C["tt"], C["perop"], "tensor train - per-operation trees")
    T["rank_minus_perop"] = diff(C["rank"], C["perop"], "ranking trees - per-operation trees")
    T["tt_minus_nn_desc"] = diff(C["tt"], C["nn_desc"], "tensor train - neural net (both with descriptions)")
    T["tt_minus_nn_id"] = diff(C["tt"], C["nn_id"], "tensor train - neural net (id only)")
    T["nn_desc_minus_nn_id"] = diff(C["nn_desc"], C["nn_id"], "neural net: descriptions - id only")
    T["perop_minus_nn_id"] = diff(C["perop"], C["nn_id"], "per-operation trees - neural net (id only)")
    if K >= 100:
        T["tt_minus_perop_100"] = diff(C["tt"], C["perop"], "tensor train - per-operation trees, 100 candidates", 100)
    S[key] = T

if "K200" in S and "K200_cold" in S:
    s1 = S["K200"]["tt_minus_perop"]
    s2 = S["K200_cold"]["tt_minus_perop"]
    s3 = [S["K200"]["tt_minus_nn_desc"], S["K200_cold"]["tt_minus_nn_desc"]]
    v1 = "PASS" if s1["ci95"][0] > 0 else "FAIL"
    v2 = "PASS" if s2["ci95"][0] > 0 else "FAIL"
    v3 = "PASS" if all(x["ci95"][0] > -0.02 for x in s3) else ("FAIL" if any(x["point"] < -0.02 for x in s3) else "INCONCLUSIVE")
    S["verdicts"] = {"S1": v1, "S2": v2, "S3": v3}
    print(f"\nS1 (sharing helps at 200 operations): {v1}   S2 (new operations): {v2}   S3 (tensor train vs neural, like for like): {v3}")
S["curve_solved1000"] = curve
json.dump(S, open("summary6.json", "w"), indent=1)
