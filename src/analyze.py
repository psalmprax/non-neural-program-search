"""Aggregate the confirmatory runs, apply the pre-registered rule, print tables, save summary.json."""
import paths  # results are read from and written to ../results
import glob
import json

import numpy as np

BUD = [1, 3, 10, 30, 100, 300, 1000, 3000]
METHODS = ["blind", "nonneg_chain", "born_tn", "neural_mlp"]
rng = np.random.default_rng(0)
summary = {"main": {}, "boot": {}}


def rate(c, b):
    return float(np.mean((c > 0) & (c <= b)))


for regime in ("idiom", "uniform"):
    files = sorted(glob.glob(f"results_main_{regime}_*.json"))
    if not files:
        continue
    runs = [json.load(open(f)) for f in files]
    c = {m: np.concatenate([[x if x is not None else -1 for x in r["methods"][m]["cands"]] for r in runs])
         for m in METHODS}
    bits = {m: np.concatenate([r["methods"][m]["bits"] for r in runs]) for m in METHODS}
    ref_len = np.concatenate([r["ref_len"] for r in runs])
    seen = np.concatenate([r["ref_seen_in_train"] for r in runs])
    n = len(ref_len)
    S = {"n_tasks": n, "seeds": [r["seed"] for r in runs], "methods": {}}
    print(f"\n=== {regime}: {n} test tasks over seeds {S['seeds']} ===")
    print(f"{'method':14s} {'bits':>6s} " + " ".join(f"@{b:<5d}" for b in BUD) + "  median  train_s  us/cand  params")
    for m in METHODS:
        prof = [rate(c[m], b) for b in BUD]
        med = float(np.median(np.where(c[m] > 0, c[m], 3000)))
        tr = float(np.mean([r["methods"][m]["train_s"] for r in runs]))
        us = float(np.mean([r["methods"][m]["us_per_candidate"] for r in runs]))
        S["methods"][m] = {"bits_per_program": float(bits[m].mean()), "solved_at": dict(zip(map(str, BUD), prof)),
                           "median_candidates": med, "train_s": tr, "us_per_candidate": us,
                           "params": runs[0]["methods"][m]["params"]}
        print(f"{m:14s} {bits[m].mean():6.2f} " + " ".join(f"{100*p:5.1f}%" for p in prof)
              + f"  {med:6.0f}  {tr:7.1f}  {us:7.1f}  {runs[0]['methods'][m]['params']}")

    def gain(idx, b=1000, a="born_tn"):
        bl, tn, nn = rate(c["blind"][idx], b), rate(c[a][idx], b), rate(c["neural_mlp"][idx], b)
        return (tn - bl) / (nn - bl) if nn > bl else float("nan")
    allidx = np.arange(n)
    boots = [gain(rng.integers(0, n, n)) for _ in range(4000)]
    per_seed = [gain(np.arange(i * 300, (i + 1) * 300)) for i in range(len(runs))]
    S["G_1000"] = {"point": gain(allidx), "ci95": [float(np.nanpercentile(boots, 2.5)), float(np.nanpercentile(boots, 97.5))],
                   "per_seed": per_seed}
    S["G_other_budgets"] = {str(b): gain(allidx, b) for b in (100, 300, 3000)}
    S["G_1000_nonneg"] = gain(allidx, a="nonneg_chain")
    print(f"guidance gain G at 1000 candidates: {S['G_1000']['point']:.3f}  (95% bootstrap CI "
          f"{S['G_1000']['ci95'][0]:.3f}-{S['G_1000']['ci95'][1]:.3f}; per seed {[round(x, 3) for x in per_seed]})")
    print("G at 100 / 300 / 3000:", {k: round(v, 3) for k, v in S["G_other_budgets"].items()},
          "| non-negative chain G at 1000:", round(S["G_1000_nonneg"], 3))
    # paired difference born vs nonneg at 1000 (interference ablation)
    d = ((c["born_tn"] > 0) & (c["born_tn"] <= 1000)).astype(float) - ((c["nonneg_chain"] > 0) & (c["nonneg_chain"] <= 1000))
    bd = [d[rng.integers(0, n, n)].mean() for _ in range(4000)]
    S["born_minus_nonneg_at_1000"] = {"point": float(d.mean()), "ci95": [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))]}
    print(f"interference ablation (born - nonneg solve rate at 1000): {100*d.mean():+.1f} pts "
          f"(CI {100*np.percentile(bd, 2.5):+.1f} to {100*np.percentile(bd, 97.5):+.1f})")
    S["by_ref_len"] = {}
    print("solved within 1000 by reference program length (blind / nonneg / born / neural):")
    for L in range(1, 6):
        idx = ref_len == L
        row = [rate(c[m][idx], 1000) for m in METHODS]
        S["by_ref_len"][str(L)] = {"n": int(idx.sum()), **dict(zip(METHODS, row))}
        print(f"   length {L} (n={idx.sum():3d}): " + " / ".join(f"{100*x:5.1f}%" for x in row))
    S["by_seen"] = {}
    for tag, idx in (("reference program seen in training", seen), ("novel reference program", ~seen)):
        row = [rate(c[m][idx], 1000) for m in METHODS]
        S["by_seen"][tag] = {"n": int(idx.sum()), **dict(zip(METHODS, row))}
        print(f"   {tag} (n={idx.sum()}): " + " / ".join(f"{100*x:5.1f}%" for x in row))
    summary["main"][regime] = S

if len(summary["main"]) == 2:
    gs = [summary["main"][r]["G_1000"]["point"] for r in ("idiom", "uniform")]
    verdict = "PASS" if min(gs) >= 0.90 else ("FAIL" if min(gs) < 0.50 else "PARTIAL")
    summary["verdict"] = {"rule": "PASS if G>=0.90 in both regimes; FAIL if G<0.50 in either; else PARTIAL",
                          "G": dict(zip(("idiom", "uniform"), gs)), "result": verdict}
    print(f"\nPRE-REGISTERED VERDICT: {verdict}  (G idiom {gs[0]:.3f}, G uniform {gs[1]:.3f})")

boot = {}
for f in sorted(glob.glob("results_boot_*.json")):
    r = json.load(open(f))
    boot.setdefault((r["regime"], r["kind"]), []).append(r)
for regime in ("idiom", "uniform"):
    rs = {k: sorted(boot.get((regime, k), []), key=lambda r: r["seed"]) for k in ("born_tn", "neural_mlp")}
    if not rs["born_tn"]:
        continue
    print(f"\n=== self-improvement loop, {regime}: solved of {rs['born_tn'][0]['n_pool']} after each round "
          f"(round 0 = blind, 300 candidates per task per round) ===")
    entry = {"seeds": [r["seed"] for r in rs["born_tn"]]}
    blind = np.array([r["blind_same_budget_curve"] for r in rs["born_tn"]])
    rows = {"blind, same cumulative budget": blind}
    for k in ("born_tn", "neural_mlp"):
        rows[k + " loop"] = np.array([r["curve"] for r in rs[k]])
    for name, arr in rows.items():
        entry[name] = {"per_seed": arr.tolist(), "mean": arr.mean(0).round(1).tolist()}
        print(f"  {name:30s} mean {arr.mean(0).round(1).tolist()}  final per seed {arr[:, -1].tolist()}")
    summary["boot"][regime] = entry
json.dump(summary, open("summary.json", "w"), indent=1)
