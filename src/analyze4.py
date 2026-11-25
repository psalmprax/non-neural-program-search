"""Fourth study: automatic feature synthesis against hand-written features, boosted trees on raw
numbers and the raw-number network. Tests the criteria fixed in advance (F1-F4), writes summary4.json."""
import paths  # results are read from and written to ../results
import json, os
from collections import Counter
import numpy as np

rng = np.random.default_rng(0)
SEEDS = (6, 7, 8)
S = {}


def arr(c):
    return np.array([x if x is not None else -1 for x in c])


def ok(c, b=1000):
    return ((c > 0) & (c <= b)).astype(float)


def ci(f, n, reps=4000):
    v = [f(rng.integers(0, n, n)) for _ in range(reps)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def diff(a, b, label, budget=1000, show=True):
    d = ok(a, budget) - ok(b, budget)
    c = ci(lambda i: d[i].mean(), len(d))
    if show:
        print(f"   {label}: {100*d.mean():+.1f} pts (95% CI {100*c[0]:+.1f} to {100*c[1]:+.1f}); wins {int((d>0).sum())}, losses {int((d<0).sum())} of {len(d)}")
    return {"point": float(d.mean()), "ci95": c, "wins": int((d > 0).sum()), "losses": int((d < 0).sum()), "n": int(len(d))}


def cat(runs, key, sub="cands"):
    return arr(sum((r["results"][key][sub] for r in runs), []))


SETTINGS = {
    "list_L5": dict(title="list language, programs up to 5 steps", r4="results4_list_L5_{s}.json", r3="results3_list_L5_{s}.json", hand="forward",
                    raw="results3_raw_list_{s}.json", blind="results3_blind_L5_{s}.json", look=("results3_list_L5_{s}.json", "lookahead")),
    "list_L7": dict(title="list language, programs up to 7 steps", r4="results4_list_L7_{s}.json", r3="results3_list_L7_{s}.json", hand="forward",
                    raw="results3_raw_list_{s}_L7.json", blind="results3_blind_L7_{s}.json", look=("results3_list_L7_{s}.json", "lookahead")),
    "loop": dict(title="loop language", r4="results4_loop_{s}.json", r3="results3_reglang_{s}.json", hand="trace/boosted_trees",
                 raw="results3_raw_reglang_{s}.json", blind=None, look=("results3_reglook_{s}.json", "trace/lookahead")),
}
MAIN, ONE, MINI = "sym:full:1", "full:full:1", "sym:minimal:1"
verdict_F1 = {}
for name, cfg in SETTINGS.items():
    if not all(os.path.exists(cfg["r4"].format(s=s)) for s in SEEDS):
        print(f"\n=== {cfg['title']}: results missing, skipped ===")
        continue
    r4 = [json.load(open(cfg["r4"].format(s=s))) for s in SEEDS]
    r3 = [json.load(open(cfg["r3"].format(s=s))) for s in SEEDS]
    raw = [json.load(open(cfg["raw"].format(s=s))) for s in SEEDS]
    for a, b, c in zip(r4, r3, raw):
        assert a["ref_len"] == b["ref_len"] == c["ref_len"], "test tasks differ from the third study"
    L = np.concatenate([r["ref_len"] for r in r4])
    T = {"n": int(len(L)), "table": {}, "cost": {}}
    print(f"\n=== {cfg['title']}: {len(L)} test tasks, seeds {list(SEEDS)} ===")
    C = {}
    C["blind"] = arr(sum((json.load(open(cfg["blind"].format(s=s)))["cands"] for s in SEEDS), [])) if cfg["blind"] else cat(r3, "blind")
    if all("raw/boosted_trees" in r["results"] for r in raw):
        C["raw numbers, boosted trees"] = cat(raw, "raw/boosted_trees")
    C["hand-written features"] = cat(r3, cfg["hand"])
    keys = [k for k in r4[0]["results"] if k != "hand" and all(k in r["results"] for r in r4)]
    for k in keys:
        C[k] = cat(r4, k)
    C["raw numbers, DeepSets (neural)"] = cat(raw, "raw/deepsets")
    lk = [json.load(open(cfg["look"][0].format(s=s))) for s in SEEDS]
    C["hand-written + look-ahead scorer"] = cat(lk, cfg["look"][1])
    # the hand-written configuration re-run inside this study must reproduce the stored third-study result
    rep = {r["seed"]: r["results"]["hand"]["cands"] == b["results"][cfg["hand"]]["cands"] for r, b in zip(r4, r3) if "hand" in r["results"]}
    T["hand_rerun_identical"] = rep
    print(f"  hand-written features re-run in this study reproduce the third-study result exactly: {rep}")
    for k, v in C.items():
        T["table"][k] = {"solved100": float(ok(v, 100).mean()), "solved1000": float(ok(v).mean()), "long": float(ok(v)[L >= 5].mean())}
        print(f"  {k:34s} @100 {100*ok(v,100).mean():5.1f}%  @1000 {100*ok(v).mean():5.1f}%  (5+ steps: {100*ok(v)[L>=5].mean():.1f}%)")
    H, B = C["hand-written features"], C["blind"]
    g = lambda m: float((ok(m).mean() - ok(B).mean()) / (ok(H).mean() - ok(B).mean()))
    # F1
    T["F1_synth_minus_hand"] = d = diff(C[MAIN], H, "F1 synthesised - hand-written, 1000 candidates")
    T["F1_synth_minus_hand_100"] = diff(C[MAIN], H, "   synthesised - hand-written, 100 candidates", 100)
    T["F1_G"] = g(C[MAIN])
    v = "pass" if d["ci95"][0] > -0.02 else ("fail" if d["point"] < -0.02 else "inconclusive")
    verdict_F1[name] = v
    T["F1_verdict"] = v
    print(f"   -> F1 in this setting: {v.upper()} (share of the hand-written gain over blind search kept: {T['F1_G']:.3f})")
    # F2
    if "raw numbers, boosted trees" in C:
        T["F2_synth_minus_raw_trees"] = diff(C[MAIN], C["raw numbers, boosted trees"], "F2 synthesised - boosted trees on raw numbers")
    else:
        one = [(r, a) for r, a in zip(raw, r4) if "raw/boosted_trees" in r["results"]]
        if one:
            r, a = one[0]
            T["F2_one_seed"] = diff(arr(a["results"][MAIN]["cands"]), arr(r["results"]["raw/boosted_trees"]["cands"]),
                                    f"F2 synthesised - boosted trees on raw numbers (seed {r['seed']} only, 300 tasks)")
    # F3
    D = C["raw numbers, DeepSets (neural)"]
    T["F3_synth_minus_deepsets"] = diff(C[MAIN], D, "F3 synthesised - raw DeepSets")
    if ONE in C:
        T["F3_onesided_minus_deepsets"] = diff(C[ONE], D, "   synthesised one-sided - raw DeepSets")
    T["hand_minus_deepsets"] = diff(H, D, "   (reference) hand-written - raw DeepSets")
    # F4
    if MINI in C:
        T["F4_minimal_minus_fullkit"] = diff(C[MINI], C[MAIN], "F4 cut-down kit - full kit (both sides transformed alike)")
        T["F4_minimal_minus_hand"] = diff(C[MINI], H, "   cut-down kit - hand-written")
    if ONE in C:
        T["onesided_minus_synth"] = diff(C[ONE], C[MAIN], "   one-sided pool - symmetric pool")
        T["onesided_minus_hand"] = diff(C[ONE], H, "   one-sided pool - hand-written")
        T["onesided_minus_hand_100"] = diff(C[ONE], H, "   one-sided pool - hand-written, 100 candidates", 100)
        T["onesided_minus_lookahead"] = diff(C[ONE], C["hand-written + look-ahead scorer"], "   one-sided pool - look-ahead scorer on hand-written features")
    if "full:minimal:1" in C:
        T["F4_minimal_onesided_minus_full_onesided"] = diff(C["full:minimal:1"], C[ONE], "F4 cut-down kit one-sided - full kit one-sided")
        T["F4_minimal_onesided_minus_hand"] = diff(C["full:minimal:1"], H, "   cut-down kit one-sided - hand-written")
    if "sym:full:1:60" in C:
        T["K60_minus_hand"] = diff(C["sym:full:1:60"], H, "   60 synthesised features - hand-written (60 features)")
    # cost
    print("   cost (mean over seeds): build+select / features / us per training row / fit / search us per candidate")
    for k in (["hand"] if all("hand" in r["results"] for r in r4) or "hand" in r4[0]["results"] else []) + keys:
        rr = [r["results"][k] for r in r4 if k in r["results"]]
        used = sum(sum(min(c, 1000) if c is not None else 1000 for c in x["cands"]) for x in rr)
        cost = {"seeds": len(rr), "n_features": float(np.mean([x["cols"] - 3 for x in rr])),
                "select_s": float(np.mean([x["select"]["pool_s"] + x["select"]["select_s"] for x in rr])) if "select" in rr[0] else 0.0,
                "pool": rr[0]["select"]["pool"] if "select" in rr[0] else None,
                "us_per_row": float(1e6 * sum(x["rows_s"] for x in rr) / sum(x["rows"] for x in rr)),
                "fit_s": float(np.mean([x["fit_s"] for x in rr])), "search_us_per_candidate": float(1e6 * sum(x["search_s"] for x in rr) / used),
                "search_s_per_300_tasks": float(np.mean([x["search_s"] for x in rr]))}
        T["cost"][k] = cost
        print(f"      {k:16s} {cost['select_s']:5.0f}s (pool {cost['pool']}) / {cost['n_features']:.0f} / {cost['us_per_row']:5.0f} / {cost['fit_s']:4.0f}s / "
              f"{cost['search_us_per_candidate']:5.0f}   [{cost['seeds']} seed(s)]")
    T["cost"]["raw/deepsets (third-study run)"] = {"fit_s": float(np.mean([r["results"]["raw/deepsets"]["fit_s"] for r in raw])),
                                                   "search_s_per_300_tasks": float(np.mean([r["results"]["raw/deepsets"]["search_s"] for r in raw]))}
    print(f"      raw DeepSets (third-study run, for reference): fit {T['cost']['raw/deepsets (third-study run)']['fit_s']:.0f}s, "
          f"search {T['cost']['raw/deepsets (third-study run)']['search_s_per_300_tasks']:.0f}s per 300 tasks")
    # which features, and how stable is the choice across seeds
    sets = [set(r["results"][MAIN]["features"]) for r in r4]
    cnt = Counter(f for s_ in sets for f in s_)
    allthree = sorted(f for f, c in cnt.items() if c == 3)
    kinds = Counter()
    for f in sum((r["results"][MAIN]["features"] for r in r4), []):
        kinds["fixed point  T(x) == x" if (" == " in f and "(" in f.split(" == ")[0] and f.split(" == ")[1] in ("tgt", "cur", "emitted", "trace_a", "trace_b", "guarded", "input"))
              else "difference constant?" if f.endswith("constant?") else "comparison <=>" if "<=>" in f else "elementwise" if "elementwise" in f else "list relation"] += 1
    T["features"] = {"per_seed": [len(s_) for s_ in sets], "in_all_three_seeds": len(allthree), "in_two_or_more": int(sum(1 for c in cnt.values() if c >= 2)),
                     "union": len(cnt), "kinds_share": {k: v / sum(kinds.values()) for k, v in kinds.items()},
                     "top_by_seed": {str(r["seed"]): r["results"][MAIN]["select"]["top"] for r in r4}, "examples_in_all_three": allthree[:40]}
    print(f"   features kept ({MAIN}): {T['features']['per_seed']} per seed; {len(allthree)} chosen in all three seeds, {T['features']['in_two_or_more']} in two or more, {len(cnt)} distinct overall")
    print("   kinds: " + ", ".join(f"{k} {100*v:.0f}%" for k, v in sorted(T["features"]["kinds_share"].items(), key=lambda kv: -kv[1])))
    print("   top of seed 6: " + "; ".join(r4[0]["results"][MAIN]["select"]["top"][:8]))
    S[name] = T

if len(verdict_F1) == 3:
    overall = "PASS" if all(v == "pass" for v in verdict_F1.values()) else ("FAIL" if any(v == "fail" for v in verdict_F1.values()) else "INCONCLUSIVE")
    S["F1_overall"] = {"per_setting": verdict_F1, "verdict": overall}
    print(f"\nF1 overall (pass needs the interval above -2 points in all three settings): {overall}  {verdict_F1}")
    if "F2_synth_minus_raw_trees" in S.get("list_L5", {}):
        f2 = S["list_L5"]["F2_synth_minus_raw_trees"]
        S["F2_overall"] = "PASS" if f2["ci95"][0] > 0 else "FAIL"
        print(f"F2 (interval above zero, 5-step list language): {S['F2_overall']}")
json.dump(S, open("summary4.json", "w"), indent=1)
