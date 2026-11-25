"""Third study: aggregate everything, test the stated hypotheses, write summary3.json."""
import paths  # results are read from and written to ../results
import glob, json, os
import numpy as np

rng = np.random.default_rng(0)
S = {}


def arr(c):
    return np.array([x if x is not None else -1 for x in c])


def ok(c, b=1000):
    return ((c > 0) & (c <= b)).astype(float)


def ci(f, n, reps=4000):
    v = [f(rng.integers(0, n, n)) for _ in range(reps)]
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]


def diff(a, b, label, budget=1000):
    d = ok(a, budget) - ok(b, budget)
    c = ci(lambda i: d[i].mean(), len(d))
    print(f"   {label}: {100*d.mean():+.1f} pts (95% CI {100*c[0]:+.1f} to {100*c[1]:+.1f})")
    return {"point": float(d.mean()), "ci95": c}


def gain(m, nn, bl):
    f = lambda i: (ok(m[i]).mean() - ok(bl[i]).mean()) / (ok(nn[i]).mean() - ok(bl[i]).mean())
    n = len(m)
    return float(f(np.arange(n))), ci(f, n)


def load(pattern, key_filter=None):
    runs = [json.load(open(f)) for f in sorted(glob.glob(pattern))]
    keys = [k for k in runs[0]["results"] if all(k in r["results"] for r in runs)] if runs else []
    return runs, {k: arr(sum((r["results"][k]["cands"] for r in runs), [])) for k in keys}


# ------------------------------------------------------------------ A. loop language
runs, c = load("results3_reglang_[678].json")
if runs:
    L = np.concatenate([r["ref_len"] for r in runs])
    print(f"\n=== A. loop language (RegLang): {len(L)} test tasks, seeds {[r['seed'] for r in runs]} ===")
    A = {"table": {}}
    rr, cr = load("results3_raw_reglang_[678].json")
    if rr and len(rr) == len(runs):
        c.update(cr)
    lk, cl = load("results3_reglook_[678].json")
    if lk and len(lk) == len(runs):
        c.update(cl)
    for k, v in c.items():
        fit = np.mean([r["results"][k]["fit_s"] for r in (rr if k.startswith("raw") else (lk if k.endswith("lookahead") else runs))])
        A["table"][k] = {"solved100": float(ok(v, 100).mean()), "solved1000": float(ok(v).mean()),
                         "by_len": {str(n): float(ok(v)[L == n].mean()) for n in (3, 4, 5)}, "fit_s": float(fit)}
        print(f"  {k:24s} @100 {100*ok(v,100).mean():5.1f}%  @1000 {100*ok(v).mean():5.1f}%  len3/4/5 "
              + "/".join(f"{100*ok(v)[L==n].mean():.0f}" for n in (3, 4, 5)) + f"  fit {fit:.0f}s")
    A["A1_trace_minus_prefix_boosted"] = diff(c["trace/boosted_trees"], c["prefix/boosted_trees"], "A1 trace - prefix, boosted trees")
    A["A1_trace_minus_prefix_neural"] = diff(c["trace/neural_mlp"], c["prefix/neural_mlp"], "   trace - prefix, neural")
    g, gc = gain(c["trace/boosted_trees"], c["trace/neural_mlp"], c["blind"])
    A["A2_G_boosted_vs_neural_trace"] = {"G": g, "ci95": gc}
    print(f"   A2 boosted trees vs neural on trace features: G = {g:.3f} (CI {gc[0]:.3f}-{gc[1]:.3f})")
    A["boosted_minus_neural_trace"] = diff(c["trace/boosted_trees"], c["trace/neural_mlp"], "   boosted - neural, trace features")
    if "raw/deepsets" in c:
        A["raw_deepsets_minus_trace_boosted"] = diff(c["raw/deepsets"], c["trace/boosted_trees"], "D  raw DeepSets - trace-feature boosted trees")
        g, gc = gain(c["raw/deepsets"], c["trace/boosted_trees"], c["blind"])
        A["D2_G_raw_deepsets_vs_features"] = {"G": g, "ci95": gc}
        print(f"   D2 raw DeepSets vs feature-based boosted trees: G = {g:.3f} (CI {gc[0]:.3f}-{gc[1]:.3f})")
    r6 = [r for r in rr if "raw/boosted_trees" in r["results"]]
    if r6:
        a, b = arr(r6[0]["results"]["raw/deepsets"]["cands"]), arr(r6[0]["results"]["raw/boosted_trees"]["cands"])
        print(f"   raw boosted trees (seed {r6[0]['seed']} only): {100*ok(b).mean():.1f}% vs raw DeepSets {100*ok(a).mean():.1f}% on the same 300 tasks")
        A["D1_raw_deepsets_minus_raw_boosted_one_seed"] = diff(a, b, "D1 raw DeepSets - raw boosted trees (one seed)")
    if "trace/lookahead" in c:
        A["C_lookahead_minus_trace_boosted_1000"] = diff(c["trace/lookahead"], c["trace/boosted_trees"], "C  look-ahead - forward, trace features, 1000 candidates")
        A["C_lookahead_minus_trace_boosted_100"] = diff(c["trace/lookahead"], c["trace/boosted_trees"], "   look-ahead - forward, 100 candidates", 100)
        A["lookahead_minus_raw_deepsets"] = diff(c["trace/lookahead"], c["raw/deepsets"], "   look-ahead (features) - raw DeepSets") if "raw/deepsets" in c else None
        tl = float(sum(sum(r["results"]["trace/lookahead"]["secs"]) for r in lk))
        tf = float(sum(r["results"]["trace/boosted_trees"]["search_s"] for r in runs))
        A["search_seconds"] = {"lookahead": tl, "forward_trace_boosted": tf}
        print(f"   search time over all tasks: look-ahead {tl:.0f}s, forward boosted trees {tf:.0f}s")
    S["A_reglang"] = A

