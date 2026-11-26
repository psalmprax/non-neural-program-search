"""Eleventh study (scale test, DeepCoder-style language): regenerates the test tasks of seeds 3-5,
re-executes every reported program, tests S11 (fixed before the seeds were run) and writes summary11.json.

S11: boosted trees on generated features minus DeepCoder's neural architecture, share of test tasks
solved within 10,000 candidates, paired bootstrap 95% interval over tasks (stratified by seed).
PASS if the lower end is above -2 points; FAIL if the difference is below -2; otherwise INCONCLUSIVE.
Secondary arms are reported with the same interval against the neural net; the Tsetlin machine (tmk,
setting chosen on development seed 100) also against trees."""
import paths  # results are read from and written to ../results
import json, sys

import numpy as np

import deepcoder as DC

SEEDS = (3, 4, 5)
R, n = {}, 0
for s in SEEDS:
    r = json.load(open(f"results11_{s}.json"))
    test = DC.make_dataset(300, 200000 + 1000 * s + 3, (3, 4, 5))
    assert r["ref_len"] == [len(t["prog"]) for t in test]
    for arm, v in r["results"].items():
        for t, c, p in zip(test, v["cands"], v["progs"]):
            assert (c is None) == (p is None)
            if p is not None:
                assert DC.check(t, [(DC.NAMES.index(f), tuple(a)) for f, a in p]), (s, arm)
                n += 1
        R.setdefault(arm, {})[s] = np.array([c if c is not None else 10 ** 9 for c in v["cands"]])
L = np.concatenate([np.array(json.load(open(f"results11_{s}.json"))["ref_len"]) for s in SEEDS])
print(f"{n} reported programs re-executed on regenerated test tasks, all correct")

rng = np.random.default_rng(0)
idx = [rng.integers(0, 300, (10000, 300)) for _ in SEEDS]


def solved(arm, b):
    return np.concatenate([R[arm][s] <= b for s in SEEDS]).astype(float)


def diff_ci(a, b, budget=10000):
    x = [(R[a][s] <= budget).astype(float) - (R[b][s] <= budget).astype(float) for s in SEEDS]
    d = np.mean(np.concatenate(x)) * 100
    bs = np.mean(np.concatenate([xs[i] for xs, i in zip(x, idx)], axis=1), axis=1) * 100
    return d, np.percentile(bs, 2.5), np.percentile(bs, 97.5)


arms = [a for a in R if all(s in R[a] for s in SEEDS)]
summ = {"arms": {}, "programs_checked": n}
print(f"{'guide':14s} {'@1000':>7s} {'@10000':>7s} {'5 lines':>8s}   vs nn @10000 (95% interval)   per seed @10000")
for a in arms:
    d, lo, hi = diff_ci(a, "nn")
    s10 = solved(a, 10000)
    per = [round(100 * float(np.mean(R[a][s] <= 10000)), 1) for s in SEEDS]
    print(f"{a:14s} {100*solved(a,1000).mean():6.1f}% {100*s10.mean():6.1f}% {100*s10[L==5].mean():7.1f}%   "
          f"{d:+5.1f} ({lo:+5.1f} to {hi:+5.1f})   {per}")
    summ["arms"][a] = {"at1000": 100 * solved(a, 1000).mean(), "at10000": 100 * s10.mean(), "len5": 100 * s10[L == 5].mean(),
                       "vs_nn": [d, lo, hi], "per_seed": per}
if "tmk" in arms:                                          # secondary: the Tsetlin machine against trees
    d2, lo2, hi2 = diff_ci("tmk", "trees")
    print(f"tsetlin - trees @10000: {d2:+.1f} points ({lo2:+.1f} to {hi2:+.1f})")
    summ["tsetlin_vs_trees"] = [d2, lo2, hi2]
    summ["fit_s"] = {a: [json.load(open(f"results11_{s}.json"))["results"][a]["fit_s"] for s in SEEDS] for a in ("trees", "nn", "tmk")}
d, lo, hi = diff_ci("trees", "nn")
v = "PASS" if lo > -2 else ("FAIL" if d < -2 else "INCONCLUSIVE")
d1, lo1, hi1 = diff_ci("trees", "nn", 1000)
print(f"trees - nn @10000: {d:+.1f} points ({lo:+.1f} to {hi:+.1f}); @1000: {d1:+.1f} ({lo1:+.1f} to {hi1:+.1f})")
print(f"-> S11: {v}")
summ.update(S11=[d, lo, hi], S11_at1000=[d1, lo1, hi1], S11_verdict=v)
json.dump(summ, open("summary11.json", "w"), indent=1)
