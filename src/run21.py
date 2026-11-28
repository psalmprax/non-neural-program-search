"""Study 21: can the system build the state model's relations itself?

Study 20's state model reads 42 relations written by hand for the DeepCoder-style language. Here they come from
the feature generator of studies 4 and 11, applied to (variable, target) pairs and selected on the training traces
(genrel.py). Guides, tasks, traces, engine and cost are those of study 20 (run20.py); only the relations change.

Per seed (guides from `python3 run20.py prep <seed>`):
  python3 run21.py raw <seed> <part>/<of>        traces with the raw states kept (registered settings of study 20)
  python3 run21.py select <seed> [kind=hard|graded] [key=value]   choose the generated relations on part of the trace tasks
  python3 run21.py fit <seed> <set> [tag]        state model on hand | hard | graded | hand+hard | hand+graded
  python3 run21.py dev <seed> <name> [key=value] one configuration on development tasks
  python3 run21.py test <seed> <part>/<of>       the registered arms (docs/prereg_study21.json)
"""
import glob, json, os, pickle, sys, time
import numpy as np

import deepcoder as DC
import distsearch as DS
import genrel as G
import run20 as R

CACHE, RES, BUDGET, log = R.CACHE, R.RES, R.BUDGET, R.log
TRACE = {"guide": "lines", "budget": 10000, "n_neg": 100, "dedup": "set", "last_type": True}     # as registered in study 20
N_SELECT = 150                                                 # trace tasks per length used for the selection
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study21.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None


def raw(seed, part, of):
    ts, PL = R.tasks_of(seed)["trace"], R.guides_of(seed, "trace", TRACE["guide"])
    idx = [i for i in range(len(ts)) if i % of == part]
    t0 = time.process_time()
    out = DS.collect([ts[i] for i in idx], [PL[i] for i in idx], TRACE["budget"], np.random.default_rng(1000 * seed + part), n_neg=TRACE["n_neg"],
                     raw=True, dedup=TRACE["dedup"], last_type=TRACE["last_type"])
    out["task"] = np.array(idx)[out["task"]]
    out["values"] = {i: v for i, v in zip(idx, out["values"])}
    pickle.dump(out, open(f"{CACHE}/raw_{seed}_{part}of{of}.pkl", "wb"))
    log(f"raw traces {seed} part {part}/{of}: {len(idx)} tasks, {len(out['y']):,} rows, {int(out['y'].sum()):,} on-path, solved {out['solved'].mean():.3f}, {time.process_time()-t0:.0f}s CPU")


def load_raw(seed):
    fs = sorted(glob.glob(f"{CACHE}/raw_{seed}_*of*.pkl"))
    assert fs, f"no raw traces for seed {seed}"
    P = [pickle.load(open(f, "rb")) for f in fs]
    out = {k: np.concatenate([p[k] for p in P]) for k in ("X", "y", "task", "depth", "src")}
    out["states"] = sum([p["states"] for p in P], [])
    out["values"] = {}
    for p in P:
        out["values"].update(p["values"])
    return out


def subset(raw_, keep):
    out = {k: raw_[k][keep] for k in ("X", "y", "task", "depth", "src")}
    out["states"] = [s for s, k in zip(raw_["states"], keep) if k]
    out["values"] = raw_["values"]
    return out


def select(seed, kind="hard", K=240, top_mi=0, tag="", one_sided=1, cover=0, side="both"):
    """Selection on the first N_SELECT trace tasks of each length. kind "hard": the generator of studies 4 and 11
    unchanged (all-or-nothing over the examples, one column per value of a relation); "graded": the same
    construction with graded templates. one_sided=0 leaves out the candidates that apply a transform to one side
    only (the one-step look-ahead and look-back), for the ablation (graded only)."""
    ts = R.tasks_of(seed)["trace"]
    rw = load_raw(seed)
    sub = subset(rw, (rw["task"] % R.N_TRACE) < N_SELECT)
    if kind == "hard":
        sel, info = G.select(ts, sub, K=K, top_mi=top_mi, seed=seed, side=side, log=log)
    else:
        sel, info = G.select_graded(ts, sub, K=K, top_mi=top_mi, seed=seed, one_sided=bool(one_sided), cover=bool(cover), side=side, log=log)
    info.update(kind=kind, K=K, top_mi=top_mi, one_sided=bool(one_sided), cover=bool(cover), side=side, n_select_per_length=N_SELECT)
    json.dump({"selection": sel, "info": info}, open(f"{CACHE}/sel_{seed}_{kind}{tag}.json", "w"), indent=1)
    log(f"selected {len(sel)} ({kind}{tag}): kinds {info['kinds']}, with a transform on one side only {info['n_one_sided']}, without any transform {info['n_no_transform']}; "
        "first: " + " | ".join(info["top"][:6]))


