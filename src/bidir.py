"""Third study, part B: backward search through invertible steps.

A search node holds a prefix (applied to the inputs -> `cur`) and a suffix of invertible primitives
(un-applied from the outputs -> `tgt`). Moves: append a primitive to the prefix (24 forward moves), or
strip one more invertible primitive off the target (8 backward moves). Solved when cur == tgt.
The policy sees features of (cur -> tgt), the last forward token, the last stripped token and the
number of moves used; it is trained on every (prefix, invertible-suffix) split of the reference
programs. Forward-only search is the same code with the backward moves switched off.
"""
import heapq
import itertools
import time

import numpy as np

from dsl import FUNCS, NPRIM, MAXLEN, VAL_CAP, TOK, FEAT_CARD
import autofeat
import klearn

FEATURIZE, FCARDS = autofeat.both, list(FEAT_CARD) + list(autofeat.CARDS)


def _inv_mul(k):
    return lambda y: [v // k for v in y] if all(v % k == 0 for v in y) else None


INV = {TOK["rev"]: lambda y: y[::-1], TOK["add1"]: lambda y: [v - 1 for v in y], TOK["sub1"]: lambda y: [v + 1 for v in y],
       TOK["neg"]: lambda y: [-v for v in y], TOK["mul2"]: _inv_mul(2), TOK["mul3"]: _inv_mul(3),
       TOK["cumsum"]: lambda y: [y[i] - (y[i - 1] if i else 0) for i in range(len(y))],
       TOK["rotl"]: lambda y: y[-1:] + y[:-1]}
INVERTIBLE = sorted(INV)                      # primitive ids
BACK_ID = {t: NPRIM + i for i, t in enumerate(INVERTIBLE)}
NB = len(INVERTIBLE)
NONE_BACK = NB
CARDS = FCARDS + [NPRIM + 1, NB + 1, MAXLEN]


def row(cur, tgt, prefix, suffix):
    return (tuple(FEATURIZE(cur, tgt)) + (prefix[-1] if prefix else NPRIM,
            INVERTIBLE.index(suffix[0]) if suffix else NONE_BACK, len(prefix) + len(suffix)))


def dataset(tasks, backward=True):
    X, y = [], []
    for t in tasks:
        prog, states = t["prog"], [t["ins"]]
        for tok in prog:
            states.append([FUNCS[tok](x) for x in states[-1]])
        L = len(prog)
        kmin = L
        if backward:
            while kmin > 0 and prog[kmin - 1] in INV:
                kmin -= 1
        for k in range(max(kmin, 1), L + 1):
            suffix = tuple(prog[k:])
            for j in range(k):
                if states[j] == states[k]:
                    continue
                r = row(states[j], states[k], tuple(prog[:j]), suffix)
                X.append(r)
                y.append(prog[j])
                if backward and prog[k - 1] in INV:
                    X.append(r)
                    y.append(BACK_ID[prog[k - 1]])
    return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


def search(policy, task, budget, backward=True, eps=0.02, cache=None):
    ins, outs = task["ins"], task["outs"]
    K = NPRIM + NB if backward else NPRIM
    tick = itertools.count()
    heap, seen = [], {}
    cache = {} if cache is None else cache

    def expand(cur, tgt, prefix, suffix, nlp):
        r = row(cur, tgt, prefix, suffix)
        p = cache.get(r)
        if p is None:
            p = cache[r] = -np.log((1 - eps) * policy.p(r) + eps / K)
        for s in range(K):
            heapq.heappush(heap, (nlp + p[s], next(tick), cur, tgt, s, prefix, suffix))

    expand(ins, outs, (), (), 0.0)
    n = 0
    while heap and n < budget:
        nlp, _, cur, tgt, s, prefix, suffix = heapq.heappop(heap)
        n += 1
        if s < NPRIM:
            f, new, ok = FUNCS[s], [], True
            for x, o in zip(cur, tgt):
                y = f(x)
                if len(y) < len(o) or (y and max(max(y), -min(y)) > VAL_CAP):
                    ok = False
                    break
                new.append(y)
            if not ok:
                continue
            cur, prefix = new, prefix + (s,)
        else:
            tok = INVERTIBLE[s - NPRIM]
            f, new, ok = INV[tok], [], True
            for x, o in zip(cur, tgt):
                y = f(o)
                if y is None or len(x) < len(y):
                    ok = False
                    break
                new.append(y)
            if not ok:
                continue
            tgt, suffix = new, (tok,) + suffix
        if cur == tgt:
            return n, prefix + suffix
        d = len(prefix) + len(suffix)
        if d >= MAXLEN:
            continue
        key = (tuple(map(tuple, cur)), tuple(map(tuple, tgt)))
        if seen.get(key, 99) <= d:
            continue
        seen[key] = d
        expand(cur, tgt, prefix, suffix, nlp)
    return None, None


def evaluate(policy, tasks, budget, backward):
    t0, cache = time.time(), {}
    res = [search(policy, t, budget, backward, cache=cache) for t in tasks]
    return [r[0] for r in res], [r[1] for r in res], time.time() - t0
