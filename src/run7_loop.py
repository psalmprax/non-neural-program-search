"""Seventh study: the self-improvement loop with its learned library used as ACTIONS, guided by a policy
that scores every action from a description of its behaviour.

Background: in study 2 a mined library used as extra actions (with blind search) made the loop worse;
in study 5 the same kind of library helped only as perception (feature programs); in study 6 a model
that scores operations from their behaviour description could rank operations it was never trained on.
Question: with such a policy, does the library as actions make the loop compound faster?

Loop rules as in studies 1, 2 and 5: 1,000 tasks, no reference programs shown, round 0 = blind search
over the 24 primitives with 300 candidates per task, then 5 rounds of (learn from own solutions -> 300
more candidates on every unsolved task). A candidate is one popped search node, whether its action is a
primitive or a library entry; primitive executions are recorded as well. Programs may use at most
MAXLEN primitive steps in total.

Arms (situation features identical in all: hand-written + grammar + exact differences):
   P_tree   24 primitives as actions, per-action trees
   P_tt     24 primitives as actions, tensor train over (situation, action description)
   L_tree   primitives + library as actions, per-action trees
   L_tt     primitives + library as actions, tensor train over (situation, action description)
   L_blind  primitives + library as actions, blind (the study-2 result, repeated)
   blind    primitives only, blind, same total budget
The library is re-mined every round from the solutions found so far (study-2 miner: the up-to-24
n-grams, n = 2 or 3, that save the most steps; entries behaving like a primitive or an earlier entry are
dropped). Training rows come from the system's own solutions segmented greedily into the current actions
(longest library entry first).

Usage: TN_MAXLEN=<5|7> python3 run7_loop.py <regime> <pool_seed> <arms> [tag]
Pool seeds 10-14 are this study's fresh pools; 100 is development.
"""
import paths  # results are read from and written to ../results
import heapq, itertools, json, os, random, sys, time
from collections import Counter

import numpy as np

from dsl import make_dataset, FUNCS, NAMES, NPRIM, MAXLEN, VAL_CAP, run
import manyops as M
import manylearn as ML

regime, seed, arms = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
tag = sys.argv[4] if len(sys.argv) > 4 else ""
N_POOL, B_ROUND, ROUNDS, N_MACROS = int(os.environ.get("N_POOL", 1000)), 300, 5, 24
pool = make_dataset(N_POOL, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)
fname = f"results7_loop_{regime}_L{MAXLEN}_{seed}{tag}.json"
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
    """Primitives (as 1-tuples) plus library entries; `funcs` lets manyops.descriptors describe them."""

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
        self.names = ["[" + ">".join(NAMES[s] for s in g) + "]" if len(g) > 1 else NAMES[g[0]] for g in self.seqs]

    def segment(self, prog):
        """Greedy left-to-right segmentation of a primitive program into actions, longest entry first."""
        by = {g: i for i, g in enumerate(self.seqs)}
        out, i = [], 0
        while i < len(prog):
            for n in (3, 2, 1):
                g = tuple(prog[i:i + n])
                if len(g) == n and g in by:
                    out.append(by[g])
                    i += n
                    break
        return out


def mine(programs, n_macros=N_MACROS):
    cnt = Counter()
    for p in programs:
        for n in (2, 3):
            for i in range(len(p) - n + 1):
                cnt[tuple(p[i:i + n])] += 1
    scored = sorted(((c * (len(g) - 1), g) for g, c in cnt.items() if c >= 3), reverse=True)
    return [g for _, g in scored[:n_macros]]


def row(A, cur, outs, prev, depth):
    return M.situation(cur, outs) + (prev, depth)


def row_cards(A):
    return M.SIT_CARD + [A.K + 1, MAXLEN]


def dataset(A, tasks):
    X, y = [], []
    for t in tasks:
        cur, prev, depth = t["ins"], A.K, 0
        for a in A.segment(t["prog"]):
            if cur == t["outs"]:
                break
            X.append(row(A, cur, t["outs"], prev, depth))
            y.append(a)
            for s in A.seqs[a]:
                cur = [FUNCS[s](x) for x in cur]
            prev, depth = a, depth + A.lens[a]
    return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


def search(A, policy, task, budget, eps=0.02, cache=None):
    """Best-first over action prefixes by prefix probability; depth counted in primitive steps; duplicate
    states merged; lists shorter than their target pruned. Returns (candidates, primitive program, executions)."""
    ins, outs, K = task["ins"], task["outs"], A.K
    tl = [len(o) for o in outs]
    tick, heap, seen = itertools.count(), [], {}
    cache = {} if cache is None else cache
    execs = 0

    def expand(prefix, cur, depth, nlp):
        r = row(A, cur, outs, prefix[-1] if prefix else K, depth)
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


