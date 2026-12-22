"""The UMSD skeleton canonical form, version 1.1: the Python reference (docs/umsd_skeleton_canonical_form_v1.1.md).

Five kinds, each with its own group and namespace (kind byte): 1 vector field, 2 polynomial invariant, 3 invariant
family, 4 polyhedron, 5 operation table. The canonical bytes are b"SKEL1" + kind + n + the smallest body over every
permutation of the variables (of the carrier for tables); the digest is their SHA-256. Exact rationals throughout.

    canonicalize(data) -> bytes          orbit_size(data) -> int
    canonical_sha(data) -> bytes         explain(data) -> (sigma, lambda)

Batch mode, as the specification's section 7 defines (one lowercase-hex input per line):

    python3 src/skeleton_canon.py --batch < inputs.hex > outputs.tsv
"""
from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations

MAGIC = b"SKEL1"
VF, PI, IF, PH, OT = 1, 2, 3, 4, 5
KINDS = {VF: "VF", PI: "PI", IF: "IF", PH: "PH", OT: "OT"}
KIND_BYTE = {v: k for k, v in KINDS.items()}
N_MAX = 8

_INT = r"(?:0|[1-9][0-9]*)"
_COEF = re.compile(rf"^(-?{_INT})/([1-9][0-9]*)$")
_FACTOR = re.compile(rf"^x({_INT})\^([1-9][0-9]*)$")
_ENTRY = re.compile(rf"^{_INT}$")


class SkeletonInputError(ValueError):
    """The input bytes are not in the grammar of section 6."""


# ------------------------------------------------------------------------------------------------------- numbers
def fmt(c: Fraction) -> str:
    return f"{c.numerator}/{c.denominator}"


def _coef(text: str) -> Fraction:
    m = _COEF.match(text)
    if not m:
        raise SkeletonInputError(f"bad coefficient {text!r}")
    if m.group(1) == "-0":
        raise SkeletonInputError("negative zero")
    return Fraction(int(m.group(1)), int(m.group(2)))


def mono_key(m: tuple) -> str:
    return "*".join(f"x{i}^{e}" for i, e in enumerate(m) if e)


def term_str(m: tuple, c: Fraction) -> str:
    k = mono_key(m)
    return fmt(c) + ("*" + k if k else "")


def _sorted_items(p: dict) -> list:
    return sorted(p.items(), key=lambda t: mono_key(t[0]).encode())


def poly_str(p: dict) -> str:
    return "|".join(term_str(m, c) for m, c in _sorted_items(p) if c != 0)


# ------------------------------------------------------------------------------------------------------- parsing
@dataclass(frozen=True)
class System:
    kind: int
    n: int
    data: tuple   # VF: tuple of polys (dicts as tuples); PI: (poly,); IF: polys; PH: rows; OT: table rows


def _poly(text: str, n: int) -> dict:
    out: dict = {}
    if text == "":
        return out
    for t in text.split("|"):
        parts = t.split("*")
        c = _coef(parts[0])
        m = [0] * n
        seen = set()
        for f in parts[1:]:
            fm = _FACTOR.match(f)
            if not fm:
                raise SkeletonInputError(f"bad factor {f!r}")
            i, e = int(fm.group(1)), int(fm.group(2))
            if i >= n or i in seen:
                raise SkeletonInputError(f"variable x{i} out of range or repeated in a term")
            seen.add(i)
            m[i] = e
        key = tuple(m)
        out[key] = out.get(key, 0) + c
    return {k: v for k, v in out.items() if v != 0}


