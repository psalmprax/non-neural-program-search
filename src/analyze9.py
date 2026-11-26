"""Ninth study: hybrid guides at 200 operations (T1) and matching on generated features (T2).
Pairs task by task with study 6 (run6.py) and study 8 (matching) on seeds 3-5. Writes summary9.json."""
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
    print(f"   {label}: {100*d.mean():+.1f} pts (95% CI {100*ci[0]:+.1f} to {100*ci[1]:+.1f}); wins {int((d>0).sum())}, losses {int((d<0).sum())}")
    return {"point": float(d.mean()), "ci95": ci}


H = "prod(tt_drop,match,0.25)"
NH = "prod(nn_drop,match,0.25)"
t1 = []
for cold in (False, True):
    sfx = "_cold" if cold else ""
    f9 = [f"results9_K200_{s}{sfx}.json" for s in (3, 4, 5)]
    f6 = [f"results6_K200_{s}{sfx}.json" for s in (3, 4, 5)]
    f8 = [f"results6_K200_{s}{sfx}_match.json" for s in (3, 4, 5)]
    if not all(os.path.exists(f) for f in f9 + f6 + f8):
        print(f"200 operations{sfx}: missing, skipped")
        continue
    r9, r6, r8 = ([json.load(open(f)) for f in fs] for fs in (f9, f6, f8))
    if not all(H in r["results"] and NH in r["results"] for r in r9):
        print(f"200 operations{sfx}: unfinished, skipped")
        continue
    for a, b, c in zip(r9, r6, r8):
        assert a["ref_len"] == b["ref_len"] == c["ref_len"]
    C = {}
    for k in ("tt_drop", H, "nn_drop", NH):
        C[k] = arr(sum((r["results"][k]["cands"] for r in r9), []))
    for k in ("blind", "perop", "rank", "tt", "nn_id", "nn_desc"):
        C[k] = arr(sum((r["results"][k]["cands"] for r in r6), []))
    C["match"] = arr(sum((r["results"]["match:beta=0.5"]["cands"] for r in r8), []))
    key = f"K200{sfx}"
    T = {"solved1000": {k: float(ok(v).mean()) for k, v in C.items()}, "solved100": {k: float(ok(v, 100).mean()) for k, v in C.items()}}
    print(f"\n=== 200 operations{' (40 unseen in training)' if cold else ', all trained'}: 900 tasks ===")
    for k, v in C.items():
        print(f"  {k:28s} @100 {100*ok(v,100).mean():5.1f}%  @1000 {100*ok(v).mean():5.1f}%")
    T["T1_hybrid_minus_nn_desc"] = d = diff(C[H], C["nn_desc"], "T1 hybrid (tensor train x matching) - neural net with descriptions")
    t1.append(d)
    T["hybrid_minus_tt"] = diff(C[H], C["tt"], "   hybrid - tensor train of study 6")
    T["tt_drop_minus_tt"] = diff(C["tt_drop"], C["tt"], "   id dropout - study-6 tensor train")
    T["hybrid_minus_neural_hybrid"] = diff(C[H], C[NH], "   hybrid - the same hybrid with the neural net (fairness check)")
    T["hybrid_minus_best_neural"] = diff(C[H], C["nn_id" if not cold else "nn_desc"], "   hybrid - best study-6 neural net in this setting")
    T["hybrid_minus_perop"] = diff(C[H], C["perop"], "   hybrid - per-operation trees")
    S[key] = T
if len(t1) == 2:
    v = "PASS" if all(d["point"] >= 0 and d["ci95"][0] > -0.02 for d in t1) else ("FAIL" if any(d["point"] < -0.02 for d in t1) else "INCONCLUSIVE")
    S["T1_verdict"] = v
    print(f"\n-> T1: {v}")

gf = [f"results9_K200_{s}_cold_gen.json" for s in (3, 4, 5)]
mf = [f"results6_K200_{s}_cold_match.json" for s in (3, 4, 5)]
if all(os.path.exists(f) for f in gf + mf):
    g = [json.load(open(f)) for f in gf]
    m = [json.load(open(f)) for f in mf]
    for a, b in zip(g, m):
        assert a["ref_len"] == b["ref_len"]
    cg = arr(sum((r["results"]["matchgen"]["cands"] for r in g), []))
    cm = arr(sum((r["results"]["match:beta=0.5"]["cands"] for r in m), []))
    cb = arr(sum((r["results"]["blind"]["cands"] for r in m), []))
    print(f"\n=== T2: matching on generated features, 200 operations, 40 unseen: generated {100*ok(cg).mean():.1f}%, hand-written {100*ok(cm).mean():.1f}%, blind {100*ok(cb).mean():.1f}% ===")
    d = diff(cg, cm, "T2 generated - hand-written features")
    S["T2"] = {"generated": float(ok(cg).mean()), "hand": float(ok(cm).mean()), "blind": float(ok(cb).mean()), "diff": d,
               "generated_minus_blind": diff(cg, cb, "   generated - blind")}
    S["T2_verdict"] = "PASS" if d["ci95"][0] > -0.02 else "FAIL"
    print(f"-> T2: {S['T2_verdict']}")
json.dump(S, open("summary9.json", "w"), indent=1)
