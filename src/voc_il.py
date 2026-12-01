"""Study 28, vocabulary IL: integer lists with values up to +-10,000, 38 functions (C: dom_il.h, same order).

Inputs: a list (half the tasks), a list and a number, or two lists. Lists have 0 to 8 elements, with a range drawn
per list (9, 50, 300 or 2000 either side of zero); a number input is 0 to 9. Any value outside +-10,000 or a list
longer than 12 is a crash."""
import ctypes

NAME = "il"
ELEM = ctypes.c_int16
MAXLEN = 12
N_EX = 5
CAP = 10000
MIN_OUT = 5
DOM_SETUP = (CAP, 0)
L, I = "L", "I"
SIGS = [((L,), 0.5), ((L, I), 0.25), ((L, L), 0.25)]
RANGES = (9, 50, 300, 2000)


def _ok(v):
    if isinstance(v, list):
        return len(v) <= MAXLEN and all(-CAP <= x <= CAP for x in v)
    return -CAP <= v <= CAP


def _argmax(xs, sign):
    if not xs:
        return None
    best = 0
    for i in range(1, len(xs)):
        if (xs[i] > xs[best]) if sign > 0 else (xs[i] < xs[best]):
            best = i
    return best


def _unique(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def _cumsum(xs):
    out, s = [], 0
    for x in xs:
        s += x
        out.append(s)
    return out


FUNCS = [
    ("SUM", (L,), I, lambda a: sum(a)),
    ("LEN", (L,), I, lambda a: len(a)),
    ("MAX", (L,), I, lambda a: max(a) if a else None),
    ("MIN", (L,), I, lambda a: min(a) if a else None),
    ("HEAD", (L,), I, lambda a: a[0] if a else None),
    ("LAST", (L,), I, lambda a: a[-1] if a else None),
    ("ARGMAX", (L,), I, lambda a: _argmax(a, 1)),
    ("ARGMIN", (L,), I, lambda a: _argmax(a, -1)),
    ("COUNT_POS", (L,), I, lambda a: sum(x > 0 for x in a)),
    ("COUNT_EVEN", (L,), I, lambda a: sum(x % 2 == 0 for x in a)),
    ("REVERSE", (L,), L, lambda a: a[::-1]),
    ("SORT", (L,), L, lambda a: sorted(a)),
    ("SORT_DESC", (L,), L, lambda a: sorted(a, reverse=True)),
    ("CUMSUM", (L,), L, _cumsum),
    ("DIFFS", (L,), L, lambda a: [a[i + 1] - a[i] for i in range(len(a) - 1)]),
    ("ABS", (L,), L, lambda a: [abs(x) for x in a]),
    ("NEG", (L,), L, lambda a: [-x for x in a]),
    ("MOD10", (L,), L, lambda a: [x % 10 for x in a]),
    ("DIV10", (L,), L, lambda a: [x // 10 for x in a]),
    ("TIMES10", (L,), L, lambda a: [x * 10 for x in a]),
    ("UNIQUE", (L,), L, _unique),
    ("EVENIDX", (L,), L, lambda a: a[::2]),
    ("TAIL", (L,), L, lambda a: a[1:]),
    ("FILTER_POS", (L,), L, lambda a: [x for x in a if x > 0]),
    ("TAKE", (I, L), L, lambda n, a: a[:n] if n >= 0 else None),
    ("DROP", (I, L), L, lambda n, a: a[n:] if n >= 0 else None),
    ("ADD_EACH", (I, L), L, lambda n, a: [x + n for x in a]),
    ("MUL_EACH", (I, L), L, lambda n, a: [x * n for x in a]),
    ("KEEP_GT", (I, L), L, lambda n, a: [x for x in a if x > n]),
    ("ACCESS", (I, L), I, lambda n, a: a[n] if 0 <= n < len(a) else None),
    ("COUNT_GT", (I, L), I, lambda n, a: sum(x > n for x in a)),
    ("ZIP_ADD", (L, L), L, lambda a, b: [x + y for x, y in zip(a, b)]),
    ("ZIP_SUB", (L, L), L, lambda a, b: [x - y for x, y in zip(a, b)]),
    ("ZIP_MAX", (L, L), L, lambda a, b: [max(x, y) for x, y in zip(a, b)]),
    ("CONCAT", (L, L), L, lambda a, b: a + b),
    ("ADD", (I, I), I, lambda a, b: a + b),
    ("SUB", (I, I), I, lambda a, b: a - b),
    ("NEGN", (I,), I, lambda a: -a),
]
NAMES = [f[0] for f in FUNCS]


def apply(f, args):
    v = FUNCS[f][3](*args)
    return v if v is not None and _ok(v) else None


def sample_inputs(rng, sig):
    out = []
    for t in sig:
        if t == L:
            r = rng.choice(RANGES)
            out.append([rng.randint(-r, r) for _ in range(rng.randint(0, 8))])
        else:
            out.append(rng.randint(0, 9))
    return out


def to_codes(v):
    return list(v)


def from_codes(c):
    return list(c)
