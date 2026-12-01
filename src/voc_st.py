"""Study 28, vocabulary ST: strings and small numbers, 38 functions (C: dom_st.h, same order).

Inputs: a string (half the tasks), a string and a number (0 to 6), or two strings. Strings come from templates
with the shapes of spreadsheet text - names, e-mail addresses, dates, phone numbers, codes, comma lists, file
names, padded text - in random case, at most 20 characters. A string longer than 24 or a number outside +-64 is
a crash."""
import ctypes

NAME = "st"
ELEM = ctypes.c_int8
MAXLEN = 24
N_EX = 5
CAPN = 64
MIN_OUT = 5
DOM_SETUP = (CAPN, 0)
S, I = "L", "I"                      # a string is the vocabulary's sequence type
SIGS = [((S,), 0.5), ((S, I), 0.2), ((S, S), 0.3)]

WORDS = ["ann", "bob", "lee", "max", "eva", "tom", "kim", "joe", "sue", "ray", "jan", "ida", "red", "blue", "gold", "data", "plan", "note",
         "mail", "shop", "park", "lake", "rose", "west", "east", "home", "work", "city", "team", "book"]
DOMAINS = ["web", "mail", "corp", "uni", "net"]
TLDS = ["com", "org", "de", "io"]


def _up(c):
    return chr(ord(c) - 32) if "a" <= c <= "z" else c


def _lo(c):
    return chr(ord(c) + 32) if "A" <= c <= "Z" else c


def _ok(v):
    if isinstance(v, str):
        return len(v) <= MAXLEN
    return -CAPN <= v <= CAPN


def _before(s, ch):
    p = s.find(ch)
    return s if p < 0 else s[:p]


def _after(s, ch):
    p = s.find(ch)
    return "" if p < 0 else s[p + 1:]


def _starts(s):
    return [i for i, c in enumerate(s) if c != " " and (i == 0 or s[i - 1] == " ")]


def _find(a, b):
    if not b:
        return None
    p = a.find(b)
    return p if p >= 0 else None


def _num(x):
    return x if -CAPN <= x <= CAPN else None


FUNCS = [
    ("UPPER", (S,), S, lambda s: "".join(_up(c) for c in s)),
    ("LOWER", (S,), S, lambda s: "".join(_lo(c) for c in s)),
    ("CAPITALIZE", (S,), S, lambda s: "".join(_up(c) if i == 0 else _lo(c) for i, c in enumerate(s))),
    ("TITLE", (S,), S, lambda s: "".join(_up(c) if (i == 0 or s[i - 1] == " ") else _lo(c) for i, c in enumerate(s))),
    ("TRIM", (S,), S, lambda s: s.strip(" ")),
    ("REVERSE", (S,), S, lambda s: s[::-1]),
    ("FIRST_WORD", (S,), S, lambda s: _before(s, " ")),
    ("LAST_WORD", (S,), S, lambda s: s[s.rfind(" ") + 1:]),
    ("DROP_FIRST_WORD", (S,), S, lambda s: _after(s, " ")),
    ("BEFORE_COMMA", (S,), S, lambda s: _before(s, ",")),
    ("AFTER_COMMA", (S,), S, lambda s: _after(s, ",")),
    ("BEFORE_DASH", (S,), S, lambda s: _before(s, "-")),
    ("AFTER_DASH", (S,), S, lambda s: _after(s, "-")),
    ("BEFORE_AT", (S,), S, lambda s: _before(s, "@")),
    ("AFTER_AT", (S,), S, lambda s: _after(s, "@")),
    ("BEFORE_DOT", (S,), S, lambda s: _before(s, ".")),
    ("AFTER_DOT", (S,), S, lambda s: "" if s.rfind(".") < 0 else s[s.rfind(".") + 1:]),
    ("NO_SPACES", (S,), S, lambda s: s.replace(" ", "")),
    ("DIGITS", (S,), S, lambda s: "".join(c for c in s if "0" <= c <= "9")),
    ("LETTERS", (S,), S, lambda s: "".join(c for c in s if "a" <= c <= "z" or "A" <= c <= "Z")),
    ("INITIALS", (S,), S, lambda s: "".join(s[i] for i in _starts(s))),
    ("FIRST_CHAR", (S,), S, lambda s: s[0] if s else None),
    ("LAST_CHAR", (S,), S, lambda s: s[-1] if s else None),
    ("LEN", (S,), I, lambda s: len(s)),
    ("COUNT_WORDS", (S,), I, lambda s: len(_starts(s))),
    ("FIND_SPACE", (S,), I, lambda s: s.find(" ") if " " in s else None),
    ("LEFT", (I, S), S, lambda n, s: s[:n] if n >= 0 else None),
    ("RIGHT", (I, S), S, lambda n, s: (s[len(s) - min(n, len(s)):] if n >= 0 else None)),
    ("DROP_LEFT", (I, S), S, lambda n, s: s[n:] if n >= 0 else None),
    ("CONCAT", (S, S), S, lambda a, b: a + b),
    ("JOIN_SPACE", (S, S), S, lambda a, b: a + " " + b),
    ("JOIN_DASH", (S, S), S, lambda a, b: a + "-" + b),
    ("REPLACE_SPACES", (S, S), S, lambda a, b: a.replace(" ", b)),
    ("FIND", (S, S), I, _find),
    ("ADD", (I, I), I, lambda a, b: _num(a + b)),
    ("SUB", (I, I), I, lambda a, b: _num(a - b)),
    ("INC", (I,), I, lambda a: _num(a + 1)),
    ("DEC", (I,), I, lambda a: _num(a - 1)),
]
NAMES = [f[0] for f in FUNCS]


