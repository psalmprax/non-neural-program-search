"""Second study: self-improvement loop under the execution-guided protocol.

Same rules as the first study's loop: 1,000 tasks, no reference programs shown, round 0 is blind search
with 300 candidates per task, then 5 rounds of (learn only from own solutions -> 300 more candidates on
each unsolved task). Control: blind search with the same total budget.
Usage: python3 run2_boot.py <regime> <seed> <kind,kind,...>
kinds: nb | gbt | mlp | ll2 (hand features), gbt_both | mlp_both | nb_both (hand + grammar features),
       library (no features at all: blind search plus macros mined from its own solutions)
"""
import paths  # results are read from and written to ../results
import heapq, itertools, json, os, pickle, random, sys, time
from collections import Counter

import numpy as np

from dsl import make_dataset, FEAT_CARD, FUNCS, NPRIM, MAXLEN, VAL_CAP, run
import autofeat, lab
from lab import Proto, lab_search

regime, seed, kinds = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
N_POOL, B_ROUND, ROUNDS = 1000, 300, 5
pool = make_dataset(N_POOL, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)   # same pools as study 1
HAND, BOTH = Proto("exec"), Proto("exec:b", autofeat.both, FEAT_CARD + autofeat.CARDS)
MODELS = {"nb": (lab.NaiveBayes, HAND), "gbt": (lab.Boosted, HAND), "mlp": (lambda: lab.Neural(seed=seed), HAND),
          "ll2": (lambda: lab.LogLinear(True), HAND), "nb_both": (lab.NaiveBayes, BOTH), "gbt_both": (lab.Boosted, BOTH),
          "mlp_both": (lambda: lab.Neural(seed=seed), BOTH), "ll2_both": (lambda: lab.LogLinear(True), BOTH)}

cf = f"cache_boot_{regime}_{seed}.pkl"
if os.path.exists(cf):
    blind = pickle.load(open(cf, "rb"))
else:
    blind = [lab_search(lab.Blind(), HAND, t, B_ROUND * (ROUNDS + 1)) for t in pool]
    pickle.dump(blind, open(cf, "wb"))
blind_curve = [sum(1 for c, _ in blind if c is not None and c <= B_ROUND * (r + 1)) for r in range(ROUNDS + 1)]
found0 = {i: list(p) for i, (c, p) in enumerate(blind) if c is not None and c <= B_ROUND}


def lib_search(task, actions, budget):
    """Blind best-first over ACTIONS (primitives and macros), fewest actions first, with state de-duplication."""
    ins, outs = task["ins"], task["outs"]
    tgt = [len(o) for o in outs]
    tick = itertools.count()
    heap = [(1, next(tick), ins, a, ()) for a in actions]
    heapq.heapify(heap)
    seen, n = {}, 0
    while heap and n < budget:
        k, _, pcur, act, pprefix = heapq.heappop(heap)
        n += 1
        cur, ok = pcur, True
        for s in act:
            f, nxt = FUNCS[s], []
            for x, lt in zip(cur, tgt):
                y = f(x)
                if len(y) < lt or (y and max(max(y), -min(y)) > VAL_CAP):
                    ok = False
                    break
                nxt.append(y)
            if not ok:
                break
            cur = nxt
        if not ok:
            continue
        prefix = pprefix + act
        if cur == outs:
            return n, prefix
        d = len(prefix)
        key = tuple(map(tuple, cur))
        if d >= MAXLEN or seen.get(key, 99) <= d:
            continue
        seen[key] = d
        for a in actions:
            if d + len(a) <= MAXLEN:
                heapq.heappush(heap, (k + 1, next(tick), cur, a, prefix))
    return None, None


def mine(programs, n_macros=24):
    """Library learning: keep the n-grams (n=2,3) that save the most steps across the solved programs."""
    cnt = Counter()
    for p in programs:
        for n in (2, 3):
            for i in range(len(p) - n + 1):
                cnt[tuple(p[i:i + n])] += 1
    scored = sorted(((c * (len(g) - 1), g) for g, c in cnt.items() if c >= 3), reverse=True)
    return [g for _, g in scored[:n_macros]]


def online_loop(kind):
    """Learner is updated the moment a task is solved, so later tasks in the same pass already benefit."""
    proto = BOTH if "both" in kind else HAND
    model = lab.AODE().init_empty(proto.cards) if kind.startswith("aode") else lab.OnlineNeural(proto.cards, seed=seed)
    found, curve, cache = {}, [], {}
    for r in range(ROUNDS + 1):
        for i, t in enumerate(pool):
            if i in found:
                continue
            c, p = lab_search(model, proto, t, B_ROUND, cache=cache)
            if c is not None:
                assert [run(list(p), a) for a in t["ins"]] == t["outs"]
                found[i] = list(p)
                rows, ys = proto.rows_from_task(dict(t, prog=list(p)))
                if kind.startswith("aode"):
                    for row, lab_ in zip(rows, ys):
                        model.add(row, lab_)
                else:
                    model.add_many(rows, ys)
                cache.clear()
        curve.append(len(found))
    return curve


for kind in kinds:
    t_start = time.time()
    if kind.endswith("_online"):
        curve = online_loop(kind)
        print(f"{regime} pool{seed} {kind:18s} solved per pass {curve} | blind same budget {blind_curve} | {time.time()-t_start:.0f}s", flush=True)
        json.dump({"regime": regime, "seed": seed, "kind": kind, "curve": curve, "blind_same_budget_curve": blind_curve,
                   "n_pool": N_POOL, "macros": [], "total_s": time.time() - t_start},
                  open(f"results2_boot_{regime}_{kind}_{seed}.json", "w"))
        continue
    found = dict(found0)
    curve, extra = [len(found)], []
    for r in range(1, ROUNDS + 1):
        t0 = time.time()
        if kind == "library":
            macros = mine(list(found.values()))
            actions = [(s,) for s in range(NPRIM)] + macros
            extra.append(len(macros))
            solve = lambda t: lib_search(t, actions, B_ROUND)
        else:
            ctor, proto = MODELS[kind]
            data = [dict(pool[i], prog=p) for i, p in sorted(found.items())]
            random.Random(seed * 100 + r).shuffle(data)
            k = max(20, len(data) // 10)
            X, y = proto.dataset(data[k:])
            Xv, yv = proto.dataset(data[:k])
            m = ctor().fit(X, y, Xv, yv, proto.cards)
            cache = {}
            solve = lambda t: lab_search(m, proto, t, B_ROUND, cache=cache)
        fit_s = time.time() - t0
        for i, t in enumerate(pool):
            if i in found:
                continue
            c, p = solve(t)
            if c is not None:
                assert [run(list(p), a) for a in t["ins"]] == t["outs"]
                found[i] = list(p)
        curve.append(len(found))
    print(f"{regime} pool{seed} {kind:9s} solved per round {curve} | blind same budget {blind_curve} | {time.time()-t_start:.0f}s"
          + (f" | macros per round {extra}" if extra else ""), flush=True)
    json.dump({"regime": regime, "seed": seed, "kind": kind, "curve": curve, "blind_same_budget_curve": blind_curve,
               "n_pool": N_POOL, "macros": extra, "total_s": time.time() - t_start},
              open(f"results2_boot_{regime}_{kind}_{seed}.json", "w"))
