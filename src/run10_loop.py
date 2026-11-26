"""Tenth study: one loop with every part that helped, and nothing hand-written in the guide.

Each round the loop (rules of studies 1, 2, 5 and 7: 1,000 tasks, 300 candidates per task per round,
learning only from its own solutions):
  1. mines a library from its solutions (study-2 miner, up to 24 two- or three-step sequences);
  2. uses the library as ACTIONS (study 7): actions = 24 primitives + library entries;
  3. builds its own FEATURES (studies 4 and 5): 120 selected from programs over the primitives, plus up
     to 40 that use a library entry as transform (stage-wise, nothing displaced);
  4. trains per-action boosted trees on its own solutions segmented into the current actions.
Round 0 (before anything is learned) is searched either blindly or by training-free MATCHING (study 8)
on generated features: the needed transformation against what each primitive does, described by the
same generated features (no hand-written features anywhere in the guide).

Arms:  ALL      everything above, round 0 by matching
       ALL_b0   everything above, round 0 blind
       ALLx     as ALL, and in every round the trees are combined with matching: p_trees * p_match ** 0.25
Usage: TN_MAXLEN=7 python3 run10_loop.py <regime> <pool_seed> <arms> [tag]
"""
import paths  # results are read from and written to ../results
import heapq, itertools, json, os, random, sys, time
from collections import Counter

import numpy as np

from dsl import make_dataset, FUNCS, NAMES, NPRIM, MAXLEN, VAL_CAP, run
import featsynth as FS
import manylearn as ML
import manyops as M

regime, seed, arms = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
tag = sys.argv[4] if len(sys.argv) > 4 else ""
N_POOL, B_ROUND, ROUNDS, N_MACROS, K_BASE, K_ADD, TOP_MI = int(os.environ.get("N_POOL", 1000)), 300, 5, 24, 120, 40, 300
BETA_GEN = 0.03                                     # matching sharpness on generated features, chosen on development seed 100
pool = make_dataset(N_POOL, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)
fname = f"results10_loop_{regime}_L{MAXLEN}_{seed}{tag}.json"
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


class Actions:
    def __init__(self, macros):
        self.seqs = [(s,) for s in range(NPRIM)]
        sig = lambda f: tuple(tuple(f(b)) for b in BATTERY)
        seen = {tuple(map(tuple, BATTERY))} | {sig(f) for f in FUNCS}
        for g in macros:
            sg = sig(compose(g))
            if sg in seen or all(len(v) == 0 for v in sg):
                continue
            seen.add(sg)
            self.seqs.append(tuple(g))
        self.K = len(self.seqs)
        self.funcs = [compose(g) for g in self.seqs]
        self.lens = [len(g) for g in self.seqs]
        self.by = {g: i for i, g in enumerate(self.seqs)}

    def segment(self, prog):
        out, i = [], 0
        while i < len(prog):
            for n in (3, 2, 1):
                g = tuple(prog[i:i + n])
                if len(g) == n and g in self.by:
                    out.append(self.by[g])
                    i += n
                    break
        return out


def mine(programs):
    cnt = Counter()
    for p in programs:
        for n in (2, 3):
            for i in range(len(p) - n + 1):
                cnt[tuple(p[i:i + n])] += 1
    scored = sorted(((c * (len(g) - 1), g) for g, c in cnt.items() if c >= 3), reverse=True)
    return [g for _, g in scored[:N_MACROS]]


class Proto:
    """Rows = featurizer(state, target) + (previous action, depth in primitive steps); labels = actions."""

    def __init__(self, A, F):
        self.A, self.F = A, F
        self.cards = F.cards + [A.K + 1, MAXLEN]

    def row(self, cur, tgt, prev, depth):
        return self.F([cur], tgt) + (prev, depth)

    def dataset(self, tasks):
        A, X, y = self.A, [], []
        for t in tasks:
            cur, prev, depth = t["ins"], A.K, 0
            for a in A.segment(t["prog"]):
                if cur == t["outs"]:
                    break
                X.append(self.row(cur, t["outs"], prev, depth))
                y.append(a)
                for s in A.seqs[a]:
                    cur = [FUNCS[s](x) for x in cur]
                prev, depth = a, depth + A.lens[a]
        return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


def search(A, policy, rowfn, task, budget, eps=0.02, cache=None):
    ins, outs, K = task["ins"], task["outs"], A.K
    tl = [len(o) for o in outs]
    tick, heap, seen = itertools.count(), [], {}
    cache = {} if cache is None else cache
    execs = 0

    def expand(prefix, cur, depth, nlp):
        r = rowfn(cur, outs, prefix[-1] if prefix else K, depth)
        p = cache.get(r)
        if p is None:
            p = cache[r] = -np.log((1 - eps) * policy.p(r) + eps / K)
        for a in range(K):
            if depth + A.lens[a] <= MAXLEN:
                heapq.heappush(heap, (nlp + p[a], next(tick), cur, a, prefix, depth))

    expand((), ins, 0, 0.0)
    n = 0
    while heap and n < budget:
        nlp, _, cur, a, prefix, depth = heapq.heappop(heap)
        n += 1
        ok = True
        for s in A.seqs[a]:
            f, nxt = FUNCS[s], []
            execs += 1
            for x, lt in zip(cur, tl):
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
        prefix, depth = prefix + (a,), depth + A.lens[a]
        if cur == outs:
            return n, [s for b in prefix for s in A.seqs[b]], execs
        if depth >= MAXLEN:
            continue
        key = tuple(map(tuple, cur))
        if seen.get(key, 99) <= depth:
            continue
        seen[key] = depth
        expand(prefix, cur, depth, nlp)
    return None, None, execs


