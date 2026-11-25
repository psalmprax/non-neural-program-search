"""Fifth study: the self-improvement loop with features the system builds itself (H-A) and with its own
library used as feature programs (H-B). Tests the criteria fixed in advance and writes summary5.json."""
import paths  # results are read from and written to ../results
import json, os
import numpy as np

rng = np.random.default_rng(0)
SEEDS = (3, 4, 5, 6, 7)
SETTINGS = [("idiom", 7, "idiom regime, programs up to 7 steps"), ("idiom", 5, "idiom regime, programs up to 5 steps"),
            ("uniform", 5, "uniform regime, programs up to 5 steps")]
NAMES = {"blind": "blind search, same total budget", "hand": "hand-written features (study-2 loop)", "P160": "built features (160, primitives only)",
         "L+": "built features + own library (120 + up to 40)", "R+": "built features + random compositions (control)"}
S = {}


def solved(run, arm, r):
    return np.array([x is not None and x <= r for x in run["arms"][arm]["solved_round"]], dtype=float)


def boot(runs, a, b, f):
    """Paired bootstrap over tasks, resampled within each pool. Tasks in a pool share one learner, so this
    interval understates the loop-to-loop variation; the per-pool counts are the primary evidence."""
    v = []
    for _ in range(4000):
        tot = 0.0
        for run in runs:
            i = rng.integers(0, run["n_pool"], run["n_pool"])
            tot += f(run, a, i) - f(run, b, i)
        v.append(tot / len(runs))
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


final = lambda run, arm, i: solved(run, arm, 5)[i].sum()
area = lambda run, arm, i: np.mean([solved(run, arm, r)[i].sum() for r in range(1, 6)])


def compare(runs, a, b, label, metric, mname):
    d = [metric(run, a, np.arange(run["n_pool"])) - metric(run, b, np.arange(run["n_pool"])) for run in runs]
    ci = boot(runs, a, b, metric)
    wins = sum(1 for x in d if x > 0)
    print(f"   {label} [{mname}]: per pool {[round(float(x), 1) for x in d]}, mean {np.mean(d):+.1f} tasks, ahead in {wins} of {len(d)} pools "
          f"(task-level 95% interval {ci[0]:+.1f} to {ci[1]:+.1f})")
    return {"per_pool": [float(x) for x in d], "mean": float(np.mean(d)), "pools_ahead": wins, "n_pools": len(d), "task_ci95": ci}


