"""Exploration after study 22 (development seed only): two defects an outside audit pointed out.

A. The guides of studies 11-22 are trained on tasks whose lengths follow the generator: 65% one line, 25% two,
   7% three, 2% four, 0.5% five. `guide` trains the per-line trees on 6,000 tasks of each length instead and stores
   them as pseudo-seed 1000 (the development seed's tasks with the balanced guide), so that every other script
   runs on it unchanged.
B. The generated relations treat a number as a list of one element and take the best value over all variables, so
   one integer in a state pins some relations at their maximum. `typed_select` chooses relations per variable type
   (genrel.FastTypedRel keeps separate slots for lists and numbers, as the hand-written relations do).

Usage: python3 explore23.py guide | typed_select <seed> [K] | fit <seed> | dev <seed> <name> [key=value ...]"""
import json, os, pickle, shutil, sys, time
import numpy as np
import deepcoder as DC, distsearch as DS, genrel as G, run20 as R, run21 as R21, run22 as R22

DEV, BAL = 100, 1000
log = R.log


def guide(n_per_len=6000, n_val=400):
    from nnps import Config, Situation, plan
    from nnps.domains import DeepCoderDomain
    t0 = time.time()
    sets = R.tasks_of(DEV)
    names = [k for k in ("old", "eval", "trace") if k in sets]
    allt, where, n = [], {}, 0
    for k in names:
        where[k] = (n, n + len(sets[k])); n += len(sets[k]); allt += sets[k]
    d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), DEV, log=lambda m: None)
    base = 200000 + 1000 * DEV
    d.train = sum([DC.make_dataset(n_per_len, base + 50 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
    d.val = sum([DC.make_dataset(n_val, base + 60 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
    t1 = time.time()
    Xtr, Xva, Xall = d._F(d.train), d._F(d.val), d._F(allt)
    t2 = time.time()
    pl = d.line_trees(Xtr, Xva, Xall)
    log(f"balanced guide: tasks {t1-t0:.0f}s, features {t2-t1:.0f}s, line trees {time.time()-t2:.0f}s; {len(d.train)} training tasks, {sum(len(t['prog']) for t in d.train)} rows")
    np.savez(f"{R.CACHE}/guides_{BAL}.npz", pl=pl.astype(np.float32), pn=np.zeros((len(allt), DC.NF), dtype=np.float32), **{"where_" + k: np.array(v) for k, v in where.items()})
    shutil.copy(f"{R.CACHE}/tasks_{DEV}.pkl", f"{R.CACHE}/tasks_{BAL}.pkl")


def typed_select(seed, K=240):
    """The K (relation, variable type) pairs with the largest gain, on the first 150 trace tasks of each length.
    The trees also see the target facts, so that no relation is chosen as a stand-in for a type."""
    import lightgbm as lgb
    ts = R.tasks_of(seed)["trace"]
    rw = R21.load_raw(seed)
    sub = R21.subset(rw, (rw["task"] % R.N_TRACE) < R21.N_SELECT)
    kit = G.make_kit(G.CLAMP)
    specs = [s for s in G.graded_pool(kit, side="target") if s[0] != "FIXT"]
    full = G.FastTypedRel([list(s) for s in specs], [list(s) for s in specs], kit)
    t0 = time.time()
    M = DS.features_of(ts, sub, full)
    y, g = sub["y"].astype(int), sub["task"]
    n = full.nrel                                              # slots: list-variable block, then number-variable block
    va = (g % 20) >= 17
    keep = np.array([j for j in range(M.shape[1]) if M[:, j].min() != M[:, j].max()])
    dtr = lgb.Dataset(M[~va][:, keep], y[~va]); dva = lgb.Dataset(M[va][:, keep], y[va], reference=dtr)
    bst = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.8, bagging_fraction=0.8,
                         bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=seed), dtr, num_boost_round=600, valid_sets=[dva],
                    callbacks=[lgb.early_stopping(30, verbose=False)])
    gain = np.zeros(n)
    for col, gn in zip(keep.tolist(), bst.feature_importance("gain")):
        if col < 2 * n:
            gain[col % n] += gn                                # the two views of a slot count for the same slot
    top = [int(j) for j in np.argsort(-gain, kind="stable")[:K] if gain[j] > 0]
    nS = len(specs)
    selL = [list(specs[j]) for j in top if j < nS]
    selI = [list(specs[j - nS]) for j in top if j >= nS]
    info = {"pool": nS, "rows": int(len(y)), "selected_for_lists": len(selL), "selected_for_numbers": len(selI), "gain_covered": float(gain[top].sum() / gain.sum()),
            "features_s": time.time() - t0, "top_lists": [G.describe_graded(tuple(s), kit) for s in selL[:8]], "top_numbers": [G.describe_graded(tuple(s), kit) for s in selI[:8]]}
    json.dump({"lists": selL, "numbers": selI, "info": info}, open(f"{R.CACHE}/sel_{seed}_typed.json", "w"), indent=1)
    log(f"typed selection {seed}: {info}")


def typed(seed):
    z = json.load(open(f"{R.CACHE}/sel_{seed}_typed.json"))
    return G.FastTypedRel(z["lists"], z["numbers"])


def fit(seed):
    rw = R21.load_raw(seed)
    X = DS.features_of(R.tasks_of(seed)["trace"], rw, typed(seed))
    flat, info, _ = DS.fit_state_model(X, rw["y"].astype(int), rw["task"], seed=seed)
    np.savez(f"{R.CACHE}/model22_{seed}_typed.npz", **flat)
    log(f"model {seed} typed: {info}, features {X.shape[1]}")


def dev(seed, name, rel="", lens="345", w=4.0, T=0.112):
    """rel: "" (guide alone), hand, fast, typed. Fixed engine of studies 20-22, time limit as registered there."""
    ts, PL = R.tasks_of(seed)["eval"], R.guides_of(seed, "eval", "lines")
    idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens)]
    m = None
    if rel:
        z = np.load(f"{R.CACHE}/model22_{seed}_{rel}.npz")
        flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
        m = DS.StateModel(flat, w=w, form="lin", clip=8.0, rel=typed(seed) if rel == "typed" else R22.relations(seed, rel))
    res = [R.run_arm(ts[i], PL[i], m, T, dedup="set", last_type=True) for i in idx]
    s = R.summary(res, [len(ts[i]["prog"]) for i in idx], T)
    json.dump({"config": dict(seed=seed, rel=rel, lens=str(lens), w=w, T=T), "idx": idx, "summary": s, "res": res}, open(f"{R.RES}/explore23_{seed}_{name}.json", "w"))
    log(f"dev {seed} {name:12s} " + " ".join(f"{k} {v:.3f}" if k != "us_per_cand" else f"{k} {v:.1f}" for k, v in s.items() if v is not None))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "guide":
        guide()
    elif cmd == "typed_select":
        typed_select(int(a[0]), *(int(x) for x in a[1:2]))
    elif cmd == "fit":
        fit(int(a[0]))
    elif cmd == "dev":
        dev(int(a[0]), a[1], **R.kv(a[2:]))
