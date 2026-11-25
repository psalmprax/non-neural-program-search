"""Third study, part C: look-ahead.

At every expanded node the interpreter executes ALL 24 primitives, and a learned scorer judges each
successor state from its features (successor -> target), the current features, the primitive, the
previous token and the depth. Scores are turned into a distribution over successors and used in the
same best-first search. Three cost measures are recorded per task: candidates checked (popped nodes),
primitive executions (24 per expansion) and wall-clock seconds.
"""
import heapq
import itertools
import time

import numpy as np

from dsl import FUNCS, NPRIM, MAXLEN, VAL_CAP, FEAT_CARD
import autofeat

FEATURIZE, FCARDS = autofeat.both, list(FEAT_CARD) + list(autofeat.CARDS)
NF = len(FCARDS)
N_TRAIN_TASKS = 8000          # the scorer shares one model across primitives, so it needs fewer tasks


def successors(cur, tgt):
    out, seen = [], {tuple(map(tuple, cur))}
    for s in range(NPRIM):
        f, nxt, ok = FUNCS[s], [], True
        for x, o in zip(cur, tgt):
            y = f(x)
            if len(y) < len(o) or (y and max(max(y), -min(y)) > VAL_CAP):
                ok = False
                break
            nxt.append(y)
        if not ok:
            continue
        k = tuple(map(tuple, nxt))
        if k in seen:
            continue
        seen.add(k)
        out.append((s, nxt))
    return out


def rows_for(cur, tgt, prev, depth, succ):
    fc = FEATURIZE(cur, tgt)
    return [FEATURIZE(nxt, tgt) + fc + (s, prev, depth) for s, nxt in succ]


def dataset(tasks):
    X, y = [], []
    for t in tasks:
        cur, tgt, prog = t["ins"], t["outs"], t["prog"]
        for j, tok in enumerate(prog):
            if cur == tgt:
                break
            ref = [FUNCS[tok](x) for x in cur]
            succ = successors(cur, tgt)
            if any(nxt == ref for _, nxt in succ):
                X += rows_for(cur, tgt, prog[j - 1] if j else NPRIM, j, succ)
                y += [int(nxt == ref) for _, nxt in succ]
            cur = ref
    return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


class Scorer:
    def fit(self, X, y, Xv, yv, seed=0):
        import lightgbm as lgb
        cat = list(range(X.shape[1]))
        dtr = lgb.Dataset(X, y, categorical_feature=cat, free_raw_data=False)
        dva = lgb.Dataset(Xv, yv, categorical_feature=cat, reference=dtr)
        params = dict(objective="binary", learning_rate=0.1, num_leaves=63, min_data_in_leaf=10, feature_fraction=0.7,
                      bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, cat_smooth=5, min_data_per_group=5,
                      verbose=-1, num_threads=1, seed=seed)
        self.bst = lgb.train(params, dtr, num_boost_round=600, valid_sets=[dva], callbacks=[lgb.early_stopping(30, verbose=False)])
        self.best_it = self.bst.best_iteration
        return self

    def logits(self, rows):
        return self.bst.predict(np.asarray(rows, dtype=np.float64), num_iteration=self.best_it, raw_score=True)


def search(scorer, task, budget, eps=0.02):
    """Returns (candidates, executions, seconds, program) with candidates=None if unsolved."""
    t0 = time.time()
    ins, tgt = task["ins"], task["outs"]
    tick = itertools.count()
    heap, seen = [], {}
    n = ex = 0

    def expand(cur, prefix, nlp):
        nonlocal ex
        succ = successors(cur, tgt)
        ex += NPRIM
        for s, nxt in succ:
            if nxt == tgt:
                return prefix + (s,)
        d = len(prefix)
        if d + 1 >= MAXLEN or not succ:
            return None
        z = scorer.logits(rows_for(cur, tgt, prefix[-1] if prefix else NPRIM, d, succ))
        z = z - z.max()
        p = np.exp(z)
        p = (1 - eps) * p / p.sum() + eps / NPRIM
        for (s, nxt), ps in zip(succ, p):
            heapq.heappush(heap, (nlp - np.log(ps), next(tick), nxt, prefix + (s,)))
        return None

    sol = expand(ins, (), 0.0)
    if sol is not None:
        return 1, ex, time.time() - t0, sol
    while heap and n < budget:
        nlp, _, cur, prefix = heapq.heappop(heap)
        n += 1
        key = tuple(map(tuple, cur))
        if seen.get(key, 99) <= len(prefix):
            continue
        seen[key] = len(prefix)
        sol = expand(cur, prefix, nlp)
        if sol is not None:
            return n + 1, ex, time.time() - t0, sol
    return None, ex, time.time() - t0, None


def run(train, val, test, seed, budget, record):
    t0 = time.time()
    X, y = dataset(train[:N_TRAIN_TASKS])
    Xv, yv = dataset(val[:600])
    rows_s = time.time() - t0
    t0 = time.time()
    sc = Scorer().fit(X, y, Xv, yv, seed)
    fit_s = time.time() - t0
    res = [search(sc, t, budget) for t in test]
    record("lookahead", [r[0] for r in res], [r[3] for r in res],
           dict(execs=[r[1] for r in res], secs=[r[2] for r in res], rows=int(len(y)), rows_s=rows_s, fit_s=fit_s,
                search_s=float(sum(r[2] for r in res))))