for regime, ML, title in SETTINGS:
    files = [f"results5_loop_{regime}_L{ML}_{s}.json" for s in SEEDS]
    if not all(os.path.exists(f) for f in files):
        print(f"\n=== {title}: results missing, skipped ===")
        continue
    runs = [json.load(open(f)) for f in files]
    arms = [a for a in NAMES if all(a in r["arms"] for r in runs)]
    T = {"arms": {}, "pools": list(SEEDS)}
    print(f"\n=== {title}: {len(runs)} fresh pools of 1,000 tasks (seeds {list(SEEDS)}) ===")
    print("   tasks solved after round 0..5, mean over pools (round 0 is blind search in every arm):")
    for a in arms:
        curves = np.array([r["arms"][a]["curve"] for r in runs])
        tot = [r["arms"][a]["total_s"] for r in runs]
        T["arms"][a] = {"mean_curve": [float(x) for x in curves.mean(0)], "final_per_pool": [int(x) for x in curves[:, -1]],
                        "area_per_pool": [float(x) for x in curves[:, 1:].mean(1)], "mean_total_s": float(np.mean(tot))}
        if a not in ("blind", "hand"):
            rs = [r["arms"][a]["rounds"] for r in runs]
            T["arms"][a].update(select_s=float(np.mean([sum(q.get("select_s", 0) for q in x) for x in rs])),
                                search_s=float(np.mean([sum(q["search_s"] for q in x) for x in rs])),
                                n_extra_by_round=[float(np.mean([x[k]["n_extra"] for x in rs])) for k in range(5)],
                                behave_like_idiom_by_round=[float(np.mean([x[k]["extra_behave_like_idiom"] for x in rs])) for k in range(5)],
                                features_using_extra_by_round=[float(np.mean([x[k]["features_using_extra"] for x in rs])) for k in range(5)])
        elif a == "hand":
            rs = [r["arms"][a]["rounds"] for r in runs]
            T["arms"][a].update(select_s=0.0, search_s=float(np.mean([sum(q["search_s"] for q in x) for x in rs])))
        print(f"   {NAMES[a]:46s} " + " ".join(f"{x:6.1f}" for x in curves.mean(0)) + f"   final per pool {[int(x) for x in curves[:, -1]]}   {np.mean(tot):4.0f}s per pool")
    if "P160" in arms and "hand" in arms:
        T["HA_final"] = h = compare(runs, "P160", "hand", "H-A built features - hand-written", final, "solved after round 5")
        T["HA_area"] = compare(runs, "P160", "hand", "    built features - hand-written", area, "mean solved over rounds 1-5")
        T["HA_verdict"] = "pass" if h["pools_ahead"] == h["n_pools"] else ("fail" if h["mean"] < 0 else "inconclusive")
        print(f"   -> H-A in this setting: {T['HA_verdict'].upper()}")
    if "L+" in arms and "P160" in arms:
        T["HB_area"] = hb = compare(runs, "L+", "P160", "H-B library as features - built features", area, "mean solved over rounds 1-5")
        T["HB_final"] = compare(runs, "L+", "P160", "    library as features - built features", final, "solved after round 5")
        for r_ in (1, 2):
            T[f"HB_round{r_}"] = compare(runs, "L+", "P160", "    library as features - built features",
                                         lambda run, arm, i, r_=r_: solved(run, arm, r_)[i].sum(), f"solved after round {r_}")
        if "R+" in arms:
            T["HB_vs_random_area"] = rc = compare(runs, "L+", "R+", "    library - random compositions (control)", area, "mean solved over rounds 1-5")
            T["HB_vs_random_final"] = compare(runs, "L+", "R+", "    library - random compositions (control)", final, "solved after round 5")
            T["random_vs_built_area"] = compare(runs, "R+", "P160", "    random compositions - built features", area, "mean solved over rounds 1-5")
            if hb["pools_ahead"] == hb["n_pools"] and rc["pools_ahead"] >= 4 and rc["mean"] > 0:
                v = "pass"
            elif hb["mean"] <= 0:
                v = "fail"
            else:
                v = "inconclusive"
            T["HB_verdict"] = v
            print(f"   -> H-B in this setting: {v.upper()}")
    # where the differences sit: tasks grouped by the length of their reference program
    L = np.concatenate([r["ref_len"] for r in runs])
    groups = [("1-3 steps", L <= 3), ("4-5 steps", (L >= 4) & (L <= 5))] + ([("6-7 steps", L >= 6)] if ML == 7 else [])
    T["by_length"] = {}
    for a in arms:
        fin = np.concatenate([solved(r, a, 5) for r in runs])
        T["by_length"][a] = {g: float(fin[m].mean()) for g, m in groups}
    print("   solved at the end by reference length: " + "; ".join(
        f"{g} (n={int(m.sum())}): " + ", ".join(f"{a} {100*T['by_length'][a][g]:.1f}%" for a in arms if a != "blind") for g, m in groups))
    # what the library looked like and which library features were added
    if "L+" in arms:
        last = [r["arms"]["L+"]["rounds"][-1] for r in runs]
        added = [d for r in runs for q in r["arms"]["L+"]["rounds"] for d in q.get("added", [])]
        if added:
            import re
            def kind(d):
                m = re.match(r"^(.*?) (<=>|- .* constant\?|equal of|prefix of|suffix of|subsequence of|submultiset of|subset of|elementwise vs|==) ?(.*)$", d)
                lib_t, lib_c = "[" in d.split("(tgt)")[0] if "(tgt)" in d else False, any("[" in part for part in re.findall(r"\[[^\]]*\]\(cur\)", d))
                return "library operation applied to the state only" if lib_c and not lib_t else ("applied to the target only" if lib_t and not lib_c else "applied to both sides")
            from collections import Counter
            kc = Counter(kind(d) for d in added)
            T["added_feature_kinds"] = {k: v / len(added) for k, v in kc.items()}
            reach = sum(1 for d in added if d.startswith("tgt equal of ["))
            T["added_reach_target_share"] = reach / len(added)
            print(f"   library features added over all rounds and pools: {len(added)}; " + ", ".join(f"{k} {100*v/len(added):.0f}%" for k, v in kc.most_common())
                  + f"; of the form 'library operation applied to the state equals the target': {100*reach/len(added):.1f}%")
            print("   examples (pool %d, last round): %s" % (runs[0]["seed"], "; ".join(last[0].get("added", [])[:6])))
        print("   library, pool %d, last round: %s" % (runs[0]["seed"], " ".join(last[0]["extra"])))
    S[f"{regime}_L{ML}"] = T
json.dump(S, open("summary5.json", "w"), indent=1)
