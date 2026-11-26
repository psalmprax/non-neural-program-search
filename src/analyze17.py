"""Seventeenth analysis (H1): ensembles of guides on the scale test, seeds 3-5, single guides re-run in
the same process (results11_{seed}_hyb.json). Re-executes every reported program, writes summary17.json.

H1a: trees&nn (geometric mean; chosen on development seed 100) minus trees alone, share solved within
10,000 candidates, paired bootstrap 95% interval over tasks (stratified by seed). PASS if the lower end
is above 0; FAIL if the mean is below 0; otherwise INCONCLUSIVE.
H1b: trees&tmk (all non-neural) minus the neural net. PASS if the lower end is above -2; FAIL if the
mean is below -2; otherwise INCONCLUSIVE. Both fixed before the seeds were run."""
import paths  # results are read from and written to ../results
import json

import numpy as np

import deepcoder as DC

SEEDS = (3, 4, 5)
R, n = {}, 0
for s in SEEDS:
    r = json.load(open(f"results11_{s}_hyb.json"))
    ref = json.load(open(f"results11_{s}.json"))
    test = DC.make_dataset(300, 200000 + 1000 * s + 3, (3, 4, 5))
    assert r["ref_len"] == [len(t["prog"]) for t in test]
    for arm, v in r["results"].items():
        for t, c, p in zip(test, v["cands"], v["progs"]):
            assert (c is None) == (p is None)
            if p is not None:
                assert DC.check(t, [(DC.NAMES.index(f), tuple(a)) for f, a in p]), (s, arm)
                n += 1
        R.setdefault(arm, {})[s] = np.array([c if c is not None else 10 ** 9 for c in v["cands"]])
    for arm in ("trees", "nn", "tmk"):                          # same models as study 11 (deterministic fits)?
        same = r["results"][arm]["cands"] == ref["results"][arm]["cands"]
        print(f"seed {s} {arm}: {'identical to' if same else 'DIFFERENT from'} study 11")
print(f"{n} reported programs re-executed on regenerated test tasks, all correct")
rng = np.random.default_rng(0)
idx = [rng.integers(0, 300, (10000, 300)) for _ in SEEDS]


def ci(a, b, budget=10000):
    x = [(R[a][s] <= budget).astype(float) - (R[b][s] <= budget).astype(float) for s in SEEDS]
    bs = np.mean(np.concatenate([xs[i] for xs, i in zip(x, idx)], axis=1), axis=1) * 100
    return float(np.mean(np.concatenate(x)) * 100), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


summ = {"programs_checked": n, "arms": {}}
for a in R:
    s10 = [100 * float(np.mean(R[a][s] <= 10000)) for s in SEEDS]
    s1 = [100 * float(np.mean(R[a][s] <= 1000)) for s in SEEDS]
    print(f"{a:10s} @1000 {np.mean(s1):5.1f}%  @10000 {np.mean(s10):5.1f}%  per seed {[round(x, 1) for x in s10]}")
    summ["arms"][a] = {"at1000": float(np.mean(s1)), "at10000": float(np.mean(s10)), "per_seed": s10}
d, lo, hi = ci("trees&nn", "trees")
va = "PASS" if lo > 0 else ("FAIL" if d < 0 else "INCONCLUSIVE")
print(f"H1a trees&nn - trees: {d:+.1f} ({lo:+.1f} to {hi:+.1f}) -> {va}")
d1, lo1, hi1 = ci("trees&nn", "trees", 1000)
print(f"    at 1,000 candidates: {d1:+.1f} ({lo1:+.1f} to {hi1:+.1f})")
e, elo, ehi = ci("trees&tmk", "nn")
vb = "PASS" if elo > -2 else ("FAIL" if e < -2 else "INCONCLUSIVE")
print(f"H1b trees&tmk - nn: {e:+.1f} ({elo:+.1f} to {ehi:+.1f}) -> {vb}")
f, flo, fhi = ci("trees&nn", "nn")
print(f"    trees&nn - nn: {f:+.1f} ({flo:+.1f} to {fhi:+.1f})")
summ.update(H1a=[d, lo, hi], H1a_at1000=[d1, lo1, hi1], H1a_verdict=va, H1b=[e, elo, ehi], H1b_verdict=vb, ens_vs_nn=[f, flo, fhi])
json.dump(summ, open("summary17.json", "w"), indent=1)
