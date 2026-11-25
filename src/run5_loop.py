"""Fifth study: does a learned library, used as feature programs, make the self-improvement loop compound faster?

Loop rules are those of studies 1 and 2: a pool of 1,000 tasks, no reference programs shown, round 0 is
blind search with 300 candidates per task, then 5 rounds of (learn only from the system's own solutions
-> 300 more candidates on every unsolved task). The action space is the 24 primitives in every arm; only
the features differ.

Usage: [TN_MAXLEN=<5|7>] python3 run5_loop.py <regime> <pool_seed> <arms> [tag]
arms (comma separated):
   hand   hand-written + grammar features (the study-2 loop, repeated on these pools)
   P      features synthesised from the 24 primitives (featsynth.py, one-sided pool), re-selected every round
   L      as P, plus the system's own library: n-grams mined from its solutions, added as feature transforms
   R      as L, but each mined n-gram is replaced by a random composition of the same length (control)
   O      as P, plus the hidden idioms that generated the tasks (idiom regime only; upper bound for L)
   L+ R+ O+   stage-wise versions: the 120 features of P are kept untouched and at most 40 features that use
          a library / random / hidden-idiom transform are added on top (nothing is displaced)
   P160   as P with 160 features (same feature count as the stage-wise arms)
   blind  blind search with the same total budget (reference curve)
Pool seeds 0-2 were used by studies 1-2; seeds 100+ are development; this study's fresh pools are 3-8.
"""
import paths  # results are read from and written to ../results
import json, os, random, sys, time
from collections import Counter

import numpy as np

from dsl import make_dataset, FEAT_CARD, FUNCS, NAMES, NPRIM, MAXLEN, LIB, run
import autofeat, lab
import featsynth as FS
from lab import Proto, lab_search

regime, seed, arms = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
tag = sys.argv[4] if len(sys.argv) > 4 else ""
N_POOL, B_ROUND, ROUNDS, N_MACROS, K_FEATS, TOP_MI = 1000, 300, 5, 24, 120, 300
pool = make_dataset(N_POOL, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)
BOTH = Proto("exec:b", autofeat.both, FEAT_CARD + autofeat.CARDS)
NULL = Proto("exec0", lambda cur, tgt: (), [])           # no features: all the blind policy needs
IDIOMS = {tuple(i) for i in LIB[0]}
fname = f"results5_loop_{regime}_L{MAXLEN}_{seed}{tag}.json"
out = json.load(open(fname)) if os.path.exists(fname) else {"regime": regime, "seed": seed, "maxlen": MAXLEN, "n_pool": N_POOL,
                                                             "ref_len": [len(t["prog"]) for t in pool], "arms": {}}

_rng = random.Random(0)
BATTERY = [[_rng.randint(-9, 9) for _ in range(_rng.randint(0, 9))] for _ in range(80)]


def compose(seq):
    fs = [FUNCS[s] for s in seq]

    def f(x):
        for g in fs:
            x = g(x)
        return x
    return f


def make_kit(extra):
    """The 24 primitives plus `extra` (tuples of primitive ids) as composite transforms. A composite that
    behaves like the identity, like a primitive or like an earlier composite adds nothing and is dropped."""
    fns, names, kept = list(FUNCS), list(NAMES), []
    sig = lambda f: tuple(tuple(f(b)) for b in BATTERY)
    seen = {tuple(map(tuple, BATTERY))} | {sig(f) for f in FUNCS}
    for seq in extra:
        f = compose(seq)
        sg = sig(f)
        if sg in seen or all(len(v) == 0 for v in sg):
            continue
        seen.add(sg)
        fns.append(f)
        names.append("[" + ">".join(NAMES[s] for s in seq) + "]")
        kept.append(tuple(seq))
    return FS.Kit(fns, names, ["cur"]), kept


def mine(programs, n_macros=N_MACROS):
    """Library learning, unchanged from study 2: the n-grams (n = 2, 3) that save the most steps."""
    cnt = Counter()
    for p in programs:
        for n in (2, 3):
            for i in range(len(p) - n + 1):
                cnt[tuple(p[i:i + n])] += 1
    scored = sorted(((c * (len(g) - 1), g) for g, c in cnt.items() if c >= 3), reverse=True)
    return [g for _, g in scored[:n_macros]]


IDIOM_SIGS = {tuple(tuple(compose(g)(b)) for b in BATTERY) for g in IDIOMS}
K_ADD = 40


def extra_transforms(arm, found, r):
    arm = arm.rstrip("+")
    if arm in ("P", "P160"):
        return []
    if arm == "O":
        return sorted(IDIOMS)
    mined = mine(list(found.values()))
    if arm == "L":
        return mined
    # R: same number of surviving transforms and the same lengths as the mined library, random content
    target = make_kit(mined)[1]
    rng, res = random.Random(10007 * seed + r), []
    for g in target:
        for _ in range(200):
            cand = tuple(rng.randrange(NPRIM) for _ in g)
            if len(make_kit(res + [cand])[1]) == len(res) + 1:
                res.append(cand)
                break
    return res


