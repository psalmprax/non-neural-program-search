"""Bounded deterministic synthesis for small, explicitly declared domains.

Work counts fitted candidate structures and finite optimization alternatives.
All linear algebra and training checks use fractions. A float is interpreted
as a short rational only if it round-trips exactly to that float.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, combinations_with_replacement, product
import json
from math import gcd, prod
from typing import Mapping

from ._sparse import SparseLimits
from .proposers import DiscoveryProblem


DOMAINS = ("rational", "recurrence", "ode", "piecewise", "modular", "bitvector",
           "inequality", "optimization", "tensor")
_OPTIONS = {"modular": {"modulus"}, "bitvector": {"bits"},
            "optimization": {"feasible", "sense"}, "tensor": {"blocks", "max_terms"}}
_CHECK = SparseLimits(max_bits=2048).check


class _Unsupported(ValueError):
    pass


def _fraction(value):
    if type(value) not in (int, float) or not abs(value) < 2**53:
        raise _Unsupported("expected a bounded finite number")
    q = Fraction(value).limit_denominator(1_000_000)
    if float(q) != value:
        raise _Unsupported("no short rational representation")
    return q


def _number(q):
    return int(q) if q.denominator == 1 else float(q)


def _row(names, row):
    if not isinstance(row, Mapping) or set(row) != set(names):
        raise ValueError("input names do not match model")
    return tuple(_fraction(row[n]) for n in names)


def _unique(matrix, n):
    """Streaming Gaussian elimination, rejecting deficient or inconsistent fits."""
    pivots = {}
    for equation in matrix:
        row = list(map(Fraction, equation))
        for i in range(n):
            if not row[i]:
                continue
            if i not in pivots:
                pivots[i] = [_CHECK(t / row[i]) for t in row]
                break
            factor = row[i]
            row = [_CHECK(x - _CHECK(factor*y)) for x, y in zip(row, pivots[i])]
        else:
            if row[-1]:
                return None
    if len(pivots) != n:
        return None
    solution = [0] * n
    for i in reversed(range(n)):
        row = pivots[i]
        value = row[-1]
        for j in range(i + 1, n):
            value = _CHECK(value - _CHECK(row[j] * solution[j]))
        solution[i] = value
    return tuple(solution)


def _dot(coeff, xs):
    return _CHECK(sum(c*x for c, x in zip(coeff, xs)))


def _features(terms, x):
    return tuple(prod(x[i] for i in term) for term in terms)


def _linear(data, terms):
    return _unique(((*_features(terms, x), y) for x, y in data), len(terms))


def _text(weights, labels):
    return " + ".join(f"({c})*{label}" for c, label in zip(weights, labels) if c) or "0"


def _rotate(x, k, bits):
    return ((x << k) | (x >> (bits - k))) & ((1 << bits) - 1)


def _residue(data, modulus):
    # Intersect slope congruences, including noninvertible differences.
    (x0,), y0 = data[0]
    a, step = 0, 1
    for (x,), y in data:
        dx = int(x - x0)
        rem = int(y - y0) - a*dx
        d = gcd(step*dx, modulus)
        if rem % d:
            return None
        m = modulus // d
        if m > 1:
            a += step * ((rem//d * pow(step*dx//d, -1, m)) % m)
            step *= m
    if step != modulus:
        return None
    return a, (int(y0) - a*int(x0)) % modulus


def _compute(domain, p, x):
    if domain == "rational":
        a, b, c, d = map(Fraction, p["coefficients"])
        if not c + d*x[0]:
            raise _Unsupported("rational pole")
        return (a + b*x[0]) / (c + d*x[0])
    if domain == "piecewise":
        side = "left" if x[0] < Fraction(p["cut"]) else "right"
        return _dot(map(Fraction, p[side]), (1, x[0]))
    if domain in ("modular", "bitvector"):
        if x[0].denominator != 1:
            raise _Unsupported("expected integer input")
        v = int(x[0])
        if domain == "modular":
            return (p["a"]*v + p["b"]) % p["modulus"]
        if not 0 <= v < 1 << p["bits"]:
            raise _Unsupported("outside unsigned word range")
        return _rotate(v, p["shift"], p["bits"]) ^ p["mask"]
    if domain == "inequality":
        return int(_dot(p["normal"], x) <= Fraction(p["threshold"]))
    return _dot(map(Fraction, p["weights"]), _features(p["terms"], x))


@dataclass(frozen=True)
class DomainModel:
    family: str
    formula: str
    work_used: int
    _json: str

    @property
    def parameters(self) -> dict:
        return json.loads(self._json)

    def predict(self, row: Mapping[str, float]) -> int | float:
        parameters = self.parameters
        return _number(_compute(self.family, parameters, _row(parameters["names"], row)))


def _option(options, key, default, lo, hi):
    val = options.get(key, default)
    if type(val) is not int or not lo <= val <= hi:
        raise ValueError(f"{key} must be an integer in [{lo}, {hi}]")
    return val


def _tensor_terms(names, options):
    blocks = options.get("blocks")
    if blocks is None:
        return tuple(combinations(range(len(names)), 2))
    if (not isinstance(blocks, (list, tuple)) or not 2 <= len(blocks) <= 3
            or any(not isinstance(b, (list, tuple)) or not 1 <= len(b) <= len(names)
                   for b in blocks)):
        raise ValueError("expected two or three nonempty tensor axes")
    flat = [name for block in blocks for name in block]
    if len(flat) != len(names) or set(flat) != set(names):
        raise ValueError("tensor axes must partition the variables")
    return tuple(product(*[[names.index(n) for n in b] for b in blocks]))


def fit_domain(problem: DiscoveryProblem, domain: str, *, budget: int,
               options: dict | None = None) -> DomainModel | None:
    """Fit one bounded grammar on at most 256 rows and 12 variables.

    Recurrence rows hold lagged terms with the next term as target. ODE rows
    hold state coordinates with one observed derivative as target. Optimization
    fits a quadratic objective and searches every supplied feasible row. Tensor
    blocks optionally specify the ordered groups of a multilinear contraction.
    """
    if domain not in DOMAINS or type(budget) is not int or budget < 1:
        raise ValueError("invalid domain or candidate budget")
    if options is None:
        options = {}
    if not isinstance(options, Mapping) or set(options) - _OPTIONS.get(domain, set()):
        raise ValueError("unknown domain option")
    names = problem.variable_names
    if len(names) > 12 or len(problem.train_y) > 256:
        raise ValueError("domain input limit exceeded")
    if domain in ("piecewise", "rational", "modular", "bitvector") and len(names) != 1:
        return None
    try:
        data = [(_row(names, x), _fraction(y)) for x, y in zip(problem.train_x, problem.train_y)]
        return _fit(data, names, domain, min(budget, 4096), options)
    except (_Unsupported, ArithmeticError):
        return None


def _fit(data, names, domain, budget, options):
    work = 0

    def charge(count=1):
        nonlocal work
        if work + count > budget:
            raise _Unsupported("candidate budget exhausted")
        work += count

    def candidate(formula, **parameters):
        if any(_compute(domain, parameters, x) != y for x, y in data):
            return None
        encoded = json.dumps(dict(names=names, **parameters), sort_keys=True, allow_nan=False)
        return DomainModel(domain, formula, work, encoded)

    v = names[0]
    if domain == "rational":
        # Fix the leading denominator coefficient at one. Reject a cancelled pole.
        charge()
        result = _unique(((1, x, -y, x*y) for (x,), y in data), 3)
        if result is None:
            return None
        a, b, c = result
        if a == b*c:
            return None
        return candidate(f"({a} + ({b})*{v}) / ({c} + {v})",
                         coefficients=[str(a), str(b), str(c), "1"])

    if domain == "piecewise":
        ordered = sorted(data)
        for i in range(2, len(data) - 1):
            if ordered[i-1][0] == ordered[i][0]:
                continue
            charge()
            left = _linear(ordered[:i], ((), (0,)))
            right = _linear(ordered[i:], ((), (0,)))
            if left and right and left != right:
                cut = ordered[i][0][0]
                formula = (f"{_text(left, ('1', v))} if {v} < {cut} else "
                           f"{_text(right, ('1', v))}")
                return candidate(formula, cut=str(cut), left=list(map(str, left)),
                                 right=list(map(str, right)))
        return None

    if domain in ("modular", "bitvector"):
        if any(x.denominator != 1 or y.denominator != 1 for (x,), y in data):
            return None
        if domain == "modular":
            charge()
            modulus = _option(options, "modulus", 17, 2, 2**32)
            solution = _residue(data, modulus)
            if solution is None:
                return None
            a, b = solution
            return candidate(f"({a}*{v} + {b}) % {modulus}", a=a, b=b, modulus=modulus)
        bits = _option(options, "bits", 8, 1, 32)
        if any(not (0 <= x < (1 << bits) and 0 <= y < (1 << bits)) for (x,), y in data):
            return None
        fits = []
        for k in range(bits):
            charge()
            (x0,), y0 = data[0]
            mask = int(y0) ^ _rotate(int(x0), k, bits)
            if all(_rotate(int(x), k, bits) ^ mask == y for (x,), y in data):
                fits.append((k, mask))
        if len(fits) != 1:
            return None
        k, mask = fits[0]
        return candidate(f"rotl{bits}({v}, {k}) ^ {mask}", bits=bits, shift=k, mask=mask)

    if domain == "inequality":
        if {y for _, y in data} != {0, 1}:
            return None
        for size in (1, 2, 3):
            for axes in combinations(range(len(names)), size):
                for signs in product((1, -1), repeat=size):
                    charge()
                    normal = [0] * len(names)
                    for i, sign in zip(axes, signs):
                        normal[i] = sign
                    cut = max(_dot(normal, x) for x, y in data if y)
                    if all(_dot(normal, x) > cut for x, y in data if not y):
                        return candidate(f"{_text(normal, names)} <= {cut}",
                                         normal=normal, threshold=str(cut))
        return None

    linear = ((),) + tuple((i,) for i in range(len(names)))
    quadratic = linear + tuple(combinations_with_replacement(range(len(names)), 2))
    if domain == "tensor":
        terms = _tensor_terms(names, options)
        limit = _option(options, "max_terms", 3, 1, 4)
        bases = (basis for k in range(1, limit + 1) for basis in combinations(terms, k))
    elif domain == "recurrence":
        bases = (linear,)
    elif domain == "ode":
        bases = (linear, quadratic)
    else:
        feasible = options.get("feasible")
        sense = options.get("sense", "min")
        if (sense not in ("min", "max") or not isinstance(feasible, (tuple, list))
                or not 1 <= len(feasible) <= 2048):
            raise ValueError("optimization requires a finite feasible set and min/max sense")
        bases = (quadratic,)

    for basis in bases:
        charge()
        if len(basis) > min(len(data), 45):
            continue
        coefficients = _linear(data, basis)
        if coefficients is None:
            continue
        labels = ["*".join(names[i] for i in term) or "1" for term in basis]
        params = dict(terms=basis, weights=list(map(str, coefficients)))
        if domain == "optimization":
            charge(len(feasible))
            values = [(_compute(domain, params, z), z)
                      for z in (_row(names, row) for row in feasible)]
            optimum, z = (min if sense == "min" else max)(values)
            params.update(sense=sense, optimum=dict(zip(names, map(_number, z))),
                          best_value=str(optimum), feasible_count=len(values))
        return candidate(_text(coefficients, labels), **params)
    return None
