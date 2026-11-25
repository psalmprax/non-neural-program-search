"""RegLang: a small language with a loop, two mutable variables and conditionals.

    a = 0; b = 0; out = []
    for x in xs:
        <body: 1-5 tokens>
    return out

Tokens: updates of a, updates of b, emits, and guards ("if cond:" applies to the next statement only).
A task is 5 (input list -> output list) examples; the synthesiser must find the loop body.

Unlike the list pipeline language, a partial body does not produce an intermediate result that walks
towards the target: `a += x` alone emits nothing. What the interpreter can expose instead is the
TRACE of every variable (its value at the end of each iteration). The execution-guided protocol here
compares each trace, the emitted list so far, and the elements selected by a pending guard with the
target list, using the same 45 grammar-generated features per comparison.
"""
import heapq
import itertools
import random
import time

import numpy as np

import autofeat

NT, G0, MAXLEN, CAP = 28, 21, 5, 10 ** 6
NAMES = ["a+=x", "a-=x", "a=x", "a=max(a,x)", "a=min(a,x)", "a+=1", "a=-a", "a*=2", "a+=b", "a=b",
         "b=a", "b=x", "b+=1", "b+=x", "b=-b",
         "emit x", "emit a", "emit b", "emit a+x", "emit x-a", "emit x-b",
         "if x>0:", "if x%2==0:", "if x>a:", "if x<a:", "if x!=b:", "if a>b:", "if a%2==0:"]
EMITS = set(range(15, 21))
START = NT
LEN_P = [0.05, 0.15, 0.30, 0.30, 0.20]


def run_body(body, xs):
    """Execute the loop. Returns (out, trace_a, trace_b, gx, k1) or None on overflow.
    gx: the x's for which a trailing guard holds (xs itself when the body does not end in a guard).
    k1: number of values emitted during the first iteration (used for sound pruning)."""
    a = b = 0
    out, ta, tb, gx = [], [], [], []
    n = len(body)
    k1 = None
    for x in xs:
        i = 0
        while i < n:
            t = body[i]
            if t >= G0:
                if t == 21:
                    c = x > 0
                elif t == 22:
                    c = x % 2 == 0
                elif t == 23:
                    c = x > a
                elif t == 24:
                    c = x < a
                elif t == 25:
                    c = x != b
                elif t == 26:
                    c = a > b
                else:
                    c = a % 2 == 0
                if i == n - 1:
                    if c:
                        gx.append(x)
                    i += 1
                elif c:
                    i += 1
                else:
                    i += 2
                continue
            if t == 0:
                a += x
            elif t == 1:
                a -= x
            elif t == 2:
                a = x
            elif t == 3:
                a = x if x > a else a
            elif t == 4:
                a = x if x < a else a
            elif t == 5:
                a += 1
            elif t == 6:
                a = -a
            elif t == 7:
                a *= 2
            elif t == 8:
                a += b
            elif t == 9:
                a = b
            elif t == 10:
                b = a
            elif t == 11:
                b = x
            elif t == 12:
                b += 1
            elif t == 13:
                b += x
            elif t == 14:
                b = -b
            elif t == 15:
                out.append(x)
            elif t == 16:
                out.append(a)
            elif t == 17:
                out.append(b)
            elif t == 18:
                out.append(a + x)
            elif t == 19:
                out.append(x - a)
            else:
                out.append(x - b)
            i += 1
        if a > CAP or a < -CAP or b > CAP or b < -CAP:
            return None
        ta.append(a)
        tb.append(b)
        if k1 is None:
            k1 = len(out)
    if not (n and body[-1] >= G0):
        gx = xs
    return out, ta, tb, gx, (k1 or 0)


def grammatical(body):
    return bool(body) and body[-1] < G0 and all(not (body[i] >= G0 and body[i + 1] >= G0) for i in range(len(body) - 1))


def allowed(prefix):
    """Tokens that may follow `prefix` (a guard must be followed by a statement and cannot be last)."""
    if (prefix and prefix[-1] >= G0) or len(prefix) == MAXLEN - 1:
        return range(G0)
    return range(NT)


def sample_body(rng):
    n = rng.choices([1, 2, 3, 4, 5], LEN_P)[0]
    while True:
        body = []
        for i in range(n):
            pool = range(G0) if (i == n - 1 or (body and body[-1] >= G0)) else range(NT)
            body.append(rng.choice(pool))
        if any(t in EMITS for t in body):
            return body


