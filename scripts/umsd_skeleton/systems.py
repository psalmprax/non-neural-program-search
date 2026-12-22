"""Small helpers for writing Phase 0 system records (docs/prereg_umsd_skeleton_miner_001.md).

Polynomials are dicts {exponent tuple: Fraction}. Records carry systems in the loose input grammar of
docs/umsd_skeleton_canonical_form_v1.1.md (section 6). This module writes records; it is not the canonicalizer.
"""
from fractions import Fraction
import re

SI = ("length", "mass", "time", "electric_current", "temperature", "amount_of_substance", "luminous_intensity")
TIME = (0, 0, 1, 0, 0, 0, 0)


def dim(**exps):
    """dim(L=1, T=-1) -> 7-tuple of Fractions in the semantic envelope's SI order."""
    keys = {"L": 0, "M": 1, "T": 2, "I": 3, "K": 4, "N": 5, "J": 6}
    out = [Fraction(0)] * 7
    for k, v in exps.items():
        out[keys[k]] = Fraction(v)
    return tuple(out)


def dim_add(a, b, k=1):
    return tuple(x + k * y for x, y in zip(a, b))


def dim_json(d):
    return [str(Fraction(x)) for x in d]


def frac(text):
    """Exact Fraction from an int, Fraction, or decimal/ratio string; never from a float."""
    if isinstance(text, Fraction):
        return text
    if isinstance(text, bool) or isinstance(text, float):
        raise TypeError("exact values only")
    return Fraction(text)


def coef_str(c):
    c = Fraction(c)
    return f"{c.numerator}/{c.denominator}"


def mono_str(m):
    return "*".join(f"x{i}^{e}" for i, e in enumerate(m) if e)


def term_str(m, c):
    k = mono_str(m)
    return coef_str(c) + ("*" + k if k else "")


def poly_str(p):
    """A polynomial in the input grammar, terms in monomial-key order (zero coefficients dropped)."""
    items = sorted(((m, c) for m, c in p.items() if c != 0), key=lambda t: mono_str(t[0]).encode())
    return "|".join(term_str(m, c) for m, c in items)


_TERM = re.compile(r"^(-?\d+)/(\d+)((?:\*x\d+\^\d+)*)$")


def parse_poly(text, n):
    """The inverse of poly_str for well-formed input (used to derive dimensions and to check records)."""
    out = {}
    if text == "":
        return out
    for t in text.split("|"):
        mt = _TERM.match(t)
        if not mt:
            raise ValueError(f"bad term {t!r}")
        c = Fraction(int(mt.group(1)), int(mt.group(2)))
        m = [0] * n
        for f in mt.group(3).split("*")[1:]:
            i, e = f[1:].split("^")
            m[int(i)] += int(e)
        out[tuple(m)] = out.get(tuple(m), 0) + c
    return {m: c for m, c in out.items() if c != 0}


def poly(spec, n):
    """poly({'x0^1*x1^2': '3/2', '': -1}, n) with factor-string keys."""
    out = {}
    for key, c in spec.items():
        m = [0] * n
        if key:
            for f in key.split("*"):
                i, e = f[1:].split("^")
                m[int(i)] += int(e)
        out[tuple(m)] = out.get(tuple(m), 0) + frac(c)
    return {m: c for m, c in out.items() if c != 0}


def vf_body(eqs):
    return ";".join(f"E{i}:" + poly_str(p) for i, p in enumerate(eqs))


def ph_body(rows):
    return ";".join(",".join(coef_str(a) for a in row[0]) + "<=" + coef_str(row[1]) for row in rows)


def ot_body(table):
    return ",".join(str(v) for row in table for v in row)


def vf_cdims(eqs, dims):
    """Coefficient dimensions that make every term of equation i have dim(x_i) / time (homogeneity)."""
    out = []
    for i, p in enumerate(eqs):
        target = dim_add(dims[i], TIME, -1)
        row = {}
        for m in p:
            d = target
            for j, e in enumerate(m):
                d = dim_add(d, dims[j], -e)
            row[mono_str(m)] = dim_json(d)
        out.append(row)
    return out


def record(rid, kind, n, body, *, field, source, stratum, variables=None, dims=None, cdims=None,
           results=None, note=None):
    rec = {"id": rid, "kind": kind, "n": n, "body": body, "field": field, "source": source, "stratum": stratum,
           "variables": variables, "dims": [dim_json(d) for d in dims] if dims else None, "cdims": cdims,
           "results": results or {}}
    if note:
        rec["note"] = note
    return rec
