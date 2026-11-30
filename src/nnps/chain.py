"""The self-improvement loop on the chain language (list -> list programs of the 24 primitives in dsl.py).

Ported from the study scripts (run10_loop.py, arm ALLd) into one parameterised class, with no
environment switches: the plan (nnps.config) decides every part. With the default plan the result is
identical, task by task, to study 13's all-parts loop; with neural_allowed, to study 15's trees & neural
net loop (checked by nnps.regress).

Each round: mine a library from the solutions, use it as actions, build features (120 from programs over
the primitives, up to 40 that use a library piece), add practice tasks sampled from the system's own
action distribution, train the guide on solutions segmented into actions, and search every unsolved
task with best-first search, the interpreter carrying the state. Every solution is re-executed.
"""
import heapq, itertools, random, time
from collections import Counter

import numpy as np

from dsl import make_dataset, sample_inputs, FUNCS, NAMES, NPRIM, MAXLEN, VAL_CAP, run
import featsynth as FS
import manylearn as ML
import manyops as M

N_MACROS, K_BASE, K_ADD, TOP_MI = 24, 120, 40, 300
BETA_GEN = 0.03                      # matching sharpness on generated features (chosen on development seed 100)
_rng = random.Random(0)
BATTERY = [[_rng.randint(-9, 9) for _ in range(_rng.randint(0, 9))] for _ in range(80)]


def pool_for(seed, n=1000, regime="idiom"):
    """The task pools of the studies: pools 10-14 are the test pools, 100 the development pool."""
    return make_dataset(n, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)


def compose(seq):
    fs = [FUNCS[s] for s in seq]

    def f(x):
        for g in fs:
            x = g(x)
        return x
    return f


class Actions:
    """The 24 primitives plus library pieces that behave differently from every primitive and earlier piece."""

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
    """Library: the 2- and 3-step sequences that save most steps across the solutions (study 2's miner)."""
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


