"""Study 22: generated relations that are graded, transform only the target, and are computed in compiled code.

Study 21 left a combination untested: graded pooling (level with the hand-written relations per candidate) with
transforms on the target only (no function is ever run on a state's variable, and nothing was lost by that). Such
relations need the transformed targets once per task and then only comparisons per value, which relkern.c does.
Everything else is study 21's procedure: the generic kit, the language's own one-list functions as transforms,
selection by boosted trees on the first 600 trace tasks, 240 relations kept, the state model and engine of study 20.

Per seed (guides from `python3 run20.py prep <seed>`, raw traces from `python3 run21.py raw <seed> <part>/<of>`):
  python3 run22.py select <seed> [K=240]         choose among the 805 target-only graded relations
  python3 run22.py fit <seed> <set>              state model on fast | hand | graded (graded: arm Gg of study 21)
  python3 run22.py dev <seed> <name> [key=value] one configuration on development tasks
  python3 run22.py test <seed> <part>/<of>       the registered arms (docs/prereg_study22.json)
"""
import json, os, sys, time
import numpy as np

import deepcoder as DC
import distsearch as DS
import genrel as G
import run20 as R
import run21 as R21

CACHE, RES, log = R.CACHE, R.RES, R.log
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study22.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None


def select(seed, K=240, tag=""):
    """The K relations with the largest gain among the target-only graded pool (clamped kit), on the first 150
    trace tasks of each length."""
    ts = R.tasks_of(seed)["trace"]
    rw = R21.load_raw(seed)
    sub = R21.subset(rw, (rw["task"] % R.N_TRACE) < R21.N_SELECT)
    sel, info = G.select_graded(ts, sub, kit=G.make_kit(G.CLAMP), K=K, seed=seed, side="target", log=log)
    info.update(kind="graded, target only, clamped kit", K=K, n_select_per_length=R21.N_SELECT)
    json.dump({"selection": sel, "info": info}, open(f"{CACHE}/sel_{seed}_fast{tag}.json", "w"), indent=1)
    log(f"selected {len(sel)} (fast{tag}): kinds {info['kinds']}, without any transform {info['n_no_transform']}; first: " + " | ".join(info["top"][:6]))


def relations(seed, which, tag=""):
    if which == "fast":
        return G.FastGradedRel(json.load(open(f"{CACHE}/sel_{seed}_fast{tag}.json"))["selection"])
    if which == "fastall":                                     # every relation of the pool, no selection
        kit = G.make_kit(G.CLAMP)
        return G.FastGradedRel(G.graded_pool(kit, side="target"), kit)
    if which == "slow":                                        # the same selection computed in Python, for the timing comparison
        return G.GradedRel(json.load(open(f"{CACHE}/sel_{seed}_fast{tag}.json"))["selection"], G.make_kit(G.CLAMP))
    return R21.relations(seed, which, tag)


def fit(seed, which, tag="", rounds=600, out=""):
    rw = R21.load_raw(seed)
    t0 = time.time()
    X = rw["X"] if which == "hand" else DS.features_of(R.tasks_of(seed)["trace"], rw, relations(seed, which, tag))
    t1 = time.time()
    y, g = rw["y"].astype(int), rw["task"]
    del rw
    flat, info, _ = DS.fit_state_model(X, y, g, seed=seed, rounds=int(rounds))
    info.update(features=int(X.shape[1]), features_s=t1 - t0, fit_s=time.time() - t1, rounds_allowed=int(rounds))
    name = out or f"{which}{tag}"
    np.savez(f"{CACHE}/model22_{seed}_{name}.npz", **flat)
    json.dump(info, open(f"{CACHE}/model22_{seed}_{name}.json", "w"))
    log(f"model {seed} {name}: {info}")


def load_model(seed, which, tag="", rel=None, **cost):
    z = np.load(f"{CACHE}/model22_{seed}_{which}{tag}.npz")
    flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
    return DS.StateModel(flat, rel=relations(seed, rel or which, tag), **cost)


def dev(seed, name, rel="", model="", tag="", w=4.0, lens="345", n=150, T=0.0):
    """rel: the relations the search computes; model: the fitted model to use (default: the one fitted on rel)."""
    ts, PL = R.tasks_of(seed)["eval"], R.guides_of(seed, "eval", "lines")
    idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens) and (i % R.N_EVAL) < n]
    m = load_model(seed, model or rel, tag, rel=rel, w=w, form="lin", clip=8.0) if rel else None
    res = [R.run_arm(ts[i], PL[i], m, T or None, dedup="set", last_type=True) for i in idx]
    s = R.summary(res, [len(ts[i]["prog"]) for i in idx], T or None)
    cfg = dict(rel=rel, model=model, tag=tag, w=w, lens=str(lens), n=n, T=T)
    json.dump({"config": cfg, "idx": idx, "summary": s, "res": res}, open(f"{RES}/dev22_{seed}_{name}.json", "w"))
    log(f"dev {name:14s} " + " ".join(f"{k} {v:.3f}" if k != "us_per_cand" else f"{k} {v:.1f}" for k, v in s.items() if v is not None) + f"   {cfg}")


def test(seed, part, of, tag="test"):
    """Every registered arm on every task, arm after arm in one process (as in studies 20 and 21). Resumable."""
    ts = R.tasks_of(seed)["eval"]
    idx = [i for i in range(len(ts)) if i % of == part]
    PL = R.guides_of(seed, "eval", "lines")
    models = {k: (load_model(seed, a["rel"], **REG["cost"]) if a.get("rel") else None) for k, a in REG["arms"].items()}
    f = f"{RES}/results22_{tag}_{seed}_{part}of{of}.json"
    out = json.load(open(f)) if os.path.exists(f) else {"seed": seed, "idx": [], "ref_len": [], "T": REG["T"], "arms": {k: [] for k in REG["arms"]}}
    done = len(out["idx"])
    for j, i in enumerate(idx):
        if j < done:
            continue
        for k in REG["arms"]:
            r = R.run_arm(ts[i], PL[i], models[k], REG["T"] or None, **REG["engine"])
            r["gen"] = R.generalizes(ts[i], r["prog"], 7919 * seed + i) if r["prog"] is not None else None
            out["arms"][k].append(r)
        out["idx"].append(i); out["ref_len"].append(len(ts[i]["prog"]))
        if (j + 1) % 10 == 0 or j + 1 == len(idx):
            json.dump(out, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
        if (j + 1) % 75 == 0 or j + 1 == len(idx):
            log(f"seed {seed} part {part}/{of}: {j+1}/{len(idx)} tasks; " + "; ".join(f"{k} {R.summary(v, out['ref_len'])['all']:.3f}" for k, v in out["arms"].items()))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "select":
        select(int(a[0]), **R.kv(a[1:]))
    elif cmd == "fit":
        fit(int(a[0]), a[1], **R.kv(a[2:]))
    elif cmd == "dev":
        dev(int(a[0]), a[1], **R.kv(a[2:]))
    elif cmd == "test":
        p, o = a[1].split("/")
        test(int(a[0]), int(p), int(o), **R.kv(a[2:]))