mk = lambda F: Proto("exec:fs", lambda cur, tgt: F([cur], tgt), F.cards)
t0 = time.time()
blind0 = [lab_search(lab.Blind(), NULL, t, B_ROUND) for t in pool]
found0 = {i: list(p) for i, (c, p) in enumerate(blind0) if c is not None}
print(f"# {regime} L{MAXLEN} pool {seed}: round 0 (blind, {B_ROUND} candidates) solved {len(found0)} in {time.time()-t0:.0f}s", flush=True)

for arm in arms:
    t_start = time.time()
    if arm == "blind":
        res = [lab_search(lab.Blind(), NULL, t, B_ROUND * (ROUNDS + 1)) for t in pool]
        rounds = [None if c is None else (c - 1) // B_ROUND for c, _ in res]
        curve = [sum(1 for x in rounds if x is not None and x <= r) for r in range(ROUNDS + 1)]
        out["arms"][arm] = {"curve": curve, "solved_round": rounds, "progs": [None if p is None else [NAMES[s] for s in p] for _, p in res],
                            "total_s": time.time() - t_start}
        print(f"{regime} L{MAXLEN} pool{seed} {arm:5s} {curve} | {time.time()-t_start:.0f}s", flush=True)
        json.dump(out, open(fname, "w"))
        continue
    found = {i: list(p) for i, p in found0.items()}
    solved_round = {i: 0 for i in found}
    curve, info = [len(found)], []
    for r in range(1, ROUNDS + 1):
        ts = time.time()
        data = [dict(pool[i], prog=p) for i, p in sorted(found.items())]
        random.Random(seed * 100 + r).shuffle(data)
        k = max(20, len(data) // 10)
        tr, va = data[k:], data[:k]
        rec = {"round": r, "train_tasks": len(tr)}
        if arm == "hand":
            proto = BOTH
        else:
            extra = extra_transforms(arm, found, r)
            kit, kept = make_kit(extra)
            if arm.endswith("+"):                      # stage-wise: P's selection first, library features added on top
                base, log = FS.select(tr, make_kit([])[0], "full", mk, NPRIM, 2, K=K_FEATS, top_mi=TOP_MI, seed=seed)
                cand = [s for s in FS.build_pool(kit, "full") if s[3] >= NPRIM or s[4] >= NPRIM]
                sel, log2 = FS.select_added(tr, kit, base, cand, mk, NPRIM, 2, K_add=K_ADD, top_mi=TOP_MI, seed=seed)
                log = {"pool": log["pool"] + log2["candidates"], "pool_s": log["pool_s"] + log2["pool_s"], "select_s": log["select_s"] + log2["select_s"]}
                rec["added"] = [FS.describe(s, kit) for s in sel[len(base):]]
            else:
                sel, log = FS.select(tr, kit, "full", mk, NPRIM, 2, K=160 if arm == "P160" else K_FEATS, top_mi=TOP_MI, seed=seed)
            F = FS.Featurizer(sel, kit)
            proto = mk(F)
            desc = [FS.describe(s, kit) for s in sel]
            sigs = [tuple(tuple(compose(g)(b)) for b in BATTERY) for g in kept]
            rec.update(pool=log["pool"], n_extra=len(kept), extra=["[" + ">".join(NAMES[s] for s in g) + "]" for g in kept],
                       extra_true_idioms=sum(1 for g in kept if g in IDIOMS), extra_behave_like_idiom=sum(1 for sg in sigs if sg in IDIOM_SIGS),
                       n_features=len(sel),
                       features_using_extra=sum(1 for d in desc if "[" in d), top=desc[:10], select_s=log["pool_s"] + log["select_s"])
        X, y = proto.dataset(tr)
        Xv, yv = proto.dataset(va)
        m = lab.Boosted().fit(X, y, Xv, yv, proto.cards)
        rec["fit_s"] = time.time() - ts - rec.get("select_s", 0.0)
        ts2, cache, used = time.time(), {}, 0
        for i, t in enumerate(pool):
            if i in found:
                continue
            c, p = lab_search(m, proto, t, B_ROUND, cache=cache)
            used += c if c is not None else B_ROUND
            if c is not None:
                assert len(p) <= MAXLEN and [run(list(p), a) for a in t["ins"]] == t["outs"]     # re-execute every solution
                found[i] = list(p)
                solved_round[i] = r
        rec.update(search_s=time.time() - ts2, candidates=used, solved=len(found))
        curve.append(len(found))
        info.append(rec)
    out["arms"][arm] = {"curve": curve, "solved_round": [solved_round.get(i) for i in range(N_POOL)],
                        "progs": [None if i not in found else [NAMES[s] for s in found[i]] for i in range(N_POOL)],
                        "rounds": info, "total_s": time.time() - t_start}
    msg = f"{regime} L{MAXLEN} pool{seed} {arm:5s} {curve} | {time.time()-t_start:.0f}s"
    if arm != "hand":
        msg += (f" | extra transforms {[x['n_extra'] for x in info]}, behave like a hidden idiom {[x['extra_behave_like_idiom'] for x in info]}, "
                f"features using them {[x['features_using_extra'] for x in info]} of {[x['n_features'] for x in info]}")
    print(msg, flush=True)
    json.dump(out, open(fname, "w"))