def kit_for(A):
    """Feature transforms: the 24 primitives, plus every library entry of the current action set."""
    fns, names = list(FUNCS), list(NAMES)
    for g in A.seqs[NPRIM:]:
        fns.append(compose(g))
        names.append("[" + ">".join(NAMES[s] for s in g) + "]")
    return FS.Kit(fns, names, ["cur"])


P0 = Actions([])
ROUND0 = {}
_GKIT = FS.list_kit()
_GSPECS = FS.build_pool(_GKIT, "sym", "full+val")
_GROW, _GDESC = FS.Featurizer(_GSPECS, _GKIT), FS.Featurizer(_GSPECS, _GKIT)


def round0(kind):
    if kind not in ROUND0:
        t0 = time.time()
        if kind == "blind":
            pol, rowfn = M.Blind(P0.K), (lambda cur, tgt, prev, d: (prev, d))
        else:
            kit = FS.list_kit()
            specs = FS.build_pool(kit, "sym", "full+val")
            Fr, Fd = FS.Featurizer(specs, kit), FS.Featurizer(specs, kit)
            pol = ML.Match(P0, len(specs), beta=BETA_GEN, featurize=lambda c, t: Fd([c], t))
            rowfn = lambda cur, tgt, prev, d: Fr([cur], tgt) + (prev, d)
        cache = {}
        r0 = [search(P0, pol, rowfn, t, B_ROUND, cache=cache) for t in pool]
        ROUND0[kind] = ({i: p for i, (c, p, e) in enumerate(r0) if c is not None}, sum(e for _, _, e in r0))
        print(f"# {regime} L{MAXLEN} pool {seed}: round 0 ({kind}) solved {len(ROUND0[kind][0])} in {time.time()-t0:.0f}s", flush=True)
    return ROUND0[kind]


for arm in arms:
    t_start = time.time()
    found0, execs = round0("blind" if arm == "ALL_b0" else "match")
    found = dict(found0)
    solved_round = {i: 0 for i in found}
    curve, info = [len(found)], []
    for r in range(1, ROUNDS + 1):
        ts = time.time()
        A = Actions(mine(list(found.values())))
        data = [dict(pool[i], prog=p) for i, p in sorted(found.items())]
        random.Random(seed * 100 + r).shuffle(data)
        k = max(20, len(data) // 10)
        tr, va = data[k:], data[:k]
        kit = kit_for(A)
        mk = lambda F: Proto(A, F)
        base, _ = FS.select(tr, FS.Kit(FUNCS, NAMES, ["cur"]), "full", mk, A.K, 2, K=K_BASE, top_mi=TOP_MI, seed=seed)
        cand = [s for s in FS.build_pool(kit, "full") if s[3] >= NPRIM or s[4] >= NPRIM]
        sel, _ = FS.select_added(tr, kit, base, cand, mk, A.K, 2, K_add=K_ADD, top_mi=TOP_MI, seed=seed) if cand else (base, None)
        F = FS.Featurizer(sel, kit)
        proto = Proto(A, F)
        X, y = proto.dataset(tr)
        Xv, yv = proto.dataset(va)
        pol = ML.PerOpTrees(A.K, range(A.K), seed=seed).fit(X, y, Xv, yv)
        rowfn = proto.row
        if arm == "ALLx":                     # hybrid: trees x training-free matching on generated features
            nsel = len(sel) + 2
            mg = ML.Match(A, len(_GSPECS), beta=BETA_GEN, featurize=lambda c, t: _GDESC([c], t))
            pol = ML.Mix(ML.Cols(pol, list(range(nsel))), ML.Cols(mg, list(range(nsel, nsel + len(_GSPECS)))), 0.25, "prod")
            rowfn = lambda cur, tgt, prev, d: proto.row(cur, tgt, prev, d) + _GROW([cur], tgt)
        fit_s = time.time() - ts
        ts2, cache, ex = time.time(), {}, 0
        for i, t in enumerate(pool):
            if i in found:
                continue
            c, p, e = search(A, pol, rowfn, t, B_ROUND, cache=cache)
            ex += e
            if c is not None:
                assert len(p) <= MAXLEN and [run(list(p), a) for a in t["ins"]] == t["outs"]       # re-execute every solution
                found[i] = list(p)
                solved_round[i] = r
        execs += ex
        info.append({"round": r, "n_actions": A.K, "n_features": len(sel), "features_using_library": len(sel) - len(base),
                     "fit_s": fit_s, "search_s": time.time() - ts2, "executions": int(ex), "solved": len(found)})
        curve.append(len(found))
    out["arms"][arm] = {"curve": curve, "solved_round": [solved_round.get(i) for i in range(N_POOL)],
                        "progs": [None if i not in found else [NAMES[s] for s in found[i]] for i in range(N_POOL)],
                        "rounds": info, "executions": int(execs), "total_s": time.time() - t_start}
    print(f"{regime} L{MAXLEN} pool{seed} {arm:6s} {curve} | {time.time()-t_start:.0f}s | actions {[x['n_actions'] for x in info]} | "
          f"library features {[x['features_using_library'] for x in info]} | executions {execs}", flush=True)
    json.dump(out, open(fname, "w"))