# ------------------------------------------------------------------ B, C, D on the list language
for ML in (7, 5):
    runs, c = load(f"results3_list_L{ML}_[678].json")
    if not runs:
        continue
    L = np.concatenate([r["ref_len"] for r in runs])
    bl = [json.load(open(f)) for f in sorted(glob.glob(f"results3_blind_L{ML}_[678].json"))]
    blind = arr(sum((b["cands"] for b in bl), [])) if len(bl) == len(runs) else None
    T = {"table": {}}
    print(f"\n=== list language, programs up to {ML} steps (uniform): {len(L)} test tasks, seeds {[r['seed'] for r in runs]} ===")
    rawpat = f"results3_raw_list_[678]{'_L7' if ML == 7 else ''}.json"
    rr, cr = load(rawpat)
    if rr and len(rr) == len(runs):
        c.update(cr)
    if blind is not None:
        c["blind"] = blind
    for k, v in c.items():
        src = rr if k.startswith("raw") else runs
        fit = np.mean([r["results"][k].get("fit_s", 0) for r in src]) if k != "blind" else 0
        T["table"][k] = {"solved100": float(ok(v, 100).mean()), "solved1000": float(ok(v).mean()), "long": float(ok(v)[L >= 5].mean()), "fit_s": float(fit)}
        print(f"  {k:22s} @100 {100*ok(v,100).mean():5.1f}%  @1000 {100*ok(v).mean():5.1f}%  (5+ steps: {100*ok(v)[L>=5].mean():.1f}%)  fit {fit:.0f}s")
    if "bidirectional" in c:
        T["B_bidir_minus_forward_1000"] = diff(c["bidirectional"], c["forward"], "B  bidirectional - forward, 1000 candidates")
        T["B_bidir_minus_forward_100"] = diff(c["bidirectional"], c["forward"], "   bidirectional - forward, 100 candidates", 100)
    if "lookahead" in c:
        T["C_look_minus_forward_1000"] = diff(c["lookahead"], c["forward"], "C  look-ahead - forward, 1000 candidates")
        T["C_look_minus_forward_100"] = diff(c["lookahead"], c["forward"], "   look-ahead - forward, 100 candidates", 100)
        ex = {k: np.concatenate([r["results"][k]["execs"] for r in runs]) for k in ("forward_6000", "lookahead")}
        se = {k: np.concatenate([r["results"][k]["secs"] for r in runs]) for k in ("forward_6000", "lookahead")}
        sol = {k: c[k] > 0 for k in ("forward_6000", "lookahead")}
        T["C_by_executions"], T["C_by_seconds"] = {}, {}
        print("   solved within E primitive executions (forward policy / look-ahead):")
        for E in (100, 1000, 6000, 24000):
            f = float(np.mean(sol["forward_6000"] & (ex["forward_6000"] <= E))) if E <= 6000 else None
            l = float(np.mean(sol["lookahead"] & (ex["lookahead"] <= E)))
            T["C_by_executions"][str(E)] = {"forward": f, "lookahead": l}
            print(f"      E={E:6d}: " + (f"{100*f:5.1f}%" if f is not None else "  n/a ") + f" / {100*l:5.1f}%")
        print("   solved within T seconds per task (forward policy with 6000-candidate budget / look-ahead):")
        for Tm in (0.05, 0.2, 1.0, 3.0):
            f = float(np.mean(sol["forward_6000"] & (se["forward_6000"] <= Tm)))
            l = float(np.mean(sol["lookahead"] & (se["lookahead"] <= Tm)))
            T["C_by_seconds"][str(Tm)] = {"forward": f, "lookahead": l}
            print(f"      T={Tm:5.2f}s: {100*f:5.1f}% / {100*l:5.1f}%")
        T["C_final"] = {"forward_6000_solved": float(sol["forward_6000"].mean()), "lookahead_solved": float(sol["lookahead"].mean()),
                        "forward_6000_total_s": float(se["forward_6000"].sum()), "lookahead_total_s": float(se["lookahead"].sum())}
        print(f"   totals: forward(6000) solved {100*sol['forward_6000'].mean():.1f}% in {se['forward_6000'].sum():.0f}s; "
              f"look-ahead(1000) solved {100*sol['lookahead'].mean():.1f}% in {se['lookahead'].sum():.0f}s")
    if "raw/deepsets" in c:
        if "raw/boosted_trees" in c:
            T["D1_deepsets_minus_raw_boosted"] = diff(c["raw/deepsets"], c["raw/boosted_trees"], "D1 raw DeepSets - raw boosted trees")
        T["D_deepsets_minus_feature_forward"] = diff(c["raw/deepsets"], c["forward"], "   raw DeepSets - feature-based boosted trees (forward)")
        if blind is not None:
            g, gc = gain(c["raw/deepsets"], c["forward"], blind)
            T["D2_G_deepsets_vs_features"] = {"G": g, "ci95": gc}
            print(f"   D2 raw DeepSets vs feature-based boosted trees: G = {g:.3f} (CI {gc[0]:.3f}-{gc[1]:.3f})")
        if "lookahead" in c:
            T["lookahead_minus_deepsets"] = diff(c["lookahead"], c["raw/deepsets"], "   look-ahead (features) - raw DeepSets")
    one = [r for r in rr if "raw/onehot_mlp" in r["results"]]
    if one:
        a = {k: arr(one[0]["results"][k]["cands"]) for k in ("raw/onehot_mlp", "raw/boosted_trees", "raw/deepsets")}
        T["raw_one_seed"] = {k: float(ok(v).mean()) for k, v in a.items()}
        print(f"   seed {one[0]['seed']} only, raw inputs: plain one-hot MLP {100*ok(a['raw/onehot_mlp']).mean():.1f}%, boosted trees "
              f"{100*ok(a['raw/boosted_trees']).mean():.1f}%, DeepSets {100*ok(a['raw/deepsets']).mean():.1f}%")
    S[f"list_L{ML}"] = T

