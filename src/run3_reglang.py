"""Third study, part A: the loop language. Usage: python3 run3_reglang.py <seed> [n_train] [tag]
Seeds 6-8 are the confirmatory seeds; seed 100 is for development."""
import paths  # results are read from and written to ../results
import json, sys, time
import numpy as np
import klearn, reglang as R

seed = int(sys.argv[1])
ntr = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
tag = sys.argv[3] if len(sys.argv) > 3 else ""
base = 9000 + 10 * seed
train, val, test = R.make_dataset(ntr, base + 1), R.make_dataset(2000, base + 2), R.make_dataset(300, base + 3)
BUDGET = 1000
out = {"seed": seed, "n_train": ntr, "ref_len": [len(t["prog"]) for t in test], "results": {}}
PLAN = [("blind", "prefix", lambda: klearn.BlindK(R.NT)),
        ("prefix/boosted_trees", "prefix", lambda: klearn.BoostedK(R.NT, seed=seed)),
        ("prefix/neural_mlp", "prefix", lambda: klearn.NeuralK(R.NT, seed=seed)),
        ("trace/naive_bayes", "trace", lambda: klearn.NaiveBayesK(R.NT)),
        ("trace/boosted_trees", "trace", lambda: klearn.BoostedK(R.NT, feature_fraction=0.5, seed=seed)),
        ("trace/neural_mlp", "trace", lambda: klearn.NeuralK(R.NT, seed=seed))]
rows = {}
for key, pk, ctor in PLAN:
    proto = R.RProto(pk)
    if pk not in rows:
        t0 = time.time()
        rows[pk] = proto.dataset(train) + proto.dataset(val)
        print(f"# rows for {pk}: {rows[pk][0].shape} in {time.time()-t0:.0f}s", flush=True)
    X, y, Xv, yv = rows[pk]
    t0 = time.time()
    m = ctor().fit(X, y, Xv, yv, proto.cards)
    fit_s = time.time() - t0
    cands, progs, ss = R.evaluate(m, proto, test, BUDGET)
    for t, c, p in zip(test, cands, progs):                      # re-verify every reported solution
        if c is not None:
            assert R.grammatical(list(p)) and [R.run_body(list(p), x)[0] for x in t["ins"]] == t["outs"]
    out["results"][key] = {"cands": cands, "progs": [None if p is None else list(p) for p in progs], "fit_s": fit_s, "search_s": ss,
                           "val_nll": klearn.nll_rows_k(m, Xv[:3000], yv[:3000], R.NT)}
    c = np.array([x if x is not None else 10**9 for x in cands])
    L = np.array(out["ref_len"])
    print(f"reglang {seed} {key:22s} solved@100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} | len3 {np.mean(c[L==3]<=1000):.2f} "
          f"len4 {np.mean(c[L==4]<=1000):.2f} len5 {np.mean(c[L==5]<=1000):.2f} | nll {out['results'][key]['val_nll']:.3f} fit {fit_s:.0f}s search {ss:.0f}s", flush=True)
    json.dump(out, open(f"results3_reglang_{seed}{tag}.json", "w"))