def make_task(rng, max_tries=5000):
    """A task whose reference body is minimal: deleting any token changes the outputs."""
    for _ in range(max_tries):
        body = sample_body(rng)
        ins = [[rng.randint(-9, 9) for _ in range(rng.randint(5, 8))] for _ in range(5)]
        res = [run_body(body, x) for x in ins]
        if any(r is None for r in res):
            continue
        outs = [r[0] for r in res]
        if sum(1 for o in outs if o) < 4 or sum(len(o) for o in outs) < 6 or len({tuple(o) for o in outs}) < 3:
            continue
        if outs == ins or max(abs(v) for o in outs for v in o) > 999:
            continue
        redundant = False
        for i in range(len(body)):
            sub = body[:i] + body[i + 1:]
            if grammatical(sub):
                r2 = [run_body(sub, x) for x in ins]
                if all(r is not None for r in r2) and [r[0] for r in r2] == outs:
                    redundant = True
                    break
        if redundant:
            continue
        return {"prog": body, "ins": ins, "outs": outs, "feat": autofeat.featurize(ins, outs)}
    raise RuntimeError("no task")


def make_dataset(n, seed):
    rng = random.Random(seed)
    return [make_task(rng) for _ in range(n)]


# ----------------------------------------------------------------------------- protocols
G = autofeat.featurize
GC = list(autofeat.CARDS)


class RProto:
    """trace : task block + (emitted, trace a, trace b, guard-selected) vs target + two previous tokens + depth
       prefix: task block + prefix tokens + depth          (no execution information)"""

    def __init__(self, kind):
        self.kind = kind
        self.cards = GC * 5 + [NT + 1, NT + 1, MAXLEN] if kind == "trace" else GC + [NT + 1] * MAXLEN + [MAXLEN]

    def state(self, prefix, ins):
        return [run_body(prefix, x) for x in ins]

    def row(self, task, prefix, st):
        d = len(prefix)
        if self.kind == "prefix":
            return tuple(task["feat"]) + tuple(prefix) + (START,) * (MAXLEN - d) + (d,)
        tgt = task["outs"]
        blocks = tuple(task["feat"])
        for j in range(4):
            blocks += G([s[j] for s in st], tgt)
        return blocks + (prefix[-1] if d else START, prefix[-2] if d > 1 else START, d)

    def dataset(self, tasks):
        X, y = [], []
        for t in tasks:
            body = t["prog"]
            for j in range(len(body)):
                pre = tuple(body[:j])
                st = self.state(pre, t["ins"]) if self.kind != "prefix" else None
                X.append(self.row(t, pre, st))
                y.append(body[j])
        return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


# ----------------------------------------------------------------------------- search
def rl_search(policy, proto, task, budget, eps=0.02, cache=None):
    """Best-first over body prefixes by prefix probability; cost unit = one popped prefix.
    Sound pruning: what a prefix emits in the first loop iteration can never be changed by statements
    appended later, so it must be a prefix of the target."""
    ins, outs = task["ins"], task["outs"]
    tick = itertools.count()
    heap = []
    cache = {} if cache is None else cache
    need_state = proto.kind != "prefix"

    def expand(prefix, st, nlp):
        row = proto.row(task, prefix, st)
        p = cache.get(row)
        if p is None:
            p = cache[row] = -np.log((1 - eps) * policy.p(row) + eps / NT)
        for s in allowed(prefix):
            heapq.heappush(heap, (nlp + p[s], next(tick), prefix + (s,)))

    expand((), proto.state((), ins) if need_state else None, 0.0)
    n = 0
    while heap and n < budget:
        nlp, _, prefix = heapq.heappop(heap)
        n += 1
        st = [run_body(prefix, x) for x in ins]
        if any(s is None for s in st):
            continue
        if any(s[0][:s[4]] != o[:s[4]] for s, o in zip(st, outs)):
            continue
        if prefix[-1] < G0 and all(s[0] == o for s, o in zip(st, outs)):
            return n, prefix
        if len(prefix) < MAXLEN:
            expand(prefix, st, nlp)
    return None, None


def evaluate(policy, proto, tasks, budget):
    t0 = time.time()
    cache = {}
    res = [rl_search(policy, proto, t, budget, cache=cache) for t in tasks]
    return [r[0] for r in res], [r[1] for r in res], time.time() - t0


if __name__ == "__main__":
    from collections import Counter
    t0 = time.time()
    d = make_dataset(2000, 100)
    print(f"2000 tasks in {time.time()-t0:.1f}s; lengths {sorted(Counter(len(t['prog']) for t in d).items())}")
    for t in d[:6]:
        print("  ", " ; ".join(NAMES[k] for k in t["prog"]), "|", t["ins"][0], "->", t["outs"][0])
    t0 = time.time()
    P = RProto("trace")
    X, y = P.dataset(d[:500])
    print(f"trace rows: {X.shape}, {1e3*(time.time()-t0)/len(y):.2f} ms per row; token counts (emit share) "
          f"{np.mean([k in EMITS for k in y]):.2f}")
    import klearn
    c, _, s = evaluate(klearn.BlindK(NT), P, d[:100], 1000)
    print(f"blind: solved {sum(x is not None for x in c)}/100 within 1000 in {s:.1f}s; by length",
          {L: (sum(1 for x, t in zip(c, d[:100]) if x is not None and len(t['prog']) == L), sum(1 for t in d[:100] if len(t['prog']) == L)) for L in range(1, 6)})
