"""Study 28, vocabulary BV: 32-bit bit-vectors, 30 functions (C: dom_bv.h, same order). Values are held as
signed 32-bit integers; arithmetic wraps around and nothing crashes.

Inputs: one number (half the tasks) or two. A number is drawn from a mix: uniform over 32 bits, small (0 to
255), small negative, a power of two, a power of two minus one, a few random bits, a repeated byte."""
import ctypes

NAME = "bv"
ELEM = ctypes.c_int32
MAXLEN = 1
N_EX = 5
MIN_OUT = 0
DOM_SETUP = (0, 0)
I = "I"
SIGS = [((I,), 0.5), ((I, I), 0.5)]
M = 0xFFFFFFFF


def s32(x):
    x &= M
    return x - (1 << 32) if x >> 31 else x


def u(x):
    return x & M


FUNCS = [
    ("NOT", (I,), I, lambda x: s32(~x)),
    ("NEG", (I,), I, lambda x: s32(-x)),
    ("INC", (I,), I, lambda x: s32(x + 1)),
    ("DEC", (I,), I, lambda x: s32(x - 1)),
    ("SHL1", (I,), I, lambda x: s32(u(x) << 1)),
    ("SHR1", (I,), I, lambda x: s32(u(x) >> 1)),
    ("SAR1", (I,), I, lambda x: s32(x >> 1)),
    ("SHL8", (I,), I, lambda x: s32(u(x) << 8)),
    ("SHR8", (I,), I, lambda x: s32(u(x) >> 8)),
    ("SHR16", (I,), I, lambda x: s32(u(x) >> 16)),
    ("LOWBIT", (I,), I, lambda x: s32(x & -x)),
    ("CLEAR_LOWBIT", (I,), I, lambda x: s32(x & (x - 1))),
    ("SET_LOWZERO", (I,), I, lambda x: s32(x | (x + 1))),
    ("MASK_TO_LOWBIT", (I,), I, lambda x: s32(x ^ (x - 1))),
    ("POPCOUNT", (I,), I, lambda x: bin(u(x)).count("1")),
    ("BYTE0", (I,), I, lambda x: x & 0xFF),
    ("SIGNMASK", (I,), I, lambda x: -1 if x < 0 else 0),
    ("ISZERO", (I,), I, lambda x: int(x == 0)),
    ("AND", (I, I), I, lambda x, y: s32(x & y)),
    ("OR", (I, I), I, lambda x, y: s32(x | y)),
    ("XOR", (I, I), I, lambda x, y: s32(x ^ y)),
    ("ADD", (I, I), I, lambda x, y: s32(x + y)),
    ("SUB", (I, I), I, lambda x, y: s32(x - y)),
    ("MUL", (I, I), I, lambda x, y: s32(x * y)),
    ("ANDNOT", (I, I), I, lambda x, y: s32(x & ~y)),
    ("SHL_BY", (I, I), I, lambda x, y: s32(u(x) << (y & 31))),
    ("SHR_BY", (I, I), I, lambda x, y: s32(u(x) >> (y & 31))),
    ("MIN_U", (I, I), I, lambda x, y: s32(min(u(x), u(y)))),
    ("MAX_U", (I, I), I, lambda x, y: s32(max(u(x), u(y)))),
    ("LT_U", (I, I), I, lambda x, y: int(u(x) < u(y))),
]
NAMES = [f[0] for f in FUNCS]


def apply(f, args):
    return FUNCS[f][3](*args)


def _number(rng):
    k = rng.randrange(7)
    if k == 0:
        return s32(rng.getrandbits(32))
    if k == 1:
        return rng.randint(0, 255)
    if k == 2:
        return -rng.randint(1, 128)
    if k == 3:
        return s32(1 << rng.randrange(32))
    if k == 4:
        return s32((1 << rng.randint(1, 31)) - 1)
    if k == 5:
        x = 0
        for _ in range(rng.randint(1, 5)):
            x |= 1 << rng.randrange(32)
        return s32(x)
    b = rng.randint(1, 255)
    return s32(b * 0x01010101)


def sample_inputs(rng, sig):
    return [_number(rng) for _ in sig]


def to_codes(v):
    raise TypeError("BV has no sequences")


def from_codes(c):
    raise TypeError("BV has no sequences")
