"""Second study: aggregate confirmatory runs (fresh seeds), test the pre-registered hypotheses,
aggregate the self-improvement loops, write summary2.json."""
import paths  # results are read from and written to ../results
import glob
import json

import numpy as np

rng = np.random.default_rng(0)
S = {"main": {}, "hyp": {}, "boot": {}}
C = {}


def ok(c, b=1000):
    return ((c > 0) & (c <= b)).astype(float)


def boot_ci(f, n, reps=4000):
    v = [f(rng.integers(0, n, n)) for _ in range(reps)]
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]


for regime in ("idiom", "uniform"):
    runs = [json.load(open(f)) for f in sorted(glob.glob(f"results2_{regime}_*.json"))]
    if not runs:
        continue
    keys = [k for k in runs[0]["results"] if all(k in r["results"] for r in runs)]
    one_seed = [k for k in runs[0]["results"] if k not in keys]
    c = {k: np.concatenate([[x if x is not None else -1 for x in r["results"][k]["cands"]] for r in runs]) for k in keys}
    ch = [json.load(open(f)) for f in sorted(glob.glob(f"results2_chain_{regime}_*.json"))]
    if len(ch) == len(runs):                                  # first study's Born chain, re-run on these seeds
        c["prefix/born_chain_study1"] = np.concatenate([[x if x is not None else -1 for x in r["cands"]] for r in ch])
        keys = ["prefix/born_chain_study1"] + keys
        for r, q in zip(runs, ch):
            r["results"]["prefix/born_chain_study1"] = {"bits": float("nan"), "fit_s": q["fit_s"]}
    C[regime] = c
    n = len(next(iter(c.values())))
    ref_len = np.concatenate([r["ref_len"] for r in runs])
    blind = c["exec_hand/blind"]
    tab = {}
    print(f"\n=== {regime}: {n} test tasks, seeds {[r['seed'] for r in runs]} ===")
    print(f"{'protocol/model':34s} {'@100':>6s} {'@1000':>6s} {'@3000':>6s} {'len5@1000':>9s} {'median':>7s} {'bits':>6s} {'fit_s':>6s}  G vs neural (95% CI)")
    for k in keys:
        proto = k.split("/")[0]
        neural = c[f"{proto}/neural_mlp"]

        def G(idx, k=k, neural=neural):
            b, m, nn = ok(blind[idx]).mean(), ok(c[k][idx]).mean(), ok(neural[idx]).mean()
            return (m - b) / (nn - b) if nn > b else float("nan")
        g = G(np.arange(n))
        ci = boot_ci(G, n) if not k.endswith(("neural_mlp", "blind")) else [float("nan")] * 2
        bits = float(np.mean([r["results"][k]["bits"] for r in runs]))
        fit = float(np.mean([r["results"][k]["fit_s"] for r in runs]))
        med = float(np.median(np.where(c[k] > 0, c[k], 3000)))
        tab[k] = {"solved100": ok(c[k], 100).mean(), "solved1000": ok(c[k]).mean(), "solved3000": ok(c[k], 3000).mean(),
                  "len5_1000": ok(c[k])[ref_len == 5].mean(), "median": med, "bits": bits, "fit_s": fit, "G": g, "G_ci": ci,
                  "G_per_seed": [G(np.arange(i * 300, (i + 1) * 300)) for i in range(len(runs))]}
        gtxt = "" if np.isnan(ci[0]) else f"{g:.3f} ({ci[0]:.3f}-{ci[1]:.3f})"
        print(f"{k:34s} {100*tab[k]['solved100']:5.1f}% {100*tab[k]['solved1000']:5.1f}% {100*tab[k]['solved3000']:5.1f}% "
              f"{100*tab[k]['len5_1000']:8.1f}% {med:7.0f} {bits:6.2f} {fit:6.0f}  {gtxt}")
    for k in one_seed:                                       # secondary variants run on one seed only
        r = runs[0]["results"][k]
        cc = np.array([x if x is not None else -1 for x in r["cands"]])
        proto = k.split("/")[0]
        b0 = ok(np.array([x if x is not None else -1 for x in runs[0]["results"]["exec_hand/blind"]["cands"]])).mean()
        n0 = ok(np.array([x if x is not None else -1 for x in runs[0]["results"][f"{proto}/neural_mlp"]["cands"]])).mean()
        tab[k + " (seed 3 only)"] = {"solved1000": ok(cc).mean(), "bits": r["bits"], "fit_s": r["fit_s"], "G": (ok(cc).mean() - b0) / (n0 - b0)}
        print(f"{k + ' [seed 3 only, n=300]':34s} {'':6s} {100*ok(cc).mean():5.1f}% {'':6s} {'':9s} {'':7s} {r['bits']:6.2f} {r['fit_s']:6.0f}  {tab[k + ' (seed 3 only)']['G']:.3f}")
    S["main"][regime] = tab

    def diff(a, b, label):
        d = ok(c[a]) - ok(c[b])
        ci = boot_ci(lambda idx: d[idx].mean(), n)
        print(f"  paired difference {label}: {100*d.mean():+.1f} pts (95% CI {100*ci[0]:+.1f} to {100*ci[1]:+.1f})")
        return {"point": float(d.mean()), "ci95": ci}
    S["main"][regime]["diffs"] = {
        "grammar_features (boosted both - boosted hand)": diff("exec_both/boosted_trees", "exec_hand/boosted_trees", "grammar features, boosted trees"),
        "best_nonneural_vs_study1_neural (boosted both - prefix mlp)": diff("exec_both/boosted_trees", "prefix/neural_mlp", "best non-neural vs prefix neural"),
        "boosted_both_vs_neural_both": diff("exec_both/boosted_trees", "exec_both/neural_mlp", "boosted trees vs neural, same rich features"),
        "tt_vs_neural_exec_hand": diff("exec_hand/tensor_train", "exec_hand/neural_mlp", "tensor train vs neural, exec/hand"),
        "tt_vs_neural_prefix": diff("prefix/tensor_train", "prefix/neural_mlp", "tensor train vs neural, prefix"),
        "exec_vs_prefix_neural": diff("exec_hand/neural_mlp", "prefix/neural_mlp", "execution-guided vs prefix, neural"),
    }

