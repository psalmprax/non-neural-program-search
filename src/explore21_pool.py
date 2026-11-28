"""Exploration for study 21 (development seed only): the full graded pool for the selection tasks, kept on disk,
to compare ways of choosing relations by how well a model on them separates on-path from off-path states.
Usage: python3 explore21_pool.py build      then      python3 explore21_pool.py compare"""
import json, sys, time
import numpy as np
import deepcoder as DC, distsearch as DS, genrel as G, run20 as R, run21 as R21

seed = 100
OUT = f"{R.CACHE}/pool21_{seed}"


def build():
    ts = R.tasks_of(seed)["trace"]
    rw = R21.load_raw(seed)
    sub = R21.subset(rw, (rw["task"] % R.N_TRACE) < R21.N_SELECT)
    kit = G.make_kit()
    specs = G.graded_pool(kit)
    F = G.GradedFeaturizer(specs, kit)
    nS = len(specs)
    M = np.zeros((len(sub["states"]), 2 * nS), dtype=np.float16)
    cur, cache, t0 = -1, {}, time.time()
    for r, ((mine, new), i) in enumerate(zip(sub["states"], sub["task"].tolist())):
        if i != cur:
            t, cur, cache = ts[i], i, {}
            tside = F.target([G.as_list(o) for o in t["outs"]])
            inputs = [[x[j] for x in t["ins"]] for j in range(len(t["sig"]))]
            for j, v in enumerate(inputs):
                cache[("in", j)] = np.array(F([G.as_list(a) for a in v], tside), dtype=np.float32)
        vm = sub["values"][i]
        for sg in mine:
            if sg not in cache:
                cache[sg] = np.array(F([G.as_list(a) for a in vm[sg][0]], tside), dtype=np.float32)
        M[r, :nS] = np.max([cache[("in", j)] for j in range(len(inputs))] + [cache[sg] for sg in mine], axis=0)
        M[r, nS:] = cache[new]
    np.save(OUT + "_M.npy", M)
    np.savez(OUT + "_meta.npz", y=sub["y"], task=sub["task"], depth=sub["depth"], Xhand=sub["X"])
    json.dump([list(s) for s in specs], open(OUT + "_specs.json", "w"))
    print(f"pool built: {M.shape} in {time.time()-t0:.0f}s", flush=True)


def auc_of(X, y, g, seed=0, rounds=600, threads=2):
    """Train on 70% of the tasks, stop on 15%, report the area under the curve on the last 15%."""
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    k = g % 20
    tr, va, te = k < 14, (k >= 14) & (k < 17), k >= 17
    dtr = lgb.Dataset(X[tr], y[tr], free_raw_data=False)
    b = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1,
                       lambda_l2=1.0, verbose=-1, num_threads=threads, seed=seed), dtr, num_boost_round=rounds,
                  valid_sets=[lgb.Dataset(X[va], y[va], reference=dtr)], callbacks=[lgb.early_stopping(30, verbose=False)])
    return float(roc_auc_score(y[te], b.predict(X[te], num_iteration=b.best_iteration))), b


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build()
