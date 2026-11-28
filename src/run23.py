"""Study 23: steps that combine two computed results.

The state model of studies 20-22 compares one variable at a time with the target. Its measured weak spot: programs
whose last line combines two computed lists (ZIPWITH with +, - or *: 53.8% of 4-line tasks solved against 87.6% when
the last line takes one argument). Three things are added, in arms that build on one another:

  fixes    small, sound changes found by outside reviews: a guide trained on tasks balanced by length; no dead ends
           by construction; a state cost for the root; one argument order for commutative functions (engine3.py)
  pairs    relations between TWO variables and the target, from the six reducers of each variable alone: no list is
           read again and no function of the language is run (genrel.PairRel, relkern.c)
  partner  when a new list appears, compute the partner it would need to give the target, with the pairs of functions
           that undo each other (found by trying, engine3.partner_rules), and look it up among the state's
           variables; a hit is run as an ordinary candidate. Every partner computed counts as a function run.

A seed's data with the balanced guide lives under pseudo-seed seed + 1000 (same tasks, other guide).

  python3 run23.py prepbal <seed>                     balanced guide for the seed's tasks -> pseudo-seed seed + 1000
  python3 run23.py raw <pseudo-seed> <part>/<of>      traces with the fixed engine under the balanced guide
  python3 run23.py select <pseudo-seed>               typed generated relations of single variables (as explore23.typed_select)
  python3 run23.py pairselect <pseudo-seed>           the system's own 40 pair relations, chosen from a pool of 725
  python3 run23.py fit <pseudo-seed> <set>            state model on hand | hand+pairs | typed | typed+pairs | typed+genpairs
  python3 run23.py dev <pseudo-seed> <name> [key=value ...]
  python3 run23.py test <seed> <part>/<of>            the registered arms (docs/prereg_study23.json)
  python3 run23.py selections [test|dev]              what the system chose on each seed -> results/selection23_<tag>.json
"""
import json, os, pickle, shutil, sys, time
import numpy as np

import deepcoder as DC
import distsearch as DS
import engine3 as E3
import genrel as G
import run20 as R
import run21 as R21

CACHE, RES, log = R.CACHE, R.RES, R.log
BAL = 1000
ROOT_PEN = 32.0
REGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "prereg_study23.json")
REG = json.load(open(REGFILE)) if os.path.exists(REGFILE) else None
NH = DS.NREL                                                   # hand-written relations per view
NP = len(G.PAIR_TEMPLATES)