def parse(data: bytes) -> System:
    if not isinstance(data, (bytes, bytearray)) or len(data) < 7 or bytes(data[:5]) != MAGIC:
        raise SkeletonInputError("missing SKEL1 header")
    kind, n = data[5], data[6]
    if kind not in KINDS:
        raise SkeletonInputError(f"unknown kind byte {kind}")
    if not 1 <= n <= N_MAX:
        raise SkeletonInputError(f"n = {n} outside 1..{N_MAX}")
    try:
        body = bytes(data[7:]).decode("ascii")
    except UnicodeDecodeError as exc:
        raise SkeletonInputError("body is not ASCII") from exc
    if any(ch.isspace() for ch in body):
        raise SkeletonInputError("whitespace in body")
    if kind == VF:
        parts = body.split(";")
        if len(parts) != n:
            raise SkeletonInputError("a vector field needs exactly n equations")
        eqs: list = [None] * n
        for part in parts:
            head, sep, rest = part.partition(":")
            if not sep or not head.startswith("E") or not _ENTRY.match(head[1:]):
                raise SkeletonInputError(f"bad equation label in {part!r}")
            i = int(head[1:])
            if i >= n or eqs[i] is not None:
                raise SkeletonInputError(f"equation index {i} out of range or repeated")
            eqs[i] = _poly(rest, n)
        return System(VF, n, tuple(tuple(sorted(e.items())) for e in eqs))
    if kind == PI:
        return System(PI, n, (tuple(sorted(_poly(body, n).items())),))
    if kind == IF:
        return System(IF, n, tuple(tuple(sorted(_poly(p, n).items())) for p in body.split(";")))
    if kind == PH:
        rows = []
        if body != "":
            for r in body.split(";"):
                lhs, sep, rhs = r.partition("<=")
                if not sep:
                    raise SkeletonInputError(f"bad row {r!r}")
                a = tuple(_coef(c) for c in lhs.split(","))
                if len(a) != n:
                    raise SkeletonInputError("a row needs n coefficients")
                if all(v == 0 for v in a):
                    raise SkeletonInputError("a row with every coefficient zero")
                rows.append((a, _coef(rhs)))
        return System(PH, n, tuple(rows))
    entries = body.split(",")
    if len(entries) != n * n or not all(_ENTRY.match(e) for e in entries):
        raise SkeletonInputError("a table needs n*n decimal entries")
    vals = [int(e) for e in entries]
    if any(v >= n for v in vals):
        raise SkeletonInputError("table entry outside the carrier")
    return System(OT, n, tuple(tuple(vals[a * n:(a + 1) * n]) for a in range(n)))


# ------------------------------------------------------------------------------------------- bodies under sigma
def _rename(m: tuple, s: tuple) -> tuple:
    out = [0] * len(m)
    for i, e in enumerate(m):
        out[s[i]] = e
    return tuple(out)


def _lead(p: dict) -> Fraction:
    return _sorted_items(p)[0][1]


def _rref_rows(polys: list) -> list:
    monos = sorted({m for p in polys for m in p}, key=lambda m: mono_key(m).encode())
    rows = [[p.get(m, Fraction(0)) for m in monos] for p in polys]
    r = 0
    for c in range(len(monos)):
        piv = next((i for i in range(r, len(rows)) if rows[i][c] != 0), None)
        if piv is None:
            continue
        rows[r], rows[piv] = rows[piv], rows[r]
        inv = rows[r][c]
        rows[r] = [v / inv for v in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][c] != 0:
                f = rows[i][c]
                rows[i] = [a - f * b for a, b in zip(rows[i], rows[r])]
        r += 1
    return [{m: v for m, v in zip(monos, row) if v != 0} for row in rows[:r]]


def body_and_lambda(sys_: System, s: tuple) -> tuple[str, Fraction]:
    """The body of section 5 under the permutation s (s[i] = new index of variable i), and the divisor used."""
    n, kind = sys_.n, sys_.kind
    one = Fraction(1)
    if kind == VF:
        new = [None] * n
        for i, eq in enumerate(sys_.data):
            new[s[i]] = {_rename(m, s): c for m, c in eq}
        first = next((e for e in new if e), None)
        lam = _lead(first) if first else one
        return ";".join(f"E{i}:" + poly_str({m: c / lam for m, c in e.items()}) for i, e in enumerate(new)), lam
    if kind == PI:
        p = {_rename(m, s): c for m, c in sys_.data[0]}
        lam = _lead(p) if p else one
        return poly_str({m: c / lam for m, c in p.items()}), lam
    if kind == IF:
        rows = _rref_rows([{_rename(m, s): c for m, c in g} for g in sys_.data])
        return ";".join(poly_str(r) for r in rows), one
    if kind == PH:
        out = set()
        for a, b in sys_.data:
            na = [None] * n
            for i, v in enumerate(a):
                na[s[i]] = v
            d = abs(next(v for v in na if v != 0))
            out.add(",".join(fmt(v / d) for v in na) + "<=" + fmt(b / d))
        return ";".join(sorted(out, key=lambda r: r.encode())), one
    table = [[0] * n for _ in range(n)]
    for a in range(n):
        for b in range(n):
            table[s[a]][s[b]] = s[sys_.data[a][b]]
    return ",".join(str(v) for row in table for v in row), one