def apply(f, args):
    v = FUNCS[f][3](*args)
    return v if v is not None and _ok(v) else None


def _case(rng, w):
    k = rng.random()
    return w if k < 0.45 else w.capitalize() if k < 0.8 else w.upper()


def _string(rng):
    k = rng.randrange(9)
    w = lambda: _case(rng, rng.choice(WORDS))
    d = lambda n: "".join(rng.choice("0123456789") for _ in range(n))
    if k == 0:
        s = f"{w()} {w()}"
    elif k == 1:
        s = f"{w()} {w()} {w()}"
    elif k == 2:
        s = f"{w()}.{w()}@{rng.choice(DOMAINS)}.{rng.choice(TLDS)}".lower() if rng.random() < 0.7 else f"{w()}@{rng.choice(DOMAINS)}.{rng.choice(TLDS)}"
    elif k == 3:
        s = f"20{d(2)}-{d(2)}-{d(2)}" if rng.random() < 0.5 else f"{d(2)}.{d(2)}.20{d(2)}"
    elif k == 4:
        s = f"{d(3)}-{d(3)}-{d(4)}" if rng.random() < 0.5 else f"+{d(2)} {d(3)} {d(4)}"
    elif k == 5:
        s = f"{rng.choice(WORDS).upper()[:2]}-{d(rng.randint(2, 5))}"
    elif k == 6:
        s = ", ".join(w() for _ in range(rng.randint(2, 3))) if rng.random() < 0.5 else ",".join(w() for _ in range(rng.randint(2, 4)))
    elif k == 7:
        s = f"{w()}_{d(2)}.{rng.choice(['txt', 'pdf', 'csv', 'tar.gz'])}"
    else:
        s = " " * rng.randint(1, 3) + w() + (" " + w() if rng.random() < 0.5 else "") + " " * rng.randint(0, 3)
    return s[:20]


def sample_inputs(rng, sig):
    return [_string(rng) if t == S else rng.randint(0, 6) for t in sig]


def to_codes(v):
    return [ord(c) for c in v]


def from_codes(c):
    return "".join(chr(x) for x in c)
