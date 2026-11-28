"""Exploration after study 21 (development seed 100 only): the engine and training changes the second outside
review proposed for study 20's state model, tried one by one with the hand-written relations.
Usage: python3 explore22.py <name> [key=value ...]
  live=0|1 commute=0|1 root_pen=<cost> model=hand|none|<file tag> lens=45|345"""
import json, sys, time
import numpy as np
import deepcoder as DC, distsearch as DS, engine3 as E3, run20 as R, run21 as R21

seed = 100


def run(name, live=1, commute=1, root_pen=0.0, model="hand", lens="45", w=4.0):
    ts, PL = R.tasks_of(seed)["eval"], R.guides_of(seed, "eval", "lines")
    idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens)]
    m = None
    if model != "none":
        z = np.load(f"{R.CACHE}/model21_{seed}_{model}.npz")
        m = DS.StateModel({k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}, w=w, form="lin", clip=8.0)
    res = []
    for i in idx:
        r = E3.search(ts[i], PL[i], 10000, model=m, live=bool(live), root_pen=float(root_pen), commute=bool(commute), rel=DS.Target)
        if r["prog"] is not None:
            assert DC.check(ts[i], list(r["prog"]))
            r["dead"] = E3.dead_lines(ts[i], r["prog"])
            r["prog"] = [[DC.NAMES[f], list(a)] for f, a in r["prog"]]
        res.append(r)
    L = np.array([len(ts[i]["prog"]) for i in idx])
    c = np.array([r["cands"] or 10 ** 9 for r in res])
    s = {f"L{l}": float(np.mean(c[L == l] <= 10000)) for l in (3, 4, 5) if np.any(L == l)}
    s.update(L45=float(np.mean(c[L >= 4] <= 10000)), at35=float(np.mean(c <= 35)), at300=float(np.mean(c <= 300)), at1000=float(np.mean(c <= 1000)),
             dead=int(sum(1 for r in res if r.get("dead"))), us_per_cand=1e6 * sum(r["cpu_end"] for r in res) / sum(r["n"] for r in res),
             s_per_unsolved=float(np.median([r["cpu_end"] for r in res if r["cands"] is None])))
    cfg = dict(live=live, commute=commute, root_pen=root_pen, model=model, lens=str(lens), w=w)
    json.dump({"config": cfg, "idx": idx, "summary": s, "res": res}, open(f"{R.RES}/explore22_{name}.json", "w"))
    print(f"[{time.strftime('%H:%M:%S')}] {name:16s} " + " ".join(f"{k} {v:.3f}" if isinstance(v, float) and k not in ("us_per_cand",) else f"{k} {v:.0f}" for k, v in s.items()) + f"   {cfg}", flush=True)


def fit_balanced(tag="hand_bal"):
    """The hand-written state model with training rows weighted so that every depth has the same share of on-path weight."""
    rw = R21.load_raw(seed)
    w = E3.depth_weights(rw["y"].astype(int), rw["depth"])
    flat, info = E3.fit_weighted(rw["X"], rw["y"].astype(int), rw["task"], w, seed=seed)
    np.savez(f"{R.CACHE}/model21_{seed}_{tag}.npz", **flat)
    print(f"[{time.strftime('%H:%M:%S')}] model {tag}: {info}; weights of off-path rows by depth " +
          str({int(d): round(float(w[(rw['depth'] == d) & (rw['y'] == 0)].mean()), 3) for d in np.unique(rw['depth'])}), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "fit_balanced":
        fit_balanced(*sys.argv[2:])
    else:
        run(sys.argv[1], **R.kv(sys.argv[2:]))