class Product:
    """Product of experts: a trained policy times the training-free matching policy."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def p(self, r):
        q = self.a.p(r) * self.b.p(r)
        return q / q.sum()


def make_policy(kind, A, X, y, Xv, yv):
    if kind == "blind":
        return M.Blind(A.K)
    if kind == "match":
        return ML.Match(A, len(M.SIT_CARD), beta=0.5)
    if kind == "tree":
        return ML.PerOpTrees(A.K, range(A.K), seed=seed).fit(X, y, Xv, yv)
    D, Dc = M.descriptors(A)
    bs = min(512, max(16, len(y) // 8))      # early rounds have few solutions: keep several gradient steps per epoch
    return ML.TwoTower(A.K, range(A.K), row_cards(A), D, Dc, encoder="tt", op_inputs="desc", seed=seed,
                       r=32, norm=0, init=0.01, lr=1e-3, batch=bs).fit(X, y, Xv, yv)


P0 = Actions([])
ROUND0 = {}


def round0(kind):
    """Round 0 before any learning: blind search, or (suffix +m0) the training-free matching policy."""
    if kind not in ROUND0:
        t0 = time.time()
        pol = M.Blind(P0.K) if kind == "blind" else ML.Match(P0, len(M.SIT_CARD), beta=0.5)
        r0 = [search(P0, pol, t, B_ROUND) for t in pool]
        ROUND0[kind] = ({i: p for i, (c, p, e) in enumerate(r0) if c is not None}, sum(e for _, _, e in r0))
        print(f"# {regime} L{MAXLEN} pool {seed}: round 0 ({kind}, {B_ROUND} candidates) solved {len(ROUND0[kind][0])} in {time.time()-t0:.0f}s", flush=True)
    return ROUND0[kind]

for arm in arms:
    t_start = time.time()
    if arm in ("blind", "match"):              # no learning, same total budget
        res = [search(P0, make_policy(arm, P0, None, None, None, None), t, B_ROUND * (ROUNDS + 1)) for t in pool]
        rounds = [None if c is None else (c - 1) // B_ROUND for c, _, _ in res]
        curve = [sum(1 for x in rounds if x is not None and x <= r) for r in range(ROUNDS + 1)]
        out["arms"][arm] = {"curve": curve, "solved_round": rounds, "progs": [None if p is None else [NAMES[s] for s in p] for _, p, _ in res],
                            "executions": int(sum(e for _, _, e in res)), "total_s": time.time() - t_start}
        print(f"{regime} L{MAXLEN} pool{seed} {arm:7s} {curve} | {time.time()-t_start:.0f}s", flush=True)
        json.dump(out, open(fname, "w"))
        continue
    base, *opts = arm.split("+")                 # options: m0 = matching in round 0, mx = trained policy x matching
    use_lib, kind = base[0] == "L", base.split("_")[1]
    found0, exec0 = round0("match" if "m0" in opts else "blind")
    found = dict(found0)
    solved_round = {i: 0 for i in found}
    curve, info, execs = [len(found)], [], exec0
    for r in range(1, ROUNDS + 1):
        ts = time.time()
        A = Actions(mine(list(found.values()))) if use_lib else P0
        data = [dict(pool[i], prog=p) for i, p in sorted(found.items())]
        random.Random(seed * 100 + r).shuffle(data)
        k = max(20, len(data) // 10)
        X, y = dataset(A, data[k:])
        Xv, yv = dataset(A, data[:k])
        pol = make_policy(kind, A, X, y, Xv, yv)
        if "mx" in opts:
            pol = Product(pol, make_policy("match", A, X, y, Xv, yv))
        fit_s = time.time() - ts
        ts2, cache, used, ex = time.time(), {}, 0, 0
        for i, t in enumerate(pool):
            if i in found:
                continue
            c, p, e = search(A, pol, t, B_ROUND, cache=cache)
            used += c if c is not None else B_ROUND
            ex += e
            if c is not None:
                assert len(p) <= MAXLEN and [run(list(p), a) for a in t["ins"]] == t["outs"]       # re-execute every solution
                found[i] = list(p)
                solved_round[i] = r
        execs += ex
        lib_used = sum(1 for i, rr in solved_round.items() if rr == r and any(A.lens[a] > 1 for a in A.segment(found[i])))
        info.append({"round": r, "n_actions": A.K, "library": A.names[NPRIM:], "train_rows": int(len(y)), "fit_s": fit_s,
                     "search_s": time.time() - ts2, "candidates": int(used), "executions": int(ex), "solved": len(found),
                     "new_solutions_using_library": lib_used})
        curve.append(len(found))
    out["arms"][arm] = {"curve": curve, "solved_round": [solved_round.get(i) for i in range(N_POOL)],
                        "progs": [None if i not in found else [NAMES[s] for s in found[i]] for i in range(N_POOL)],
                        "rounds": info, "executions": int(execs), "total_s": time.time() - t_start}
    print(f"{regime} L{MAXLEN} pool{seed} {arm:7s} {curve} | {time.time()-t_start:.0f}s | actions {[x['n_actions'] for x in info]} | "
          f"new solutions using the library {[x['new_solutions_using_library'] for x in info]} | executions {execs}", flush=True)
    json.dump(out, open(fname, "w"))
