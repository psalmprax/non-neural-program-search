"""The superoptimizer's vocabulary: 64-bit machine words, 34 operations (C: dom_b64.h, same order).

Values are held as signed 64-bit integers; arithmetic wraps around and nothing crashes. Every operation has three
meanings that tests keep equal: C (dom_b64.h), Python (FUNCS) and Z3 (Z3[name], on 64-bit bit-vectors)."""
import ctypes

NAME = "b64"
ELEM = ctypes.c_int64
MAXLEN = 1
N_EX = 5
MIN_OUT = 0
DOM_SETUP = (0, 0)
I = "I"
SIGS = [((I,), 0.5), ((I, I), 0.5)]
W = 64
M = (1 << W) - 1


def s64(x):
    x &= M
    return x - (1 << W) if x >> (W - 1) else x


def u(x):
    return x & M


def _c(k):
    return s64(int(k))


FUNCS = [
    ("NOT", (I,), I, lambda x: s64(~x)),
    ("NEG", (I,), I, lambda x: s64(-x)),
    ("INC", (I,), I, lambda x: s64(x + 1)),
    ("DEC", (I,), I, lambda x: s64(x - 1)),
    ("SHL1", (I,), I, lambda x: s64(u(x) << 1)),
    ("SHR1", (I,), I, lambda x: s64(u(x) >> 1)),
    ("SAR1", (I,), I, lambda x: s64(x >> 1)),
    ("SHR2", (I,), I, lambda x: s64(u(x) >> 2)),
    ("SHR4", (I,), I, lambda x: s64(u(x) >> 4)),
    ("SHR8", (I,), I, lambda x: s64(u(x) >> 8)),
    ("SHR16", (I,), I, lambda x: s64(u(x) >> 16)),
    ("SHR32", (I,), I, lambda x: s64(u(x) >> 32)),
    ("SHR56", (I,), I, lambda x: s64(u(x) >> 56)),
    ("SHR63", (I,), I, lambda x: s64(u(x) >> 63)),
    ("SAR63", (I,), I, lambda x: -1 if x < 0 else 0),
    ("AND1", (I,), I, lambda x: x & 1),
    ("AND55", (I,), I, lambda x: s64(x & 0x5555555555555555)),
    ("AND33", (I,), I, lambda x: s64(x & 0x3333333333333333)),
    ("AND0F", (I,), I, lambda x: s64(x & 0x0F0F0F0F0F0F0F0F)),
    ("MUL01", (I,), I, lambda x: s64(x * 0x0101010101010101)),
    ("ISZERO", (I,), I, lambda x: int(x == 0)),
    ("AND", (I, I), I, lambda x, y: s64(x & y)),
    ("OR", (I, I), I, lambda x, y: s64(x | y)),
    ("XOR", (I, I), I, lambda x, y: s64(x ^ y)),
    ("ANDN", (I, I), I, lambda x, y: s64(x & ~y)),
    ("ADD", (I, I), I, lambda x, y: s64(x + y)),
    ("SUB", (I, I), I, lambda x, y: s64(x - y)),
    ("MUL", (I, I), I, lambda x, y: s64(x * y)),
    ("SHL_BY", (I, I), I, lambda x, y: s64(u(x) << (y & 63))),
    ("SHR_BY", (I, I), I, lambda x, y: s64(u(x) >> (y & 63))),
    ("SAR_BY", (I, I), I, lambda x, y: s64(x >> (y & 63))),
    ("ULT", (I, I), I, lambda x, y: int(u(x) < u(y))),
    ("SLT", (I, I), I, lambda x, y: int(x < y)),
    ("EQ", (I, I), I, lambda x, y: int(x == y)),
]
NAMES = [f[0] for f in FUNCS]


def apply(f, args):
    return FUNCS[f][3](*args)


def z3_ops():
    """name -> function of z3 64-bit bit-vectors giving a 64-bit bit-vector (comparisons as 0 or 1); constants are
    made in the arguments' context, so a caller can keep each task in a Z3 context of its own"""
    import z3
    k = lambda v, x: z3.BitVecVal(v, x.sort())
    b = lambda c, x: z3.If(c, k(1, x), k(0, x))
    m6 = lambda y: y & 63
    return {
        "NOT": lambda x: ~x, "NEG": lambda x: -x, "INC": lambda x: x + 1, "DEC": lambda x: x - 1,
        "SHL1": lambda x: x << 1, "SHR1": lambda x: z3.LShR(x, 1), "SAR1": lambda x: x >> 1,
        "SHR2": lambda x: z3.LShR(x, 2), "SHR4": lambda x: z3.LShR(x, 4), "SHR8": lambda x: z3.LShR(x, 8),
        "SHR16": lambda x: z3.LShR(x, 16), "SHR32": lambda x: z3.LShR(x, 32), "SHR56": lambda x: z3.LShR(x, 56),
        "SHR63": lambda x: z3.LShR(x, 63), "SAR63": lambda x: x >> 63, "AND1": lambda x: x & 1,
        "AND55": lambda x: x & k(0x5555555555555555, x), "AND33": lambda x: x & k(0x3333333333333333, x),
        "AND0F": lambda x: x & k(0x0F0F0F0F0F0F0F0F, x), "MUL01": lambda x: x * k(0x0101010101010101, x),
        "ISZERO": lambda x: b(x == 0, x),
        "AND": lambda x, y: x & y, "OR": lambda x, y: x | y, "XOR": lambda x, y: x ^ y, "ANDN": lambda x, y: x & ~y,
        "ADD": lambda x, y: x + y, "SUB": lambda x, y: x - y, "MUL": lambda x, y: x * y,
        "SHL_BY": lambda x, y: x << m6(y), "SHR_BY": lambda x, y: z3.LShR(x, m6(y)), "SAR_BY": lambda x, y: x >> m6(y),
        "ULT": lambda x, y: b(z3.ULT(x, y), x), "SLT": lambda x, y: b(x < y, x), "EQ": lambda x, y: b(x == y, x),
    }


def _number(rng):
    """a mix: uniform over 64 bits, small, small negative, powers of two and their neighbours, a few bits, runs of
    ones, a repeated byte (the inputs where bit tricks go wrong)"""
    k = rng.randrange(9)
    if k == 0:
        return s64(rng.getrandbits(64))
    if k == 1:
        return rng.randint(0, 255)
    if k == 2:
        return -rng.randint(1, 256)
    if k == 3:
        return s64(1 << rng.randrange(64))
    if k == 4:
        return s64((1 << rng.randint(1, 63)) - 1)
    if k == 5:
        return s64((1 << rng.randrange(64)) + rng.choice((-1, 1)))
    if k == 6:
        x = 0
        for _ in range(rng.randint(1, 6)):
            x |= 1 << rng.randrange(64)
        return s64(x)
    if k == 7:
        lo = rng.randrange(64); hi = rng.randint(lo + 1, 64)
        return s64(((1 << hi) - 1) ^ ((1 << lo) - 1))
    return s64(rng.randint(1, 255) * 0x0101010101010101)


def sample_inputs(rng, sig):
    return [_number(rng) for _ in sig]


def to_codes(v):
    raise TypeError("b64 has no sequences")


def from_codes(c):
    raise TypeError("b64 has no sequences")
