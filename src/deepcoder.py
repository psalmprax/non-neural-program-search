"""Eleventh study (scale test): a DeepCoder-style language (Balog et al., ICLR 2017).

Programs are straight-line: inputs (a list, or a list and an integer, or two lists), then up to T lines,
each applying one of 38 functions to earlier variables of the right type; the value of the last line is
the output. First-order: HEAD LAST TAKE DROP ACCESS MINIMUM MAXIMUM REVERSE SORT SUM; higher-order:
MAP (10 lambdas), FILTER (4 predicates), COUNT (4 predicates), ZIPWITH (5 operators), SCANL1 (5 operators).
Unlike the earlier languages, a step chooses arguments among the variables as well as a function, so the
branching grows with every line.

As in DeepCoder, a guide predicts from the examples which functions the program uses; the search then
enumerates programs best-first, a line's probability being p(function) / (number of argument choices for
it). Cost unit: a candidate = one executed line (on all examples).
"""
import heapq
import itertools
import random

import numpy as np

LO, HI, CAP = -20, 20, 10 ** 4
L_, I_ = "L", "I"
LAM = [("+1", lambda v: v + 1), ("-1", lambda v: v - 1), ("*2", lambda v: v * 2), ("/2", lambda v: v // 2), ("*-1", lambda v: -v),
       ("**2", lambda v: v * v), ("*3", lambda v: v * 3), ("/3", lambda v: v // 3), ("*4", lambda v: v * 4), ("/4", lambda v: v // 4)]
PRED = [(">0", lambda v: v > 0), ("<0", lambda v: v < 0), ("even", lambda v: v % 2 == 0), ("odd", lambda v: v % 2 == 1)]
BIN = [("+", lambda a, b: a + b), ("-", lambda a, b: a - b), ("*", lambda a, b: a * b), ("min", min), ("max", max)]


def _scan(g, x):
    out = []
    for v in x:
        out.append(v if not out else g(out[-1], v))
    return out


FUNCS = [  # (name, argument types, result type, function)
    ("HEAD", (L_,), I_, lambda x: x[0] if x else None),
    ("LAST", (L_,), I_, lambda x: x[-1] if x else None),
    ("TAKE", (I_, L_), L_, lambda n, x: x[:n] if n >= 0 else None),
    ("DROP", (I_, L_), L_, lambda n, x: x[n:] if n >= 0 else None),
    ("ACCESS", (I_, L_), I_, lambda n, x: x[n] if 0 <= n < len(x) else None),
    ("MINIMUM", (L_,), I_, lambda x: min(x) if x else None),
    ("MAXIMUM", (L_,), I_, lambda x: max(x) if x else None),
    ("REVERSE", (L_,), L_, lambda x: x[::-1]),
    ("SORT", (L_,), L_, lambda x: sorted(x)),
    ("SUM", (L_,), I_, lambda x: sum(x)),
]
FUNCS += [(f"MAP({n})", (L_,), L_, (lambda f: lambda x: [f(v) for v in x])(f)) for n, f in LAM]
FUNCS += [(f"FILTER({n})", (L_,), L_, (lambda f: lambda x: [v for v in x if f(v)])(f)) for n, f in PRED]
FUNCS += [(f"COUNT({n})", (L_,), I_, (lambda f: lambda x: sum(1 for v in x if f(v)))(f)) for n, f in PRED]
FUNCS += [(f"ZIPWITH({n})", (L_, L_), L_, (lambda f: lambda x, y: [f(a, b) for a, b in zip(x, y)])(f)) for n, f in BIN]
FUNCS += [(f"SCANL1({n})", (L_,), L_, (lambda f: lambda x: _scan(f, x))(f)) for n, f in BIN]
NF = len(FUNCS)
NAMES = [f[0] for f in FUNCS]
SIGS = [((L_,), 0.5), ((L_, I_), 0.25), ((L_, L_), 0.25)]
MAXT = 5


def ok_value(v):
    if v is None:
        return False
    if isinstance(v, list):
        return all(-CAP <= a <= CAP for a in v)
    return -CAP <= v <= CAP


def apply(f, args):
    try:
        v = FUNCS[f][3](*args)
    except (ZeroDivisionError, TypeError, IndexError):
        return None
    return v if ok_value(v) else None


def arg_choices(types, f):
    """All argument tuples (variable indices) of the right types for function f."""
    want = FUNCS[f][1]
    pools = [[i for i, t in enumerate(types) if t == w] for w in want]
    return list(itertools.product(*pools))


def run(prog, sig, ins):
    """prog: list of (f, args). Returns the list of variable values (inputs first) or None."""
    env = list(ins)
    for f, args in prog:
        v = apply(f, [env[a] for a in args])
        if v is None:
            return None
        env.append(v)
    return env


def sample_inputs(rng, sig):
    return [[rng.randint(LO, HI) for _ in range(rng.randint(5, 10))] if t == L_ else rng.randint(0, 8) for t in sig]


def make_task(rng, T_choices=(1, 2, 3, 4, 5), n_ex=5, max_tries=5000):
    for _ in range(max_tries):
        sig = rng.choices([s for s, _ in SIGS], [w for _, w in SIGS])[0]
        T = rng.choice(T_choices)
        types, prog = list(sig), []
        for _ in range(T):
            f = rng.randrange(NF)
            ch = arg_choices(types, f)
            if not ch:
                break
            prog.append((f, rng.choice(ch)))
            types.append(FUNCS[f][2])
        if len(prog) < T:
            continue
        used = {a for _, args in prog for a in args}
        if any(i not in used for i in range(len(types) - 1)):            # no dead code, every input used
            continue
        exs = []
        for _ in range(n_ex):
            ins = sample_inputs(rng, sig)
            env = run(prog, sig, ins)
            if env is None:
                break
            exs.append((ins, env[-1]))
        if len(exs) < n_ex:
            continue
        outs = [o for _, o in exs]
        if len({repr(o) for o in outs}) < 2 or any(o == x for ins, o in exs for x in ins):
            continue
        if types[-1] == L_ and sum(len(o) for o in outs) < 5:
            continue
        return {"sig": list(sig), "prog": prog, "ins": [e[0] for e in exs], "outs": outs, "out_type": types[-1]}
    raise RuntimeError("no task")


def make_dataset(n, seed, T_choices=(1, 2, 3, 4, 5)):
    rng = random.Random(seed)
    return [make_task(rng, T_choices) for _ in range(n)]


def presence(t):
    y = np.zeros(NF, dtype=np.int8)
    for f, _ in t["prog"]:
        y[f] = 1
    return y


# ----------------------------------------------------------------------------- features (generated, study-4 style)
def as_list(v):
    return v if isinstance(v, list) else [v]


def make_featurizer():
    """Feature programs over the language's own list->list functions (MAP, FILTER, SORT, REVERSE, SCANL1) with
    the generic kit of featsynth (reducers, relations, exact differences). Returns (featurize(xs, ys), n, cards)."""
    import featsynth as FS
    idx = [i for i, (n, a, r, _) in enumerate(FUNCS) if a == (L_,) and r == L_]
    kit = FS.Kit([(lambda f: lambda x: f(x) if f(x) is not None else [])(FUNCS[i][3]) for i in idx], [NAMES[i] for i in idx], ["x"])
    specs = FS.build_pool(kit, "sym", "full+val")
    F = FS.Featurizer(specs, kit)
    return (lambda xs, ys: F([[as_list(x) for x in xs]], [as_list(y) for y in ys])), len(specs), F.cards


def task_features(t, feat, n):
    """Per input slot (up to 2): features of (input, output); missing slot = all zeros. Plus type flags."""
    row = []
    for j in range(2):
        if j < len(t["sig"]):
            row += list(feat([x[j] for x in t["ins"]], t["outs"]))
        else:
            row += [0] * n
    sig_id = [s for s, _ in SIGS].index(tuple(t["sig"]))
    return row + [sig_id, int(t["out_type"] == L_)]


def descriptions(feat, n_bat=3, seed=777):
    """Each function described by what it does: features of (its list argument, its output) on fixed batteries."""
    rng = random.Random(seed)
    D = np.zeros((NF, n_bat, 0), dtype=np.int64).tolist()
    R = []
    for f in range(NF):
        per = []
        for b in range(n_bat):
            r2 = random.Random(seed * 100 + b)
            xs, ys = [], []
            for _ in range(5):
                args = [[r2.randint(LO, HI) for _ in range(r2.randint(5, 10))] if t == L_ else r2.randint(0, 8) for t in FUNCS[f][1]]
                v = apply(f, args)
                lst = [a for a, t in zip(args, FUNCS[f][1]) if t == L_][0]
                xs.append(lst)
                ys.append(v if v is not None else [])
            per.append(feat(xs, ys))
        R.append(per)
    return np.array(R, dtype=np.int64)


# ----------------------------------------------------------------------------- search
def search(task, pf, budget, eps=0.02):
    """Best-first over straight-line programs. pf: probability per function (from a guide). A line's
    probability is p(f) / (number of argument choices for f in the current environment). Children are
    generated lazily in cost order (one heap entry per parent and a pointer to the next sibling).
    Returns (candidates used or None, program)."""
    ins, outs = task["ins"], task["outs"]
    n_ex = len(ins)
    p = (1 - eps) * np.asarray(pf, dtype=np.float64) / max(np.sum(pf), 1e-12) + eps / NF
    lp = -np.log(p)
    tick = itertools.count()
    heap, seen = [], set()

    def children(types):
        ch = []
        for f in range(NF):
            a = arg_choices(types, f)
            if a:
                c = lp[f] + np.log(len(a))
                ch += [(c, f, args) for args in a]
        ch.sort(key=lambda x: x[0])
        return ch

    def push_first(cost, envs, types, prog):
        ch = children(types)
        if ch:
            heapq.heappush(heap, (cost + ch[0][0], next(tick), cost, envs, types, prog, ch, 0))

    push_first(0.0, [list(x) for x in ins], list(task["sig"]), ())
    n = 0
    target = [repr(o) for o in outs]
    while heap and n < budget:
        _, _, pcost, envs, types, prog, ch, k = heapq.heappop(heap)
        if k + 1 < len(ch):                          # next sibling
            heapq.heappush(heap, (pcost + ch[k + 1][0], next(tick), pcost, envs, types, prog, ch, k + 1))
        c, f, args = ch[k]
        n += 1
        vals = []
        for e in range(n_ex):
            v = apply(f, [envs[e][a] for a in args])
            if v is None:
                break
            vals.append(v)
        if len(vals) < n_ex:
            continue
        nprog = prog + ((f, args),)
        if [repr(v) for v in vals] == target:
            return n, nprog
        if len(nprog) >= MAXT:
            continue
        sig = repr(vals)
        if any(repr([envs[e][j] for e in range(n_ex)]) == sig for j in range(len(types))):
            continue                                  # the new variable repeats an existing one
        key = (repr(sorted(repr([envs[e][j] for e in range(n_ex)]) for j in range(len(types)))), sig)
        if key in seen:
            continue
        seen.add(key)
        nenvs = [envs[e] + [vals[e]] for e in range(n_ex)]
        push_first(pcost + c, nenvs, types + [FUNCS[f][2]], nprog)
    return None, None


def check(task, prog):
    for ins, o in zip(task["ins"], task["outs"]):
        env = run(list(prog), task["sig"], ins)
        if env is None or env[-1] != o:
            return False
    return True


if __name__ == "__main__":
    import time
    t0 = time.time()
    d = make_dataset(300, 5, (3, 4, 5))
    print(f"{NF} functions; 300 tasks in {time.time()-t0:.1f}s; lengths {np.bincount([len(t['prog']) for t in d])}")
    feat, n, cards = make_featurizer()
    t0 = time.time()
    X = [task_features(t, feat, n) for t in d[:50]]
    print(f"{n} features per slot, {len(X[0])} per task, {1e3*(time.time()-t0)/50:.1f} ms per task")
    t0 = time.time()
    res = [search(t, np.ones(NF), 10000) for t in d[:60]]
    print(f"blind, 60 tasks, 10,000 candidates: solved {sum(r[0] is not None for r in res)} in {time.time()-t0:.0f}s; all verified {all(check(t, r[1]) for t, r in zip(d, res) if r[0])}")
    oracle = [search(t, presence(t) + 0.0, 10000) for t in d[:60]]
    print(f"oracle presence, 60 tasks: solved {sum(r[0] is not None for r in oracle)}, median candidates {np.median([r[0] for r in oracle if r[0]])}")
