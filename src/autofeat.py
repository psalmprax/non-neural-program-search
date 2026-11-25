"""Features generated from a small grammar instead of being picked by hand.

Templates (cur = current intermediate lists, tgt = target lists, per example, then pooled over examples):
  REL(g)   : compare g(tgt) with g(cur) for an aggregate g  -> all<, all=, all>, mixed          (10 aggregates)
  CONST(g) : is g(tgt) - g(cur) the same in every example?   -> all zero, constant, varies      (6 aggregates)
  UN(p, side): does unary predicate p hold for every element/list on that side?                 (11 predicates x 2 sides)
  STRUCT   : prefix, suffix, subsequence, sub-multiset, subset, permutation, elementwise order  (7 relations)
The learner (boosted trees, log-linear with conjunctions, ...) does the selection.
"""
import math
from collections import Counter

AGGS = [("len", len), ("sum", sum), ("min", lambda x: min(x) if x else 0), ("max", lambda x: max(x) if x else 0),
        ("first", lambda x: x[0] if x else 0), ("last", lambda x: x[-1] if x else 0),
        ("n_even", lambda x: sum(1 for v in x if v % 2 == 0)), ("n_neg", lambda x: sum(1 for v in x if v < 0)),
        ("n_distinct", lambda x: len(set(x))), ("sum_abs", lambda x: sum(abs(v) for v in x))]
CONST_AGGS = [0, 1, 2, 3, 4, 5]


def _sq(v):
    if v < 0:
        return False
    r = math.isqrt(v)
    return r * r == v


UNARY = [("asc", lambda x: all(x[i] <= x[i + 1] for i in range(len(x) - 1))),
         ("desc", lambda x: all(x[i] >= x[i + 1] for i in range(len(x) - 1))),
         ("even", lambda x: all(v % 2 == 0 for v in x)), ("odd", lambda x: all(v % 2 for v in x)),
         ("nonneg", lambda x: all(v >= 0 for v in x)), ("nonpos", lambda x: all(v <= 0 for v in x)),
         ("mult3", lambda x: all(v % 3 == 0 for v in x)), ("mult4", lambda x: all(v % 4 == 0 for v in x)),
         ("squares", lambda x: all(_sq(v) for v in x)), ("nodup", lambda x: len(set(x)) == len(x)),
         ("small", lambda x: all(-9 <= v <= 9 for v in x))]


def _subseq(t, c):
    it = iter(c)
    return all(any(v == w for w in it) for v in t)


CARDS = [4] * len(AGGS) + [3] * len(CONST_AGGS) + [2] * (2 * len(UNARY)) + [2, 2, 2, 2, 2, 2, 4]
NAMES = ([f"REL({n})" for n, _ in AGGS] + [f"CONST({AGGS[i][0]})" for i in CONST_AGGS]
         + [f"UN({n},tgt)" for n, _ in UNARY] + [f"UN({n},cur)" for n, _ in UNARY]
         + ["prefix", "suffix", "subsequence", "submultiset", "subset", "permutation", "elementwise"])


def featurize(cur, tgt):
    out = []
    ac = [[g(c) for c in cur] for _, g in AGGS]
    at = [[g(t) for t in tgt] for _, g in AGGS]
    for a, b in zip(at, ac):
        if all(x < y for x, y in zip(a, b)):
            out.append(0)
        elif all(x == y for x, y in zip(a, b)):
            out.append(1)
        elif all(x > y for x, y in zip(a, b)):
            out.append(2)
        else:
            out.append(3)
    for i in CONST_AGGS:
        d = {x - y for x, y in zip(at[i], ac[i])}
        out.append(0 if d == {0} else (1 if len(d) == 1 else 2))
    for side in (tgt, cur):
        for _, p in UNARY:
            out.append(int(all(p(x) for x in side)))
    pairs = list(zip(cur, tgt))
    out.append(int(all(c[:len(t)] == t for c, t in pairs)))
    out.append(int(all(c[len(c) - len(t):] == t for c, t in pairs)))
    out.append(int(all(_subseq(t, c) for c, t in pairs)))
    out.append(int(all(not (Counter(t) - Counter(c)) for c, t in pairs)))
    out.append(int(all(set(t) <= set(c) for c, t in pairs)))
    out.append(int(all(sorted(t) == sorted(c) for c, t in pairs)))
    if all(len(c) == len(t) for c, t in pairs):
        gt = all(y > x for c, t in pairs for x, y in zip(c, t))
        lt = all(y < x for c, t in pairs for x, y in zip(c, t))
        out.append(0 if gt else (1 if lt else 2))
    else:
        out.append(3)
    return tuple(out)


def both(cur, tgt):
    from dsl import features
    return tuple(features(cur, tgt)) + featurize(cur, tgt)