@dataclass(frozen=True)
class Canonical:
    canonical: bytes
    sigma: tuple
    lam: Fraction
    orbit_size: int

    @property
    def body(self) -> str:
        return self.canonical[7:].decode("ascii")

    @property
    def sha256(self) -> bytes:
        return hashlib.sha256(self.canonical).digest()


def canonical_of(sys_: System) -> Canonical:
    best, best_s, best_lam, bodies = None, None, None, set()
    for s in permutations(range(sys_.n)):             # lexicographic order: the first minimum has the smallest sigma
        body, lam = body_and_lambda(sys_, s)
        bodies.add(body)
        enc = body.encode("ascii")
        if best is None or enc < best:
            best, best_s, best_lam = enc, s, lam
    head = MAGIC + bytes([sys_.kind, sys_.n])
    return Canonical(head + best, best_s, best_lam, len(bodies))


def canonicalize(data: bytes) -> bytes:
    return canonical_of(parse(data)).canonical


def orbit_size(data: bytes) -> int:
    return canonical_of(parse(data)).orbit_size


def canonical_sha(data: bytes) -> bytes:
    return canonical_of(parse(data)).sha256


def explain(data: bytes) -> tuple[list, str]:
    c = canonical_of(parse(data))
    return list(c.sigma), fmt(c.lam)


def encode(kind: str, n: int, body: str) -> bytes:
    return MAGIC + bytes([KIND_BYTE[kind], n]) + body.encode("ascii")


# ----------------------------------------------------------------------------------------- helpers for the miner
def transposition_automorphisms(c: Canonical) -> tuple[int, int]:
    """(number of variable transpositions that map the canonical system to itself, number of transpositions)."""
    sys_ = parse(c.canonical)
    n = sys_.n
    base = c.body
    hits = total = 0
    for i in range(n):
        for j in range(i + 1, n):
            s = list(range(n))
            s[i], s[j] = j, i
            total += 1
            hits += body_and_lambda(sys_, tuple(s))[0] == base
    return hits, total


def symmetry(c: Canonical) -> Fraction:
    hits, total = transposition_automorphisms(c)
    return Fraction(hits, total) if total else Fraction(0)


def nodes(c: Canonical) -> int:
    """Section 3 of the miner specification, counted on the canonical form."""
    sys_ = parse(c.canonical)
    n = sys_.n
    if sys_.kind == VF:
        return 2 * n + sum(len(e) for e in sys_.data)
    if sys_.kind == PI:
        return n + len(sys_.data[0])
    if sys_.kind == IF:
        rows = [r for r in sys_.data if r]
        return n + sum(len(r) for r in rows) + len(rows)
    if sys_.kind == PH:
        return n + len(sys_.data)
    return n * n


def apply(sys_: System, s: tuple, lam: Fraction) -> str:
    """The body of sys_ renamed by s and divided by lam (lam ignored for kinds without a scale): for replay checks."""
    if sys_.kind in (VF, PI):
        n = sys_.n
        if sys_.kind == VF:
            new = [None] * n
            for i, eq in enumerate(sys_.data):
                new[s[i]] = {_rename(m, s): c / lam for m, c in eq}
            return ";".join(f"E{i}:" + poly_str(e) for i, e in enumerate(new))
        return poly_str({_rename(m, s): c / lam for m, c in sys_.data[0]})
    return body_and_lambda(sys_, s)[0]


# --------------------------------------------------------------------------------------------------- batch mode
_HEX_LINE = re.compile(r"(?:[0-9a-f]{2})*")


def batch_line(line: str) -> str:
    """One batch-mode line (section 7): the lowercase hexadecimal of the input bytes and nothing else (no
    uppercase, no whitespace; only a trailing newline is removed). An empty line is a zero-byte input."""
    if line.endswith("\n"):
        line = line[:-1]
    if not _HEX_LINE.fullmatch(line):
        return "ERROR\tnot lowercase hexadecimal of even length"
    try:
        data = bytes.fromhex(line)
        c = canonical_of(parse(data))
    except (SkeletonInputError, ValueError) as exc:
        return f"ERROR\t{str(exc).replace(chr(9), ' ')}"
    return "\t".join([c.canonical.hex(), c.sha256.hex(), str(c.orbit_size), ",".join(map(str, c.sigma)), fmt(c.lam)])


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["--batch"]:
        print(__doc__)
        return 2
    for line in sys.stdin:                      # one output line for every input line, blank ones included
        sys.stdout.write(batch_line(line) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
