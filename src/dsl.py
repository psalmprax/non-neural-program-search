"""List-processing DSL, task generator, discrete I/O features.

A program is a pipeline of 1..5 primitives, each list[int] -> list[int].
Every primitive is length-non-increasing, which the search uses for sound pruning.
"""
import math
import random
from collections import Counter
from itertools import accumulate

import os
MAXLEN = int(os.environ.get("TN_MAXLEN", 5))   # max program length (5 in both studies; 7 in the scale test)
VAL_CAP = 10 ** 9   # intermediate values beyond this make a program invalid


def _cummax(x):
    out, m = [], None
    for v in x:
        m = v if (m is None or v > m) else m
        out.append(m)
    return out


def _dedup(x):
    seen, out = set(), []
    for v in x:
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


PRIMS = [
    ("rev", lambda x: x[::-1]),
    ("sort", lambda x: sorted(x)),
    ("add1", lambda x: [v + 1 for v in x]),
    ("sub1", lambda x: [v - 1 for v in x]),
    ("mul2", lambda x: [v * 2 for v in x]),
    ("mul3", lambda x: [v * 3 for v in x]),
    ("div2", lambda x: [v // 2 for v in x]),
    ("neg", lambda x: [-v for v in x]),
    ("sq", lambda x: [v * v for v in x]),
    ("abs", lambda x: [abs(v) for v in x]),
    ("evens", lambda x: [v for v in x if v % 2 == 0]),
    ("odds", lambda x: [v for v in x if v % 2]),
    ("pos", lambda x: [v for v in x if v > 0]),
    ("negs", lambda x: [v for v in x if v < 0]),
    ("take2", lambda x: x[:2]),
    ("take3", lambda x: x[:3]),
    ("drop1", lambda x: x[1:]),
    ("drop2", lambda x: x[2:]),
    ("cumsum", lambda x: list(accumulate(x))),
    ("cummax", _cummax),
    ("dedup", _dedup),
    ("diff", lambda x: [x[i + 1] - x[i] for i in range(len(x) - 1)]),
    ("init", lambda x: x[:-1]),
    ("rotl", lambda x: x[1:] + x[:1]),
]
NAMES = [n for n, _ in PRIMS]
FUNCS = [f for _, f in PRIMS]
NPRIM = len(PRIMS)          # 24
END = NPRIM                 # token id used for padding / end-of-program
V = NPRIM + 1               # vocabulary size seen by the proposers
TOK = {n: i for i, n in enumerate(NAMES)}


def run(prog, xs):
    """Apply a program (list of token ids) to a list. Returns None if values overflow."""
    for t in prog:
        xs = FUNCS[t](xs)
        if xs and max(max(xs), -min(xs)) > VAL_CAP:
            return None
    return xs


# ----------------------------------------------------------------------------
# Program priors ("regimes")
# ----------------------------------------------------------------------------
LEN_P = [0.05, 0.15, 0.25, 0.30, 0.25] if MAXLEN == 5 else [0.03, 0.07, 0.15, 0.20, 0.20, 0.20, 0.15][:MAXLEN]


def make_library(lib_seed=1234, n_idioms=24):
    """Hidden library of idioms and wrapper pairs for the 'idiom' regime."""
    r = random.Random(lib_seed)
    idioms = []
    while len(idioms) < n_idioms:
        k = 2 if r.random() < 0.5 else 3
        idi = tuple(r.randrange(NPRIM) for _ in range(k))
        if idi not in idioms:
            idioms.append(idi)
    wrappers = [("neg", "neg"), ("rev", "rev"), ("add1", "sub1"), ("sub1", "add1"),
                ("mul2", "div2"), ("sort", "rev")]
    wrappers = [(TOK[a], TOK[b]) for a, b in wrappers]
    weights = [1.0 / (i + 1) for i in range(n_idioms)]   # Zipf
    return idioms, weights, wrappers


LIB = make_library()


def sample_program(rng, regime):
    n = rng.choices(list(range(1, MAXLEN + 1)), LEN_P)[0]
    if regime == "uniform":
        return [rng.randrange(NPRIM) for _ in range(n)]
    idioms, weights, wrappers = LIB
    if n >= 3 and rng.random() < 0.3:                      # wrapped: open, inner, close
        o, c = rng.choice(wrappers)
        inner = []
        while len(inner) < n - 2:
            if rng.random() < 0.7:
                inner += list(rng.choices(idioms, weights)[0])
            else:
                inner.append(rng.randrange(NPRIM))
        return [o] + inner[: n - 2] + [c]
    prog = []
    while len(prog) < n:
        if rng.random() < 0.7:
            prog += list(rng.choices(idioms, weights)[0])
        else:
            prog.append(rng.randrange(NPRIM))
    return prog[:n]


def sample_inputs(rng, n_ex=5):
    return [[rng.randint(-9, 9) for _ in range(rng.randint(6, 9))] for _ in range(n_ex)]


def make_task(rng, regime, max_tries=1000):
    """Returns (program, inputs, outputs) with non-degenerate outputs."""
    for _ in range(max_tries):
        prog = sample_program(rng, regime)
        ins = sample_inputs(rng)
        outs = [run(prog, a) for a in ins]
        if any(o is None for o in outs):
            continue
        if sum(1 for o in outs if o) < 4:                  # mostly non-empty
            continue
        if sum(len(o) for o in outs) < 6:
            continue
        if len({tuple(o) for o in outs}) < 3:              # not (near) constant
            continue
        if outs == ins:                                    # not the identity
            continue
        if max(abs(v) for o in outs for v in o) > 999:
            continue
        return prog, ins, outs
    raise RuntimeError("could not sample a valid task")


# ----------------------------------------------------------------------------
# Discrete features of the I/O examples (identical input for every learned proposer)
# ----------------------------------------------------------------------------
FEAT_CARD = [5, 4, 3, 3, 2, 2, 2, 2, 4, 2, 2, 2, 3, 4, 3]
FEAT_NAMES = ["len_rel", "order", "parity", "sign", "submultiset", "mult3", "mult4",
              "squares", "magnitude", "dups", "first_eq", "last_eq", "sum_rel",
              "comonotone", "prefix_suffix"]


def _is_sq(v):
    if v < 0:
        return False
    r = math.isqrt(v)
    return r * r == v


def features(ins, outs):
    n = len(ins)
    li = [len(a) for a in ins]
    lo = [len(b) for b in outs]
    if all(lo[i] == li[i] for i in range(n)):
        f0 = 0
    elif all(lo[i] == li[i] - 1 for i in range(n)):
        f0 = 1
    elif all(lo[i] == li[i] - 2 for i in range(n)):
        f0 = 2
    elif all(l <= 3 for l in lo):
        f0 = 3
    else:
        f0 = 4
    multi = [b for b in outs if len(b) >= 2]
    if not multi:
        f1 = 3
    else:
        asc = all(all(b[i] <= b[i + 1] for i in range(len(b) - 1)) for b in multi)
        desc = all(all(b[i] >= b[i + 1] for i in range(len(b) - 1)) for b in multi)
        f1 = 0 if asc else (1 if desc else 2)
    flat = [v for b in outs for v in b]
    ne = sum(1 for v in flat if v % 2 == 0)
    f2 = 0 if ne == len(flat) else (1 if ne == 0 else 2)
    if all(v >= 0 for v in flat):
        f3 = 0
    elif all(v <= 0 for v in flat):
        f3 = 1
    else:
        f3 = 2
    f4 = int(all(not (Counter(b) - Counter(a)) for a, b in zip(ins, outs)))
    f5 = int(all(v % 3 == 0 for v in flat))
    f6 = int(all(v % 4 == 0 for v in flat))
    f7 = int(all(_is_sq(v) for v in flat))
    mi = max(1, max(abs(v) for a in ins for v in a))
    mo = max(abs(v) for v in flat)
    r = mo / mi
    f8 = 0 if r <= 0.6 else (1 if r <= 1.5 else (2 if r <= 4 else 3))
    f9 = int(any(len(set(b)) < len(b) for b in outs))
    nz = [(a, b) for a, b in zip(ins, outs) if b]
    f10 = int(all(b[0] == a[0] for a, b in nz))
    f11 = int(all(b[-1] == a[-1] for a, b in nz))
    si = [sum(a) for a in ins]
    so = [sum(b) for b in outs]
    if all(so[i] > si[i] for i in range(n)):
        f12 = 0
    elif all(so[i] < si[i] for i in range(n)):
        f12 = 1
    else:
        f12 = 2
    if f0 != 0:
        f13 = 3
    else:
        inc = dec = True
        for a, b in zip(ins, outs):
            pairs = sorted(zip(a, b))
            for (a1, b1), (a2, b2) in zip(pairs, pairs[1:]):
                if a1 < a2:
                    if b1 > b2:
                        inc = False
                    if b1 < b2:
                        dec = False
        f13 = 0 if inc else (1 if dec else 2)
    pre = all(a[: len(b)] == b for a, b in zip(ins, outs))
    suf = all(a[len(a) - len(b):] == b for a, b in zip(ins, outs))
    f14 = 0 if pre else (1 if suf else 2)
    return (f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14)


def make_dataset(n, regime, seed):
    """List of dicts: prog, ins, outs, feat."""
    rng = random.Random(seed)
    data = []
    for _ in range(n):
        prog, ins, outs = make_task(rng, regime)
        data.append({"prog": prog, "ins": ins, "outs": outs, "feat": features(ins, outs)})
    return data


def pad(prog):
    return list(prog) + [END] * (MAXLEN - len(prog))


if __name__ == "__main__":
    import time
    for regime in ("uniform", "idiom"):
        t = time.time()
        d = make_dataset(3000, regime, 0)
        dt = time.time() - t
        cfgs = Counter(x["feat"] for x in d)
        progs = Counter(tuple(x["prog"]) for x in d)
        lens = Counter(len(x["prog"]) for x in d)
        print(f"{regime}: {dt:.2f}s for 3000 tasks | distinct feature configs {len(cfgs)} | "
              f"distinct programs {len(progs)} | lengths {sorted(lens.items())}")
        for k in range(len(FEAT_CARD)):
            c = Counter(x["feat"][k] for x in d)
            assert max(c) < FEAT_CARD[k]
            print("   ", FEAT_NAMES[k], [round(c.get(i, 0) / len(d), 2) for i in range(FEAT_CARD[k])])
        ex = d[0]
        print("   example:", [NAMES[t] for t in ex["prog"]], ex["ins"][0], "->", ex["outs"][0])