class GeoMean:
    """Ensemble guide: geometric mean of two guides' action probabilities, renormalised."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def p(self, row):
        q = np.sqrt(np.maximum(self.a.p(row), 1e-300) * np.maximum(self.b.p(row), 1e-300))
        return q / q.sum()


DEPTH_BANDS = ((0,), (1, 2), (3, 4, 5, 6))          # depth in primitive steps; fixed before study 16


class DepthGuide:
    """A separate guide per depth band (the scoring model chosen by the level of the branching decision,
    as in Microsoft's neural-guided deductive search patent, US 11,132,180), optionally combined with the
    shared guide by a geometric mean. The depth is the last column of a row."""

    def __init__(self, bands, shared, with_shared):
        self.band = {d: i for i, b in enumerate(DEPTH_BANDS) for d in b}
        self.bands, self.shared, self.with_shared = bands, shared, with_shared

    def p(self, row):
        m = self.bands[self.band.get(int(row[-1]), len(DEPTH_BANDS) - 1)]
        if m is None:
            return self.shared.p(row)
        q = m.p(row)
        if self.with_shared:
            q = np.sqrt(np.maximum(q, 1e-300) * np.maximum(self.shared.p(row), 1e-300))
        return q / q.sum()


class SeqPrior:
    """log P(action | primitive tokens so far) under a sequence model: the product over the action's tokens."""

    def __init__(self, model, A):
        self.m, self.A, self.c = model, A, {}

    def logp_actions(self, toks):
        v = self.c.get(toks)
        if v is None:
            st = self.m.start()
            for t in toks:
                st = self.m.step(st, t)
            v = np.zeros(self.A.K)
            for a in range(self.A.K):
                s2, lp = st, 0.0
                for t in self.A.seqs[a]:
                    lp += np.log(max(self.m.dist(s2)[t], 1e-12))
                    s2 = self.m.step(s2, t)
                v[a] = lp
            self.c[toks] = v
        return v


def fit_seq(name, solutions, seed):
    """A sequence model (seqmodels.py) over the solved programs; 10% held out for early stopping."""
    import seqmodels as SM
    sols = [list(p) for p in solutions]
    random.Random(seed).shuffle(sols)
    k = max(10, len(sols) // 10)
    if "&" in name:
        return SM.Ensemble([SM.make(x, len(NAMES) + 1, seed=seed).fit(sols[k:], sols[:k]) for x in name.split("&")], "geo")
    return SM.make(name, len(NAMES) + 1, seed=seed).fit(sols[k:], sols[:k])


def search(A, policy, rowfn, task, budget, eps=0.02, cache=None, prior=None, lam=0.25):
    """Best-first search over action sequences. The interpreter carries each prefix's state; prefixes whose
    outputs are too short or too large are dropped; a state seen at a smaller depth is not expanded again.
    Returns (candidates used, program in primitives, primitive executions) or (None, None, executions)."""
    ins, outs, K = task["ins"], task["outs"], A.K
    tl = [len(o) for o in outs]
    tick, heap, seen = itertools.count(), [], {}
    cache = {} if cache is None else cache
    execs = 0

    def expand(prefix, cur, depth, nlp):
        r = rowfn(cur, outs, prefix[-1] if prefix else K, depth)
        if prior is None:
            p = cache.get(r)
            if p is None:
                p = cache[r] = -np.log((1 - eps) * policy.p(r) + eps / K)
        else:
            q = cache.get(r)
            if q is None:
                q = cache[r] = policy.p(r)
            q = q * np.exp(lam * prior.logp_actions(tuple(s for b in prefix for s in A.seqs[b])))
            p = -np.log((1 - eps) * q / q.sum() + eps / K)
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


def practice_tasks(A, solutions, rng, n, seq_dream=""):
    """Practice tasks from the system's own action distribution (or from a sequence model). Returns
    (tasks, primitive executions spent making them)."""
    def keep(prog):
        ins = sample_inputs(rng)
        outs = [run(prog, x) for x in ins]
        ex = len(prog) * len(ins)
        if any(o is None for o in outs) or sum(1 for o in outs if o) < 4 or sum(len(o) for o in outs) < 6:
            return None, ex
        if len({tuple(o) for o in outs}) < 3 or outs == ins or max(abs(v) for o in outs for v in o) > 999:
            return None, ex
        return {"prog": prog, "ins": ins, "outs": outs}, ex

    out, ex = [], 0
    if seq_dream:
        m, nprng = fit_seq(seq_dream, solutions, rng.randrange(10 ** 6)), np.random.default_rng(rng.randrange(10 ** 6))
        while len(out) < n:
            prog = m.sample(nprng, MAXLEN)
            if not prog:
                continue
            t, e = keep(prog)
            ex += e
            if t:
                out.append(t)
        return out, ex
    cnt = Counter(a for p in solutions for a in A.segment(p))
    w = np.array([cnt.get(a, 0) + 1.0 for a in range(A.K)])
    lens = Counter(len(p) for p in solutions)
    L_choices, L_w = list(lens.keys()), list(lens.values())
    while len(out) < n:
        target_len = rng.choices(L_choices, L_w)[0]
        prog = []
        while len(prog) < target_len:
            a = rng.choices(range(A.K), w)[0]
            if len(prog) + A.lens[a] <= MAXLEN:
                prog += list(A.seqs[a])
        t, e = keep(prog)
        ex += e
        if t:
            out.append(t)
    return out, ex


class ChainLoop:
    """The self-improvement loop, configured by an nnps.config.Plan."""

    def __init__(self, plan, eps=0.02, log=print):
        assert MAXLEN == 7, "the chain language runs with programs of up to 7 steps (set TN_MAXLEN=7)"
        self.plan, self.eps, self.log = plan, eps, log

    def _round0(self, pool, kind):
        P0 = Actions([])
        if kind == "blind":
            pol, rowfn = M.Blind(P0.K), (lambda cur, tgt, prev, d: (prev, d))
        else:
            kit = FS.list_kit()
            specs = FS.build_pool(kit, "sym", "full+val")
            Fr, Fd = FS.Featurizer(specs, kit), FS.Featurizer(specs, kit)
            pol = ML.Match(P0, len(specs), beta=BETA_GEN, featurize=lambda c, t: Fd([c], t))
            rowfn = lambda cur, tgt, prev, d: Fr([cur], tgt) + (prev, d)
        cache = {}
        r0 = [search(P0, pol, rowfn, t, self.plan.budget, eps=self.eps, cache=cache) for t in pool]
        return {i: p for i, (c, p, e) in enumerate(r0) if c is not None}, sum(e for _, _, e in r0)

    def _guide(self, A, proto, X, y, Xv, yv, seed):
        g = self.plan.guide
        trees = ML.PerOpTrees(A.K, range(A.K), seed=seed).fit(X, y, Xv, yv)
        if self.plan.depth_guides:                     # study 16: trees per depth band (bands with little data use the shared trees)
            assert g == "trees", "depth-specific guides are built from trees"
            bands = []
            for b in DEPTH_BANDS:
                m, mv = np.isin(X[:, -1], b), np.isin(Xv[:, -1], b)
                bands.append(ML.PerOpTrees(A.K, range(A.K), seed=seed).fit(X[m], y[m], Xv[mv], yv[mv])
                             if m.sum() >= 200 and mv.sum() >= 20 else None)
            return DepthGuide(bands, trees, self.plan.depth_guides == "split&shared")
        if g == "trees":
            return trees
        enc = {"trees&nn": "mlp", "trees&tt": "tt"}[g]
        kw = dict(r=32, norm=0, init=0.01, lr=1e-3) if enc == "tt" else {}
        second = ML.TwoTower(A.K, range(A.K), proto.cards, encoder=enc, op_inputs="id", seed=seed, **kw).fit(X, y, Xv, yv)
        return GeoMean(trees, second)

    def run(self, pool, seed):
        P, t_start = self.plan, time.time()
        found0, execs = self._round0(pool, P.round0)
        found = dict(found0)
        solved_round = {i: 0 for i in found}
        curve, info = [len(found)], []
        self.log(f"round 0 ({P.round0}): {len(found)} of {len(pool)} solved")
        for r in range(1, P.rounds + 1):
            ts = time.time()
            A = Actions(mine(list(found.values())) if P.library_actions else [])
            data = [dict(pool[i], prog=p) for i, p in sorted(found.items())]
            random.Random(seed * 100 + r).shuffle(data)
            k = max(20, len(data) // 10)
            tr, va = data[k:], data[:k]
            dream_ex = 0
            if P.practice_tasks:
                dr, dream_ex = practice_tasks(A, list(found.values()), random.Random(seed * 1000 + r), P.practice_tasks, P.seq_dream)
                tr = tr + dr
                random.Random(seed * 7 + r).shuffle(tr)
            kit = kit_for(A)
            mk = lambda F: Proto(A, F)
            sel_tr = tr[:3000]
            base, _ = FS.select(sel_tr, FS.Kit(FUNCS, NAMES, ["cur"]), "full", mk, A.K, 2, K=K_BASE, top_mi=TOP_MI, seed=seed)
            sel = base
            if P.library_features:
                cand = [s for s in FS.build_pool(kit, "full") if s[3] >= NPRIM or s[4] >= NPRIM]
                if cand:
                    sel, _ = FS.select_added(sel_tr, kit, base, cand, mk, A.K, 2, K_add=K_ADD, top_mi=TOP_MI, seed=seed)
            proto = Proto(A, FS.Featurizer(sel, kit))
            X, y = proto.dataset(tr)
            Xv, yv = proto.dataset(va)
            pol = self._guide(A, proto, X, y, Xv, yv, seed)
            fit_s = time.time() - ts
            ts2, cache, ex = time.time(), {}, 0
            prior = SeqPrior(fit_seq(P.seq_prior, list(found.values()), seed * 31 + r), A) if P.seq_prior else None
            for i, t in enumerate(pool):
                if i in found:
                    continue
                c, p, e = search(A, pol, proto.row, t, P.budget, eps=self.eps, cache=cache, prior=prior, lam=P.seq_lambda)
                ex += e
                if c is not None:
                    assert len(p) <= MAXLEN and [run(list(p), a) for a in t["ins"]] == t["outs"]   # re-execute every solution
                    found[i] = list(p)
                    solved_round[i] = r
            execs += ex + dream_ex
            info.append({"round": r, "dream_executions": int(dream_ex), "n_actions": A.K, "n_features": len(sel),
                         "features_using_library": len(sel) - len(base), "fit_s": fit_s, "search_s": time.time() - ts2,
                         "executions": int(ex), "solved": len(found)})
            curve.append(len(found))
            self.log(f"round {r}: {len(found)} solved, {A.K} actions, {len(sel)} features, guide {P.guide}")
        n = len(pool)
        return {"curve": curve, "solved_round": [solved_round.get(i) for i in range(n)],
                "progs": [None if i not in found else [NAMES[s] for s in found[i]] for i in range(n)],
                "rounds": info, "executions": int(execs), "total_s": time.time() - t_start}