# ------------------------------------------------------------------ E. constraint solver
if os.path.exists("results3_z3.json"):
    z = json.load(open("results3_z3.json"))
    n = len(z["z3"])
    L = np.array(z["ref_len"][:n])
    print(f"\n=== E. constraint solver, first {n} test tasks (uniform, 5 steps, seed 6), {z['limit']:.0f}s limit per task ===")
    E = {}
    for k in ("z3", "blind_complete"):
        sol = np.array([r["solved"] for r in z[k]])
        sec = np.array([r["secs"] for r in z[k]])
        E[k] = {"solved": float(sol.mean()), "median_s_solved": float(np.median(sec[sol])) if sol.any() else None, "total_s": float(sec.sum()),
                "by_len": {str(m): float(sol[L == m].mean()) for m in range(1, 6) if np.any(L == m)}}
        print(f"  {k:16s} solved {100*sol.mean():5.1f}%  median time when solved {E[k]['median_s_solved']:.2f}s  total {sec.sum():.0f}s  by length "
              + " ".join(f"{m}:{100*sol[L==m].mean():.0f}%" for m in range(1, 6) if np.any(L == m)))
    f6 = "results3_list_L5_6.json"
    if os.path.exists(f6):
        r = json.load(open(f6))["results"]
        for k in ("forward_6000", "lookahead"):
            if k in r:
                cc, sec = arr(r[k]["cands"][:n]), np.array(r[k]["secs"][:n])
                E[k] = {"solved": float((cc > 0).mean()), "median_s_solved": float(np.median(sec[cc > 0])), "total_s": float(sec.sum())}
                print(f"  {k:16s} solved {100*(cc>0).mean():5.1f}%  median time when solved {np.median(sec[cc>0]):.3f}s  total {sec.sum():.0f}s  (same tasks, learned guidance)")
    S["E_solver"] = E
json.dump(S, open("summary3.json", "w"), indent=1)