SETS = {"hand": "the 42 hand-written relations of study 20", "hard": "generated, generator of studies 4 and 11 unchanged", "graded": "generated, graded templates",
        "hand+hard": "hand-written and generated (unchanged generator)", "hand+graded": "hand-written and generated (graded)"}


def relations(seed, which, tag=""):
    parts = []
    for p in which.split("+"):
        if p == "hand":
            parts.append(DS.Target)
        else:
            sel = json.load(open(f"{CACHE}/sel_{seed}_{p}{tag}.json"))["selection"]
            parts.append(G.GenRel(sel) if p.startswith("hard") else G.GradedRel(sel))
    return parts[0] if len(parts) == 1 else G.Union(*parts)


def fit(seed, which, tag=""):
    rw = load_raw(seed)
    t0 = time.time()
    X = rw["X"] if which == "hand" else DS.features_of(R.tasks_of(seed)["trace"], rw, relations(seed, which, tag))
    t1 = time.time()
    y, g = rw["y"].astype(int), rw["task"]
    del rw
    flat, info, _ = DS.fit_state_model(X, y, g, seed=seed)
    info.update(features=int(X.shape[1]), features_s=t1 - t0, fit_s=time.time() - t1)
    np.savez(f"{CACHE}/model21_{seed}_{which}{tag}.npz", **flat)
    json.dump(info, open(f"{CACHE}/model21_{seed}_{which}{tag}.json", "w"))
    log(f"model {seed} {which}{tag}: {info}")


def load_model(seed, which, tag="", **cost):
    z = np.load(f"{CACHE}/model21_{seed}_{which}{tag}.npz")
    flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
    return DS.StateModel(flat, rel=relations(seed, which, tag), **cost)


def dev(seed, name, rel="", tag="", guide="lines", w=4.0, form="lin", clip=8.0, lens="345", n=150, T=0.0):
    ts, PL = R.tasks_of(seed)["eval"], R.guides_of(seed, "eval", guide)
    idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens) and (i % R.N_EVAL) < n]
    m = load_model(seed, rel, tag, w=w, form=form, clip=clip) if rel else None
    res = [R.run_arm(ts[i], PL[i], m, T or None, dedup="set", last_type=True) for i in idx]
    s = R.summary(res, [len(ts[i]["prog"]) for i in idx], T or None)
    cfg = dict(rel=rel, tag=tag, guide=guide, w=w, form=form, clip=clip, lens=str(lens), n=n, T=T)
    json.dump({"config": cfg, "idx": idx, "summary": s, "res": res}, open(f"{RES}/dev21_{seed}_{name}.json", "w"))
    log(f"dev {name:14s} " + " ".join(f"{k} {v:.3f}" if k != "us_per_cand" else f"{k} {v:.0f}" for k, v in s.items() if v is not None) + f"   {cfg}")


def test(seed, part, of, tag="test"):
    """Every registered arm on every task, arm after arm in one process (as in study 20). Resumable."""
    ts = R.tasks_of(seed)["eval"]
    idx = [i for i in range(len(ts)) if i % of == part]
    PLs = {g: R.guides_of(seed, "eval", g) for g in {a["guide"] for a in REG["arms"].values()}}
    models = {k: (load_model(seed, a["rel"], **REG["cost"]) if a.get("rel") else None) for k, a in REG["arms"].items()}
    f = f"{RES}/results21_{tag}_{seed}_{part}of{of}.json"
    out = json.load(open(f)) if os.path.exists(f) else {"seed": seed, "idx": [], "ref_len": [], "T": REG["T"], "arms": {k: [] for k in REG["arms"]}}
    done = len(out["idx"])
    for j, i in enumerate(idx):
        if j < done:
            continue
        for k, a in REG["arms"].items():
            r = R.run_arm(ts[i], PLs[a["guide"]][i], models[k], REG["T"] or None, **REG["engine"])
            r["gen"] = R.generalizes(ts[i], r["prog"], 7919 * seed + i) if r["prog"] is not None else None
            out["arms"][k].append(r)
        out["idx"].append(i); out["ref_len"].append(len(ts[i]["prog"]))
        if (j + 1) % 10 == 0 or j + 1 == len(idx):
            json.dump(out, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
        if (j + 1) % 75 == 0 or j + 1 == len(idx):
            log(f"seed {seed} part {part}/{of}: {j+1}/{len(idx)} tasks; " + "; ".join(f"{k} {R.summary(v, out['ref_len'])['all']:.3f}" for k, v in out["arms"].items()))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "raw":
        p, o = a[1].split("/")
        raw(int(a[0]), int(p), int(o))
    elif cmd == "select":
        select(int(a[0]), **R.kv(a[1:]))
    elif cmd == "fit":
        fit(int(a[0]), a[1], *(a[2:3]))
    elif cmd == "dev":
        dev(int(a[0]), a[1], **R.kv(a[2:]))
    elif cmd == "test":
        p, o = a[1].split("/")
        test(int(a[0]), int(p), int(o), **R.kv(a[2:]))