def prepbal(seed, n_per_len=6000, n_val=400):
    """The per-line guide trained on n_per_len tasks of each length 1..5 instead of the generator's mix."""
    from nnps import Config, Situation, plan
    from nnps.domains import DeepCoderDomain
    t0 = time.time()
    sets = R.tasks_of(seed)
    names = [k for k in ("old", "eval", "trace") if k in sets]
    allt, where, n = [], {}, 0
    for k in names:
        where[k] = (n, n + len(sets[k])); n += len(sets[k]); allt += sets[k]
    d = DeepCoderDomain(plan(Config(), Situation("deepcoder")), seed, log=lambda m: None)
    base = 200000 + 1000 * seed
    d.train = sum([DC.make_dataset(n_per_len, base + 50 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
    d.val = sum([DC.make_dataset(n_val, base + 60 + L, (L,)) for L in (1, 2, 3, 4, 5)], [])
    Xtr, Xva, Xall = d._F(d.train), d._F(d.val), d._F(allt)
    t1 = time.time()
    pl = d.line_trees(Xtr, Xva, Xall)
    np.savez(f"{CACHE}/guides_{seed + BAL}.npz", pl=pl.astype(np.float32), pn=np.zeros((len(allt), DC.NF), dtype=np.float32), **{"where_" + k: np.array(v) for k, v in where.items()})
    shutil.copy(f"{CACHE}/tasks_{seed}.pkl", f"{CACHE}/tasks_{seed + BAL}.pkl")
    log(f"balanced guide for seed {seed}: tasks and features {t1-t0:.0f}s, line trees {time.time()-t1:.0f}s")


def raw(pseed, part, of):
    """Traces of the fixed engine (no state model) under the balanced guide, with the hand-written and pair features
    of every row and the raw states."""
    ts, PL = R.tasks_of(pseed)["trace"], R.guides_of(pseed, "trace", "lines")
    idx = [i for i in range(len(ts)) if i % of == part]
    t0 = time.process_time()
    out = DS.collect([ts[i] for i in idx], [PL[i] for i in idx], 10000, np.random.default_rng(1000 * pseed + part), n_neg=100, raw=True,
                     rel=G.PairRel(DS.Target), engine=E3.search, live=True, commute=True)
    out["task"] = np.array(idx)[out["task"]]
    out["values"] = {i: v for i, v in zip(idx, out["values"])}
    pickle.dump(out, open(f"{CACHE}/raw_{pseed}_{part}of{of}.pkl", "wb"))
    log(f"raw traces {pseed} part {part}/{of}: {len(idx)} tasks, {len(out['y']):,} rows, {int(out['y'].sum()):,} on-path, solved {out['solved'].mean():.3f}, {time.process_time()-t0:.0f}s CPU")


def typed(pseed):
    z = json.load(open(f"{CACHE}/sel_{pseed}_typed.json"))
    return G.FastTypedRel(z["lists"], z["numbers"])


def pairselect(pseed, K=40):
    """The system's own choice of pair relations: boosted trees on the whole pool (genrel.pair_pool, 725 templates,
    two views each) next to the typed generated relations of single variables and the target facts, on the first
    150 trace tasks of each length; the K templates with the largest gain are kept."""
    import lightgbm as lgb
    ts = R.tasks_of(pseed)["trace"]
    rw = R21.load_raw(pseed)
    sub = R21.subset(rw, (rw["task"] % R.N_TRACE) < R21.N_SELECT)
    del rw
    pool = G.pair_pool()
    full = G.PairRel(typed(pseed), pool)
    t0 = time.time()
    M = DS.features_of(ts, sub, full)
    y, g = sub["y"].astype(int), sub["task"]
    nP, n1 = len(pool), (M.shape[1] - 2 * len(pool) - full.base(ts[0]["outs"], ts[0]["out_type"]).nfacts) // 2
    va = (g % 20) >= 17
    keep = np.array([j for j in range(M.shape[1]) if M[:, j].min() != M[:, j].max()])
    dtr = lgb.Dataset(M[~va][:, keep], y[~va]); dva = lgb.Dataset(M[va][:, keep], y[va], reference=dtr)
    bst = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.8, bagging_fraction=0.8,
                         bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=pseed), dtr, num_boost_round=600, valid_sets=[dva],
                    callbacks=[lgb.early_stopping(30, verbose=False)])
    gain, total = np.zeros(nP), 0.0
    for col, gn in zip(keep.tolist(), bst.feature_importance("gain")):
        total += gn
        if 2 * n1 <= col < 2 * n1 + 2 * nP:
            gain[(col - 2 * n1) % nP] += gn                    # the two views of a template count for the same template
    top = [int(j) for j in np.argsort(-gain, kind="stable")[:K] if gain[j] > 0]
    sel = [list(pool[j]) for j in top]
    info = {"pool": nP, "rows": int(len(y)), "selected": len(sel), "gain_of_pairs_in_all": float(gain.sum() / total), "gain_covered": float(gain[top].sum() / gain.sum()),
            "also_in_the_hand_chosen_40": sum(1 for t in sel if hand_chosen(t)), "features_s": time.time() - t0, "top": [G.describe_pair(tuple(t)) for t in sel[:10]]}
    json.dump({"templates": sel, "info": info}, open(f"{CACHE}/sel_{pseed}_pairs.json", "w"), indent=1)
    log(f"pair selection {pseed}: {info}")


def hand_chosen(t):
    """Is a template of the pool one of the 40 chosen by hand? For the operations whose argument order does not
    matter the pool holds one of the two mirror images."""
    t, hand = tuple(t), set(G.PAIR_TEMPLATES)
    return t in hand or (G.PAIR_OPS[t[0]] != "-" and (t[0], t[2], t[1], t[3]) in hand)


def genpairs(pseed):
    return json.load(open(f"{CACHE}/sel_{pseed}_pairs.json"))["templates"]


def relations(pseed, which):
    if which == "hand":
        return DS.Target
    if which == "hand+pairs":
        return G.PairRel(DS.Target)
    if which == "typed+pairs":
        return G.PairRel(typed(pseed))
    if which == "typed":
        return typed(pseed)
    if which == "typed+genpairs":                              # nothing written by hand: generated relations of one and of two variables
        return G.PairRel(typed(pseed), genpairs(pseed))
    if which == "hand+genpairs":
        return G.PairRel(DS.Target, genpairs(pseed))
    raise ValueError(which)


def fit(pseed, which):
    rw = R21.load_raw(pseed)
    t0 = time.time()
    if which == "hand+pairs":
        X = rw["X"]
    elif which == "hand":                                      # the same rows without the pair columns
        X = np.ascontiguousarray(np.hstack([rw["X"][:, :2 * NH], rw["X"][:, 2 * NH + 2 * NP:]]))
    else:
        X = DS.features_of(R.tasks_of(pseed)["trace"], rw, relations(pseed, which))
    y, g = rw["y"].astype(int), rw["task"]
    del rw
    flat, info, _ = DS.fit_state_model(X, y, g, seed=pseed)
    info.update(features=int(X.shape[1]), features_s=time.time() - t0)
    np.savez(f"{CACHE}/model23_{pseed}_{which}.npz", **flat)
    json.dump(info, open(f"{CACHE}/model23_{pseed}_{which}.json", "w"))
    log(f"model {pseed} {which}: {info}")


def load_model(pseed, which, w=4.0):
    z = np.load(f"{CACHE}/model23_{pseed}_{which}.npz")
    flat = {k: (int(z[k]) if k == "n" else np.ascontiguousarray(z[k])) for k in z.files}
    return DS.StateModel(flat, w=float(w), form="lin", clip=8.0, rel=relations(pseed, which))


def selections(tag="test"):
    """What the system chose on each seed, for results/selection23_<tag>.json: the pair relations with their
    descriptions, how many are among the hand-chosen 40, how many were chosen on every seed; the generated
    relations of single variables; the models; the partner rules."""
    seeds = REG["test_seeds"] if tag == "test" else [REG["dev_seed"]]
    out = {"seeds": seeds, "per_seed": {}, "hand_chosen_pairs": [G.describe_pair(t) for t in G.PAIR_TEMPLATES]}
    chosen = []
    for s in seeds:
        b = s + BAL
        ty, pr = json.load(open(f"{CACHE}/sel_{b}_typed.json")), json.load(open(f"{CACHE}/sel_{b}_pairs.json"))
        chosen.append({tuple(t) for t in pr["templates"]})
        models = {w: json.load(open(f"{CACHE}/model23_{b}_{w}.json")) for w in ("hand", "hand+pairs", "hand+genpairs", "typed+genpairs")}
        models["base"] = json.load(open(f"{CACHE}/model22_{s}_hand.json"))
        out["per_seed"][str(s)] = {"typed": ty["info"], "pairs": {**pr["info"], "templates": pr["templates"], "described": [G.describe_pair(tuple(t)) for t in pr["templates"]],
                                                              "among_hand_chosen": [bool(hand_chosen(t)) for t in pr["templates"]]}, "models": models}
    every = set.intersection(*chosen)
    out["pairs_chosen_on_every_seed"] = sorted(G.describe_pair(t) for t in every)
    out["pairs_chosen_on_every_seed_and_hand_chosen"] = sum(1 for t in every if hand_chosen(t))
    out["pairs_chosen_on_any_seed"] = len(set.union(*chosen))
    out["partner_rules"] = [{"line": DC.NAMES[f], "missing_argument": f"{DC.NAMES[g]}({'target, new' if yf else 'new, target'})",
                             "completing_line": f"{DC.NAMES[f]}({'new, missing' if o == 0 else 'missing, new'})"} for f, g, yf, k, o in E3.partner_rules()]
    json.dump(out, open(f"{RES}/selection23_{tag}.json", "w"), indent=1)
    for s in seeds:
        z = out["per_seed"][str(s)]
        log(f"seed {s}: pair relations among the hand-chosen 40: {sum(z['pairs']['among_hand_chosen'])}; share of the trees' gain held by pair relations {z['pairs']['gain_of_pairs_in_all']:.2f}; "
            + "; ".join(f"{k} AUC {v['auc_held_out']:.3f} ({v['trees']} trees)" for k, v in z["models"].items()))
    log(f"pair relations chosen on every seed: {len(every)} (of which hand-chosen {out['pairs_chosen_on_every_seed_and_hand_chosen']}); on any seed: {out['pairs_chosen_on_any_seed']}")


RULES = None


def run_new(task, PL, model, T, partner=False, root_pen=ROOT_PEN):
    """One task with the fixed engine; the solution is re-executed."""
    global RULES
    if partner and RULES is None:
        RULES = E3.partner_rules()
    r = E3.search(task, PL, 10000, time_limit=T, model=model, live=True, commute=True, root_pen=root_pen if model is not None else 0.0,
                  partner=RULES if partner else None)
    if r["prog"] is not None:
        assert DC.check(task, list(r["prog"]))
        r["dead"] = E3.dead_lines(task, r["prog"])
        if r["dead"]:
            r["prog"] = E3.strip_dead(task, r["prog"])         # the lines the answer does not need are dropped
            assert DC.check(task, list(r["prog"])) and not E3.dead_lines(task, r["prog"])
        r["prog"] = [[DC.NAMES[f], list(a)] for f, a in r["prog"]]
    return r


def dev(pseed, name, rel="", partner=0, root_pen=ROOT_PEN, lens="345", T=0.112, w=4.0):
    ts, PL = R.tasks_of(pseed)["eval"], R.guides_of(pseed, "eval", "lines")
    idx = [i for i, t in enumerate(ts) if str(len(t["prog"])) in str(lens)]
    m = load_model(pseed, rel, w) if rel else None
    res = [run_new(ts[i], PL[i], m, T, bool(partner), float(root_pen)) for i in idx]
    s = R.summary(res, [len(ts[i]["prog"]) for i in idx], T)
    s["dead"] = sum(1 for r in res if r.get("dead"))
    json.dump({"config": dict(pseed=pseed, rel=rel, partner=partner, root_pen=root_pen, lens=str(lens), T=T, w=w), "idx": idx, "summary": s, "res": res},
              open(f"{RES}/dev23_{pseed}_{name}.json", "w"))
    log(f"dev {pseed} {name:16s} " + " ".join(f"{k} {v:.3f}" if isinstance(v, float) and k != "us_per_cand" else f"{k} {v:.1f}" for k, v in s.items() if v is not None))


def test(seed, part, of, tag="test"):
    """Every registered arm on every task, arm after arm in one process. Arm "base" is study 20's arm E untouched
    (old guide, old engine, model from run22.py fit <seed> hand); the others use the balanced guide (pseudo-seed)."""
    import run22 as R22
    ts = R.tasks_of(seed)["eval"]
    idx = [i for i in range(len(ts)) if i % of == part]
    PL0, PL1 = R.guides_of(seed, "eval", "lines"), R.guides_of(seed + BAL, "eval", "lines")
    base = R22.load_model(seed, "hand", **REG["cost"])
    models = {k: load_model(seed + BAL, a["rel"], REG["cost"]["w"]) for k, a in REG["arms"].items() if a.get("rel")}
    f = f"{RES}/results23_{tag}_{seed}_{part}of{of}.json"
    out = json.load(open(f)) if os.path.exists(f) else {"seed": seed, "idx": [], "ref_len": [], "ref_last": [], "T": REG["T"], "arms": {k: [] for k in REG["arms"]}}
    done = len(out["idx"])
    for j, i in enumerate(idx):
        if j < done:
            continue
        for k, a in REG["arms"].items():
            if a.get("study20"):
                r = R.run_arm(ts[i], PL0[i], base, REG["T"], dedup="set", last_type=True)
            else:
                r = run_new(ts[i], PL1[i], models[k], REG["T"], bool(a.get("partner")), REG["root_pen"])
            r["gen"] = R.generalizes(ts[i], r["prog"], 7919 * seed + i) if r["prog"] is not None else None
            out["arms"][k].append(r)
        out["idx"].append(i); out["ref_len"].append(len(ts[i]["prog"])); out["ref_last"].append(DC.NAMES[ts[i]["prog"][-1][0]])
        if (j + 1) % 10 == 0 or j + 1 == len(idx):
            json.dump(out, open(f + ".tmp", "w")); os.replace(f + ".tmp", f)
        if (j + 1) % 75 == 0 or j + 1 == len(idx):
            log(f"seed {seed} part {part}/{of}: {j+1}/{len(idx)} tasks; " + "; ".join(f"{k} {R.summary(v, out['ref_len'])['all']:.3f}" for k, v in out["arms"].items()))


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "prepbal":
        prepbal(int(a[0]))
    elif cmd == "raw":
        p, o = a[1].split("/")
        raw(int(a[0]), int(p), int(o))
    elif cmd == "select":
        import explore23
        explore23.typed_select(int(a[0]), *(int(x) for x in a[1:2]))
    elif cmd == "pairselect":
        pairselect(int(a[0]), *(int(x) for x in a[1:2]))
    elif cmd == "fit":
        fit(int(a[0]), a[1])
    elif cmd == "dev":
        dev(int(a[0]), a[1], **R.kv(a[2:]))
    elif cmd == "test":
        p, o = a[1].split("/")
        test(int(a[0]), int(p), int(o), **R.kv(a[2:]))
    elif cmd == "selections":
        selections(*a[:1])
