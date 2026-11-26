"""Eighth study: a guide that needs no training (description matching). Tests Z1 and Z2 (fixed in
advance), writes summary8.json. Pairs with the study-6 test tasks (seeds 3-5) and the study-7 pools 10-14."""
import paths  # results are read from and written to ../results
import json, os

import numpy as np

rng = np.random.default_rng(0)
S = {}


def arr(c):
    return np.array([x if x is not None else -1 for x in c])


def ok(c, b=1000):
    return ((c > 0) & (c <= b)).astype(float)


def diff(a, b, label, budget=1000):
    d = ok(a, budget) - ok(b, budget)
    v = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(4000)]
    ci = [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    print(f"   {label}: {100*d.mean():+.1f} pts (95% CI {100*ci[0]:+.1f} to {100*ci[1]:+.1f})")
    return {"point": float(d.mean()), "ci95": ci}


# ------------------------------------------------------------------ Z1: zero-shot search on the study-6 test tasks
z1 = []
print("=== Z1: matching with no training, study-6 test tasks (seeds 3-5, 900 per setting) ===")
for K, cold in ((24, False), (100, False), (200, False), (200, True)):
    sfx = "_cold" if cold else ""
    mf = [f"results6_K{K}_{s}{sfx}_match.json" for s in (3, 4, 5)]
    tf = [f"results6_K{K}_{s}{sfx}.json" for s in (3, 4, 5)]
    if not all(os.path.exists(f) for f in mf + tf):
        print(f"  K={K}{sfx}: missing, skipped")
        continue
    m = [json.load(open(f)) for f in mf]
    t = [json.load(open(f)) for f in tf]
    if not all(all(a in r["results"] for a in ("blind", "perop", "rank", "tt", "nn_id", "nn_desc")) for r in t):
        print(f"  K={K}{sfx}: study-6 runs not finished, skipped")
        continue
    for a, b in zip(m, t):
        assert a["ref_len"] == b["ref_len"]
    C = {"match": arr(sum((r["results"]["match:beta=0.5"]["cands"] for r in m), []))}
    for arm in ("blind", "perop", "rank", "tt", "nn_id", "nn_desc"):
        C[arm] = arr(sum((r["results"][arm]["cands"] for r in t), []))
    key = f"K{K}{sfx}"
    T = {"solved1000": {k: float(ok(v).mean()) for k, v in C.items()}, "solved100": {k: float(ok(v, 100).mean()) for k, v in C.items()}}
    print(f"  {K} operations{' (cold start)' if cold else ''}: " + ", ".join(f"{k} {100*ok(v).mean():.1f}%" for k, v in C.items()))
    T["match_minus_blind"] = diff(C["match"], C["blind"], "matching - blind")
    z1.append(T["match_minus_blind"]["ci95"][0] > 0)
    T["match_minus_perop"] = diff(C["match"], C["perop"], "matching - per-operation trees (trained)")
    if cold:
        z1.append(T["match_minus_perop"]["ci95"][0] > 0)
    S[f"Z1_{key}"] = T
if len(z1) == 5:
    S["Z1_verdict"] = "PASS" if all(z1) else "FAIL"
    print(f"  -> Z1: {S['Z1_verdict']}")

# ------------------------------------------------------------------ Z2: matching as round 0 of the loop
print("\n=== Z2: the loop started from matching instead of blind search (idiom regime, 7 steps, pools 10-14) ===")
pools = (10, 11, 12, 13, 14)
fs = [(f"results7_loop_idiom_L7_{s}.json", f"results7_loop_idiom_L7_{s}_m0.json") for s in pools]
if all(os.path.exists(a) and os.path.exists(b) for a, b in fs):
    base = [json.load(open(a)) for a, _ in fs]
    m0 = [json.load(open(b)) for _, b in fs]
    area = lambda c: float(np.mean(c[1:]))
    T = {}
    for new, old in (("L_tree+m0", "L_tree"), ("L_tt+m0", "L_tt"), ("P_tree+m0", "P_tree")):
        cn = np.array([r["arms"][new]["curve"] for r in m0])
        co = np.array([r["arms"][old]["curve"] for r in base])
        da = [area(a) - area(b) for a, b in zip(cn, co)]
        df = [int(a[-1] - b[-1]) for a, b in zip(cn, co)]
        T[new] = {"curve": cn.mean(0).tolist(), "baseline_curve": co.mean(0).tolist(), "area_diff": da, "final_diff": df,
                  "round0": cn[:, 0].tolist(), "round0_blind": co[:, 0].tolist()}
        print(f"  {new:10s} " + " ".join(f"{x:6.1f}" for x in cn.mean(0)) + f"   vs {old:7s} " + " ".join(f"{x:6.1f}" for x in co.mean(0)))
        print(f"     mean over rounds 1-5, per pool {[round(x, 1) for x in da]} (mean {np.mean(da):+.1f}, ahead in {sum(x > 0 for x in da)} of 5); "
              f"end of loop {df} (mean {np.mean(df):+.1f})")
    print(f"  round 0: matching {T['L_tree+m0']['round0']} against blind {T['L_tree+m0']['round0_blind']}")
    S["Z2"] = T
    S["Z2_verdict"] = "PASS" if all(x > 0 for x in T["L_tree+m0"]["area_diff"]) else ("FAIL" if np.mean(T["L_tree+m0"]["area_diff"]) <= 0 else "INCONCLUSIVE")
    print(f"  -> Z2: {S['Z2_verdict']}")
else:
    print("  missing, skipped")
json.dump(S, open("summary8.json", "w"), indent=1)
