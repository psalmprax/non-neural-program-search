"""Study 16 analysis: depth-specific guides (Microsoft patent US 11,132,180). Writes summary16d.json.

D1 (loop, pools 10-14): depth bands & shared guide (geometric mean; the better form on development pool 100)
against study 13's all-parts loop. PASS if it ends higher in all five pools; FAIL if lower on average.
D2 (DeepCoder-style language, seeds 3-5): per-line trees minus presence trees, share solved within 10,000
candidates, paired bootstrap 95% interval over tasks stratified by seed. PASS if the lower end is above 0;
FAIL if the difference is below 0 on average. Secondary: per-line trees & network against trees & network.
Every reported program is re-executed on regenerated tasks."""
import paths  # results are read from and written to ../results
import json, os

import numpy as np

import deepcoder as DC
from dsl import make_dataset, run, TOK, MAXLEN

summ = {}
# ---- D1
assert MAXLEN == 7
POOLS, d, n = (10, 11, 12, 13, 14), [], 0
for s in POOLS:
    f = f"results16_chain_{s}_splitshared.json"
    if not os.path.exists(f):
        continue
    v = json.load(open(f))
    base = json.load(open(f"results10_loop_idiom_L7_{s}_d600.json"))["arms"]["ALLd"]
    pool = make_dataset(1000, "idiom", 5000 + s)
    for t, p in zip(pool, v["progs"]):
        if p is not None:
            assert [run([TOK[x] for x in p], q) for q in t["ins"]] == t["outs"]
            n += 1
    d.append((s, v["curve"][-1], base["curve"][-1]))
print(f"D1: {n} loop solutions re-executed")
for s, a, b in d:
    print(f"  pool {s}: depth bands & shared {a}, study 13 {b}, difference {a - b:+d}")
if len(d) == 5:
    diff = [a - b for _, a, b in d]
    v = "PASS" if all(x > 0 for x in diff) else ("FAIL" if np.mean(diff) < 0 else "INCONCLUSIVE")
    print(f"  mean {np.mean([a for _, a, _ in d]):.1f} against {np.mean([b for _, _, b in d]):.1f}, difference {np.mean(diff):+.1f} -> D1: {v}")
    summ["D1"] = {"per_pool": d, "verdict": v}
# ---- D2
SEEDS = [s for s in (3, 4, 5) if os.path.exists(f"results16_scale_{s}.json")]
R, m = {}, 0
for s in SEEDS:
    r = json.load(open(f"results16_scale_{s}.json"))
    test = DC.make_dataset(300, 200000 + 1000 * s + 3, (3, 4, 5))
    for arm, v in r["results"].items():
        for t, c, p in zip(test, v["cands"], v["progs"]):
            if p is not None:
                assert DC.check(t, [(DC.NAMES.index(f), tuple(a)) for f, a in p])
                m += 1
        R.setdefault(arm, {})[s] = np.array([c if c is not None else 10 ** 9 for c in v["cands"]])
    ref = json.load(open(f"results11_{s}_hyb.json"))["results"]
    for arm in ("trees", "trees&nn"):
        same = R[arm][s].tolist() == [c if c is not None else 10 ** 9 for c in ref[arm]["cands"]]
        print(f"  seed {s} {arm}: {'identical to' if same else 'DIFFERENT from'} study 13/15")
print(f"D2: {m} programs re-executed, seeds {SEEDS}")
if SEEDS:
    rng = np.random.default_rng(0)
    idx = [rng.integers(0, 300, (10000, 300)) for _ in SEEDS]

    def ci(a, b, budget=10000):
        x = [(R[a][s] <= budget).astype(float) - (R[b][s] <= budget).astype(float) for s in SEEDS]
        bs = np.mean(np.concatenate([xs[i] for xs, i in zip(x, idx)], axis=1), axis=1) * 100
        return float(np.mean(np.concatenate(x)) * 100), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
    for a in R:
        print(f"  {a:12s} @1000 {100*np.mean([np.mean(R[a][s] <= 1000) for s in SEEDS]):5.1f}%  @10000 "
              f"{100*np.mean([np.mean(R[a][s] <= 10000) for s in SEEDS]):5.1f}%  per seed {[round(100*float(np.mean(R[a][s] <= 10000)), 1) for s in SEEDS]}")
    g = ci("lines", "trees")
    v = "PASS" if g[1] > 0 else ("FAIL" if g[0] < 0 else "INCONCLUSIVE")
    print(f"  D2 lines - trees: {g[0]:+.1f} ({g[1]:+.1f} to {g[2]:+.1f}) -> {v}; at 1,000 candidates {ci('lines', 'trees', 1000)[0]:+.1f}")
    h = ci("lines&nn", "trees&nn")
    print(f"  secondary lines&nn - trees&nn: {h[0]:+.1f} ({h[1]:+.1f} to {h[2]:+.1f})")
    k = ci("lines&nn", "lines")
    print(f"  lines&nn - lines: {k[0]:+.1f} ({k[1]:+.1f} to {k[2]:+.1f})")
    summ["D2"] = {"lines_vs_trees": g, "verdict": v, "linesnn_vs_treesnn": h, "linesnn_vs_lines": k, "seeds": SEEDS}
json.dump(summ, open("summary16d.json", "w"), indent=1)
