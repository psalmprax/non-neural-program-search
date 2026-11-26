"""Seventh study: the learned library as actions, guided by per-action trees or by a tensor train over
action descriptions. Tests H7a and H7b (fixed in advance), writes summary7.json."""
import paths  # results are read from and written to ../results
import json, os

import numpy as np

POOLS = (10, 11, 12, 13, 14)
NAMES = {"blind": "blind, primitives", "L_blind": "blind, primitives + library", "P_tree": "per-action trees, primitives",
         "L_tree": "per-action trees, primitives + library", "P_tt": "tensor train, primitives", "L_tt": "tensor train, primitives + library"}
S = {}


def solved(run, arm, r):
    return np.array([x is not None and x <= r for x in run["arms"][arm]["solved_round"]], dtype=float)


area = lambda run, arm: float(np.mean(run["arms"][arm]["curve"][1:]))
final = lambda run, arm: float(run["arms"][arm]["curve"][-1])


def compare(runs, a, b, metric, label):
    d = [metric(r, a) - metric(r, b) for r in runs]
    print(f"   {label}: per pool {[round(x, 1) for x in d]}, mean {np.mean(d):+.1f}, ahead in {sum(x > 0 for x in d)} of {len(d)}")
    return {"per_pool": d, "mean": float(np.mean(d)), "ahead": int(sum(x > 0 for x in d)), "n": len(d)}


for regime, ML in (("idiom", 7), ("uniform", 5)):
    files = [f"results7_loop_{regime}_L{ML}_{s}.json" for s in POOLS]
    if not all(os.path.exists(f) for f in files):
        print(f"\n=== {regime}, {ML} steps: results missing, skipped ===")
        continue
    runs = [json.load(open(f)) for f in files]
    arms = [a for a in NAMES if all(a in r["arms"] for r in runs)]
    T = {"arms": {}}
    print(f"\n=== {regime} regime, programs up to {ML} steps: {len(runs)} fresh pools of 1,000 tasks ===")
    print("   solved after round 0..5 (mean over pools), primitive executions per pool, seconds per pool")
    for a in arms:
        cur = np.array([r["arms"][a]["curve"] for r in runs])
        ex = np.mean([r["arms"][a]["executions"] for r in runs])
        T["arms"][a] = {"mean_curve": cur.mean(0).tolist(), "final_per_pool": cur[:, -1].tolist(), "area_per_pool": cur[:, 1:].mean(1).tolist(),
                        "executions": float(ex), "total_s": float(np.mean([r["arms"][a]["total_s"] for r in runs]))}
        if "rounds" in runs[0]["arms"][a]:
            T["arms"][a]["n_actions_by_round"] = np.mean([[x["n_actions"] for x in r["arms"][a]["rounds"]] for r in runs], 0).tolist()
            T["arms"][a]["new_solutions_using_library"] = np.mean([[x["new_solutions_using_library"] for x in r["arms"][a]["rounds"]] for r in runs], 0).tolist()
        print(f"   {NAMES[a]:40s} " + " ".join(f"{x:6.1f}" for x in cur.mean(0)) + f"   final {[int(x) for x in cur[:, -1]]}   "
              f"{ex/1e6:5.2f}M executions  {T['arms'][a]['total_s']:4.0f}s")
    if "L_tt" in arms and "P_tt" in arms:
        T["H7a_area"] = h = compare(runs, "L_tt", "P_tt", area, "H7a library as actions, tensor train [mean over rounds 1-5]")
        T["H7a_final"] = compare(runs, "L_tt", "P_tt", final, "    same, end of loop")
        if regime == "idiom":
            T["H7a_verdict"] = "pass" if h["ahead"] == h["n"] else ("fail" if h["mean"] <= 0 else "inconclusive")
            print(f"   -> H7a: {T['H7a_verdict'].upper()}")
    if "L_tt" in arms and "L_tree" in arms:
        T["H7b_area"] = h = compare(runs, "L_tt", "L_tree", area, "H7b tensor train - per-action trees, both with library [mean over rounds]")
        T["H7b_final"] = compare(runs, "L_tt", "L_tree", final, "    same, end of loop")
        if regime == "idiom":
            T["H7b_verdict"] = "pass" if (h["ahead"] >= 4 and h["mean"] > 0) else ("fail" if h["mean"] <= 0 else "inconclusive")
            print(f"   -> H7b: {T['H7b_verdict'].upper()}")
    if "L_tree" in arms and "P_tree" in arms:
        T["trees_library_area"] = compare(runs, "L_tree", "P_tree", area, "    library as actions, per-action trees [mean over rounds]")
        T["trees_library_final"] = compare(runs, "L_tree", "P_tree", final, "    same, end of loop")
    if "P_tt" in arms and "P_tree" in arms:
        T["tt_vs_tree_primitives_area"] = compare(runs, "P_tt", "P_tree", area, "    tensor train - trees, primitives only [mean over rounds]")
    if "L_blind" in arms and "blind" in arms:
        T["blind_library_final"] = compare(runs, "L_blind", "blind", final, "    library as actions with blind search (study-2 replication), end of loop")
    L = np.concatenate([r["ref_len"] for r in runs])
    groups = [("1-3", L <= 3), ("4-5", (L >= 4) & (L <= 5))] + ([("6-7", L >= 6)] if ML == 7 else [])
    T["by_length"] = {a: {g: float(np.concatenate([solved(r, a, 5) for r in runs])[m].mean()) for g, m in groups} for a in arms}
    print("   solved at the end by reference length: " + "; ".join(f"{g} steps (n={int(m.sum())}): " + ", ".join(
        f"{a} {100*T['by_length'][a][g]:.1f}%" for a in arms if a not in ("blind", "L_blind")) for g, m in groups))
    S[f"{regime}_L{ML}"] = T
json.dump(S, open("summary7.json", "w"), indent=1)