if len(S["main"]) == 2:
    M = S["main"]

    def both(key, thr=0.90):
        gs = [M[r][key]["G"] for r in ("idiom", "uniform")]
        return {"G": gs, "pass": bool(min(gs) >= thr)}
    H = {
        "H1 tensor train, prefix protocol, G>=0.90": both("prefix/tensor_train"),
        "H2 tensor train, execution-guided, G>=0.90": both("exec_hand/tensor_train"),
        "H3a boosted trees, execution-guided, G>=0.90": both("exec_hand/boosted_trees"),
        "H3b log-linear with conjunctions, execution-guided, G>=0.90": both("exec_hand/loglinear_pairs"),
        "H4a grammar features raise boosted trees (uniform), CI above 0": {
            "diff": M["uniform"]["diffs"]["grammar_features (boosted both - boosted hand)"],
            "pass": bool(M["uniform"]["diffs"]["grammar_features (boosted both - boosted hand)"]["ci95"][0] > 0)},
        "H4b boosted trees vs neural with the same rich features, G>=0.90": both("exec_both/boosted_trees"),
        "H5 best non-neural beats prefix-protocol neural in both regimes, CI above 0": {
            "diff": [M[r]["diffs"]["best_nonneural_vs_study1_neural (boosted both - prefix mlp)"] for r in ("idiom", "uniform")],
            "pass": bool(all(M[r]["diffs"]["best_nonneural_vs_study1_neural (boosted both - prefix mlp)"]["ci95"][0] > 0 for r in ("idiom", "uniform")))},
    }
    S["hyp"] = H
    print("\n=== pre-registered hypotheses ===")
    for k, v in H.items():
        extra = f"G idiom {v['G'][0]:.3f}, uniform {v['G'][1]:.3f}" if "G" in v else ""
        print(f"  {'PASS' if v['pass'] else 'FAIL'}  {k}  {extra}")

boot = {}
for f in sorted(glob.glob("results2_boot_*.json")):
    r = json.load(open(f))
    boot.setdefault((r["regime"], r["kind"]), []).append(r)
for regime in ("idiom", "uniform"):
    kinds = sorted({k for (rg, k) in boot if rg == regime})
    if not kinds:
        continue
    any_runs = sorted(boot[(regime, kinds[0])], key=lambda r: r["seed"])
    blind = np.array([r["blind_same_budget_curve"] for r in any_runs])
    print(f"\n=== self-improvement loop v2, {regime}: mean solved of 1000 after each round/pass (pools {[r['seed'] for r in any_runs]}) ===")
    print(f"  {'blind, same total budget':24s} {blind.mean(0).round(0).astype(int).tolist()}")
    S["boot"][regime] = {"blind": {"mean": blind.mean(0).tolist(), "final": blind[:, -1].tolist()}}
    for k in kinds:
        rs = sorted(boot[(regime, k)], key=lambda r: r["seed"])
        arr = np.array([r["curve"] for r in rs])
        S["boot"][regime][k] = {"mean": arr.mean(0).tolist(), "final": arr[:, -1].tolist(), "seeds": [r["seed"] for r in rs],
                                "secs": float(np.mean([r["total_s"] for r in rs]))}
        print(f"  {k:24s} {arr.mean(0).round(0).astype(int).tolist()}  final per pool {arr[:, -1].tolist()}  ({np.mean([r['total_s'] for r in rs]):.0f}s per run)")
    B = S["boot"][regime]
    if "gbt_both" in B and "mlp_both" in B:
        g = (B["gbt_both"]["mean"][-1] - B["blind"]["mean"][-1]) / (B["mlp_both"]["mean"][-1] - B["blind"]["mean"][-1])
        S["boot"][regime]["H6_gain_ratio_gbt_both_vs_mlp_both"] = g
        print(f"  H6 gain ratio (boosted trees loop vs neural loop, same features): {g:.3f} -> {'PASS' if g >= 0.9 else 'FAIL'}")
json.dump(S, open("summary2.json", "w"), indent=1)
