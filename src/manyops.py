"""Sixth study: a list language with hundreds of operations.

The 24 primitives of the earlier studies, plus families of operations with an argument (add k, keep
values above k, take k, ...). Every operation maps a list to a list and never makes it longer, so the
sound length pruning of the earlier studies still applies. Operations that behave identically on a
random battery are merged, the earlier one kept. The language of size K is the 24 primitives plus the
first K-24 family members in a fixed shuffled order, so the 100-operation language is contained in the
200-operation one.

Each operation also gets a DESCRIPTION computed from its behaviour alone: run it on fixed batteries of
lists and describe each (input, output) pair with the same 60 features the search uses for a
(state, target) pair, plus a block of exact differences. Nothing in a description is written per
operation by hand.
"""
import heapq
import itertools
import random
import time
from itertools import accumulate

import numpy as np

import autofeat
from dsl import FEAT_CARD, PRIMS

VAL_CAP = 10 ** 9
MAXLEN = 4
LEN_P = [0.10, 0.25, 0.35, 0.30]


def _families():
    F = []

    def add(name, f):
        F.append((name, f))
    for k in [k for k in range(-15, 16) if k]:
        add(f"add{k:+d}", lambda x, k=k: [v + k for v in x])
    for k in (-5, -4, -3, -2, 2, 3, 4, 5):
        add(f"mul{k:+d}", lambda x, k=k: [v * k for v in x])
    for k in range(2, 9):
        add(f"div{k}", lambda x, k=k: [v // k for v in x])
    for k in range(2, 10):
        add(f"mod{k}", lambda x, k=k: [v % k for v in x])
    for k in range(-6, 7):
        add(f"rsub{k:+d}", lambda x, k=k: [k - v for v in x])
    for k in range(-9, 10):
        add(f"keep>{k}", lambda x, k=k: [v for v in x if v > k])
        add(f"keep<{k}", lambda x, k=k: [v for v in x if v < k])
    for k in range(-5, 6):
        add(f"keep!={k}", lambda x, k=k: [v for v in x if v != k])
    for k in range(2, 6):
        add(f"keepmul{k}", lambda x, k=k: [v for v in x if v % k == 0])
        add(f"dropmul{k}", lambda x, k=k: [v for v in x if v % k])
    for k in range(0, 6):
        add(f"keep|>{k}", lambda x, k=k: [v for v in x if abs(v) > k])
        add(f"keep|<={k}", lambda x, k=k: [v for v in x if abs(v) <= k])
    for k in range(1, 9):
        add(f"take{k}", lambda x, k=k: x[:k])
        add(f"drop{k}", lambda x, k=k: x[k:])
    for k in range(1, 7):
        add(f"last{k}", lambda x, k=k: x[-k:])
        add(f"init{k}", lambda x, k=k: x[:-k])
    for k in range(-6, 9):
        add(f"min{k:+d}", lambda x, k=k: [min(v, k) for v in x])
    for k in range(-8, 7):
        add(f"max{k:+d}", lambda x, k=k: [max(v, k) for v in x])
    for k in range(1, 5):
        add(f"rotl{k}", lambda x, k=k: x[k % len(x):] + x[:k % len(x)] if x else x)
        add(f"rotr{k}", lambda x, k=k: x[-(k % len(x)):] + x[:-(k % len(x))] if x and k % len(x) else x)
    for k in range(2, 5):
        add(f"every{k}", lambda x, k=k: x[::k])
        add(f"every{k}from1", lambda x, k=k: x[1::k])
    for k in (3, 4):
        for r in range(1, k):
            add(f"keepmod{k}={r}", lambda x, k=k, r=r: [v for v in x if v % k == r])
    add("pairsum", lambda x: [x[i] + x[i + 1] for i in range(len(x) - 1)])
    add("pairmax", lambda x: [max(x[i], x[i + 1]) for i in range(len(x) - 1)])
    add("pairmin", lambda x: [min(x[i], x[i + 1]) for i in range(len(x) - 1)])
    add("absdiff", lambda x: [abs(x[i + 1] - x[i]) for i in range(len(x) - 1)])
    add("cummin", lambda x: list(accumulate(x, min)))
    add("sortdesc", lambda x: sorted(x, reverse=True))
    return F


def build_ops(seed=0):
    """All operations: the 24 primitives first, then the family members in a fixed shuffled order,
    behaviourally distinct (identity and always-empty operations dropped)."""
    rng = random.Random(1234)
    battery = [[rng.randint(-9, 9) for _ in range(rng.randint(0, 10))] for _ in range(120)]
    fam = _families()
    random.Random(seed).shuffle(fam)
    names, fns, seen = [], [], {tuple(map(tuple, battery))}
    for name, f in list(PRIMS) + fam:
        sig = tuple(tuple(f(b)) for b in battery)
        if sig in seen or all(len(s) == 0 for s in sig):
            continue
        seen.add(sig)
        names.append(name)
        fns.append(f)
    return names, fns


ALL_NAMES, ALL_FUNCS = build_ops()


class Lang:
    def __init__(self, K):
        assert K <= len(ALL_NAMES), (K, len(ALL_NAMES))
        self.K, self.names, self.funcs = K, ALL_NAMES[:K], ALL_FUNCS[:K]
        self.tok = {n: i for i, n in enumerate(self.names)}

    def run(self, prog, xs):
        for t in prog:
            xs = self.funcs[t](xs)
            if xs and max(max(xs), -min(xs)) > VAL_CAP:
                return None
        return xs


def make_task(lang, rng, allowed, need=None, max_tries=2000):
    """`allowed`: token ids programs may use; `need`: if given, the program must use one of these."""
    for _ in range(max_tries):
        n = rng.choices(range(1, MAXLEN + 1), LEN_P)[0]
        prog = [rng.choice(allowed) for _ in range(n)]
        if need is not None and not any(t in need for t in prog):
            prog[rng.randrange(n)] = rng.choice(need)
        ins = [[rng.randint(-9, 9) for _ in range(rng.randint(6, 9))] for _ in range(5)]
        outs = [lang.run(prog, a) for a in ins]
        if any(o is None for o in outs) or sum(1 for o in outs if o) < 4 or sum(len(o) for o in outs) < 6:
            continue
        if len({tuple(o) for o in outs}) < 3 or outs == ins or max(abs(v) for o in outs for v in o) > 999:
            continue
        return {"prog": prog, "ins": ins, "outs": outs}
    raise RuntimeError("no task")


def make_dataset(lang, n, seed, allowed=None, need=None):
    rng = random.Random(seed)
    allowed = list(range(lang.K)) if allowed is None else list(allowed)
    return [make_task(lang, rng, allowed, need) for _ in range(n)]


# ----------------------------------------------------------------------------- features
RED = (len, sum, lambda x: min(x) if x else 0, lambda x: max(x) if x else 0, lambda x: x[0] if x else 0, lambda x: x[-1] if x else 0)
DELTA_CARD = [42] * 6 + [22]


def delta_block(cur, tgt):
    """Exact differences: for each reducer, tgt - cur if it is the same in every example and small
    (41 = varies or large); and the exact ratio of first elements if it is a constant integer."""
    out = []
    for r in RED:
        d = {r(t) - r(c) for c, t in zip(cur, tgt)}
        v = d.pop() if len(d) == 1 else None
        out.append(v + 20 if v is not None and -20 <= v <= 20 else 41)
    q = set()
    for c, t in zip(cur, tgt):
        if not c or not t or c[0] == 0 or t[0] % c[0]:
            q = None
            break
        q.add(t[0] // c[0])
    out.append(q.pop() + 10 if q and len(q) == 1 and -10 <= next(iter(q)) <= 10 else 21)
    return tuple(out)


SIT_CARD = list(FEAT_CARD) + list(autofeat.CARDS) + DELTA_CARD


def situation(cur, tgt):
    if not any(tgt):                     # only reached when describing an operation that empties every list
        return (0,) * (len(SIT_CARD) - len(DELTA_CARD)) + delta_block(cur, tgt)
    return tuple(autofeat.both(cur, tgt)) + delta_block(cur, tgt)


def descriptors(lang, n_batteries=3):
    """Description of every operation from its behaviour: situation features of (battery, op(battery))
    for a few fixed batteries. Constant and duplicate columns are dropped. Returns (D int array K x d, cards)."""
    rng = random.Random(777)
    bats = [[[rng.randint(-9, 9) for _ in range(rng.randint(6, 9))] for _ in range(5)] for _ in range(n_batteries)]
    rows = []
    for f in lang.funcs:
        r = ()
        for b in bats:
            r += situation(b, [f(x) for x in b])
        rows.append(r)
    D = np.array(rows, dtype=np.int64)
    cards = SIT_CARD * n_batteries
    keep, seen = [], set()
    for j in range(D.shape[1]):
        col = D[:, j]
        if col.min() == col.max() or col.tobytes() in seen:
            continue
        seen.add(col.tobytes())
        keep.append(j)
    return D[:, keep], [cards[j] for j in keep]


# ----------------------------------------------------------------------------- rows and search
def rows_from_task(lang, t):
    rows, ys, cur, prev = [], [], t["ins"], lang.K
    for j, tok in enumerate(t["prog"]):
        if cur == t["outs"]:
            break
        rows.append(situation(cur, t["outs"]) + (prev, j))
        ys.append(tok)
        cur = [lang.funcs[tok](x) for x in cur]
        prev = tok
    return rows, ys


def dataset(lang, tasks):
    X, y = [], []
    for t in tasks:
        r, l = rows_from_task(lang, t)
        X += r
        y += l
    return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


def row_cards(lang):
    return SIT_CARD + [lang.K + 1, MAXLEN]


def search(lang, policy, task, budget, eps=0.02, cache=None, rowfn=None):
    """Best-first over prefixes by prefix probability; duplicate states merged; a list shorter than its
    target is pruned (no operation lengthens a list). Cost unit = one executed prefix (candidate)."""
    ins, outs, K = task["ins"], task["outs"], lang.K
    tl = [len(o) for o in outs]
    tick, heap, seen = itertools.count(), [], {}
    cache = {} if cache is None else cache

    def expand(prefix, cur, nlp):
        row = (rowfn or situation)(cur, outs) + (prefix[-1] if prefix else K, len(prefix))
        p = cache.get(row)
        if p is None:
            p = cache[row] = -np.log((1 - eps) * policy.p(row) + eps / K)
        for s in range(K):
            heapq.heappush(heap, (nlp + p[s], next(tick), cur, s, prefix))

    expand((), ins, 0.0)
    n = 0
    while heap and n < budget:
        nlp, _, pcur, s, pprefix = heapq.heappop(heap)
        n += 1
        f, cur, ok = lang.funcs[s], [], True
        for x, lt in zip(pcur, tl):
            y = f(x)
            if len(y) < lt or (y and max(max(y), -min(y)) > VAL_CAP):
                ok = False
                break
            cur.append(y)
        if not ok:
            continue
        prefix = pprefix + (s,)
        if cur == outs:
            return n, prefix
        d = len(prefix)
        if d >= MAXLEN:
            continue
        key = tuple(map(tuple, cur))
        if seen.get(key, 99) <= d:
            continue
        seen[key] = d
        expand(prefix, cur, nlp)
    return None, None


class Blind:
    def __init__(self, K):
        self.u = np.full(K, 1.0 / K)

    def p(self, row):
        return self.u


if __name__ == "__main__":
    print(f"{len(ALL_NAMES)} behaviourally distinct operations; first 40: {ALL_NAMES[:40]}")
    for K in (24, 100, 200):
        L = Lang(K)
        t0 = time.time()
        d = make_dataset(L, 300, 5)
        D, dc = descriptors(L)
        X, y = dataset(L, d)
        c = [search(L, Blind(K), t, 1000)[0] for t in d[:100]]
        print(f"K={K}: 300 tasks + descriptors {D.shape} + rows {X.shape} in {time.time()-t0:.1f}s; blind solves {sum(x is not None for x in c)}/100")
