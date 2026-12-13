"""Bounded integer synthesis via prime valuations, checked in the original domain."""

from dataclasses import dataclass
from math import gcd, isqrt, lcm, prod
from typing import Mapping


class _Unsupported(ValueError):
    pass


@dataclass
class _Meter:
    limit: int
    used: int = 0

    def charge(self):
        if self.used >= self.limit:
            raise _Unsupported("arithmetic work exhausted")
        self.used += 1


def _limits(problem, options):
    if options is None:
        options = {}
    if not isinstance(options, Mapping) or set(options) - {"max_bits", "max_exponent", "signed_divisors"}:
        raise ValueError("unknown arithmetic option")
    signed = options.get("signed_divisors", False)
    if type(signed) is not bool:
        raise ValueError("signed_divisors must be boolean")
    bits, degree = options.get("max_bits", 53), options.get("max_exponent", 52)
    if type(bits) is not int or not 1 <= bits <= 53 or type(degree) is not int or not 0 <= degree <= 52:
        raise ValueError("expected max_bits in 1..53 and max_exponent in 0..52")
    if len(problem.train_y) > 256 or len(problem.variable_names) > 12:
        raise ValueError("arithmetic input limit exceeded")
    if problem.metadata.get("missing"):
        raise _Unsupported("complete observations required")
    return bits, degree, signed


def _integer(value, bits, signed=False):
    if (type(value) not in (int, float) or not abs(value) < 1 << bits or int(value) != value
            or (not signed and value < 1)):
        raise _Unsupported("expected a bounded integer in the selected domain")
    return int(value)


def _factor(n, meter):
    powers = {}
    d = 2
    while d*d <= n:
        meter.charge()
        if n % d:
            d = d + 2 if d > 2 else 3
        else:
            powers[d] = powers.get(d, 0) + 1
            n //= d
    if n > 1:
        powers[n] = powers.get(n, 0) + 1
    return powers


def _product(xs, powers, coefficient, bits):
    result = coefficient
    for x, e in zip(xs, powers):
        for _ in range(e):
            result = _integer(result * x, bits)
    return result


@dataclass(frozen=True)
class _Arithmetic:
    names: tuple
    kind: str
    bits: int
    work_used: int
    coefficient: int = 1
    exponents: tuple = ()
    signed_divisors: bool = False
    family = "prime_exponents"

    @property
    def parameters(self):
        data = dict(names=list(self.names), kind=self.kind)
        if self.signed_divisors:
            data["signed_divisors"] = True
        if self.kind == "monomial":
            data.update(coefficient=self.coefficient, exponents=list(self.exponents))
        return data

    @property
    def formula(self):
        if self.kind != "monomial":
            return f"{self.kind}({', '.join(self.names)})"
        terms = [f"{n}**{e}" for n, e in zip(self.names, self.exponents) if e]
        return " * ".join([str(self.coefficient), *terms])

    def predict(self, row):
        if not isinstance(row, Mapping) or set(row) != set(self.names):
            raise ValueError("input names do not match model")
        xs = tuple(_integer(row[n], self.bits, self.signed_divisors) for n in self.names)
        if self.kind == "monomial":
            return _product(xs, self.exponents, self.coefficient, self.bits)
        if self.kind in ("gcd", "lcm"):
            return _integer((gcd if self.kind == "gcd" else lcm)(*xs), self.bits, self.signed_divisors)
        powers = _factor(xs[0], _Meter(4096))
        return prod(p for p, e in powers.items() if self.kind == "radical" or e % 2)


def _signed_rows(problem, bits, meter):
    """Zero has no finite prime decomposition. Keep signed inputs in integer space."""
    names = problem.variable_names
    if len(names) < 2:
        raise _Unsupported("at least two arguments required")
    rows = []
    for row, y in zip(problem.train_x, problem.train_y):
        meter.charge()
        xs = tuple(abs(_integer(row[n], bits, True)) for n in names)
        rows.append((xs, _integer(y, bits, True)))
    if len({y for _, y in rows}) < 2 or any(
            all(xs[i] == y for xs, y in rows) for i in range(len(names))):
        raise _Unsupported("ambiguous constant or coordinate projection")
    return rows


def _euclidean(xs, kind):
    """Independent replay, including gcd(0,0)=0 and lcm(0,x)=0."""
    if kind == "lcm" and 0 in xs:
        return 0
    result = xs[0]
    for x in xs[1:]:
        a, b = result, x
        while b:
            a, b = b, a % b
        result = a if kind == "gcd" else (result // a) * x
    return result


def _verify(problem, params, bits, degree, signed, meter):
    """Check divisibility directly, without factoring or using the fitted predictor."""
    names, kind = problem.variable_names, params["kind"]
    if params["names"] != list(names):
        return False
    if signed:
        if (set(params) != {"names", "kind", "signed_divisors"}
                or params["signed_divisors"] is not True or kind not in ("gcd", "lcm")):
            return False
        return all(_euclidean(xs, kind) == y for xs, y in _signed_rows(problem, bits, meter))
    if kind == "monomial":
        if set(params) != {"names", "kind", "coefficient", "exponents"}:
            return False
        powers = params["exponents"]
        c = params["coefficient"]
        if (type(c) is not int or not 1 <= c < 1 << bits or type(powers) is not list
                or len(powers) != len(names)
                or any(type(e) is not int or not 0 <= e <= degree for e in powers)):
            return False
    else:
        kinds = ("gcd", "lcm") if len(names) > 1 else ("radical", "squarefree_part")
        if set(params) != {"names", "kind"} or kind not in kinds:
            return False
    for row, label in zip(problem.train_x, problem.train_y):
        meter.charge()
        xs = [_integer(row[n], bits) for n in names]
        y = _integer(label, bits)
        if kind == "monomial":
            for x, e in zip(xs, powers):
                for _ in range(e):
                    y, rem = divmod(y, x)
                    if rem:
                        return False
            if y != c:
                return False
        elif kind in ("gcd", "lcm"):
            if (gcd if kind == "gcd" else lcm)(*xs) != y:
                return False
        else:
            x = xs[0]
            if x % y:
                return False
            for d in range(2, isqrt(y) + 1):
                meter.charge()
                if y % (d*d) == 0:
                    return False
            if kind == "squarefree_part":
                if isqrt(x//y)**2 != x//y:
                    return False
            elif pow(y, bits, x) != 0:  # every prime dividing x divides y
                return False
    return True


def verify_arithmetic(problem, parameters, *, options=None) -> bool:
    """Verify a JSON parameter record against all original integer observations."""
    try:
        return _verify(problem, parameters, *_limits(problem, options), _Meter(4096))
    except (ValueError, KeyError, TypeError):
        return False


def _equations(rows, meter):
    # v_p(y) = v_p(c) + sum(e_i * v_p(x_i)). Differencing removes
    # the unknown intercept for each prime, including unseen primes.
    first = rows[0]
    for row in rows[1:]:
        for p in sorted(set().union(*first, *row)):
            meter.charge()
            yield tuple(a.get(p, 0) - b.get(p, 0) for a, b in zip(row, first))


def _maps(rows, names, meter):
    if len(names) == 1:
        maps = {"radical": lambda v: int(v[0] > 0), "squarefree_part": lambda v: v[0] % 2}
    else:
        maps = {"gcd": min, "lcm": max}
    for kind, transform in maps.items():
        meter.charge()
        for row in rows:
            meter.charge()
            if any(transform([a.get(p, 0) for a in row[:-1]]) != row[-1].get(p, 0)
                   for p in sorted(set().union(*row))):
                break
        else:
            yield kind


def fit_arithmetic(problem, *, budget: int, options=None):
    """Charge factorizations, trial divisions, equations, maps and row checks.

    A fit spends at most min(budget, 4096) units. A new unary prediction
    separately permits 4096 trial divisions. Incomplete factors never pass.
    signed_divisors restricts fitting to gcd and lcm, including zero inputs.
    """
    from .domains import _unique

    if type(budget) is not int or budget < 1:
        raise ValueError("expected a positive work budget")
    meter = _Meter(min(4096, budget))
    names = problem.variable_names
    try:
        bits, degree, signed = _limits(problem, options)
        if signed:
            rows = _signed_rows(problem, bits, meter)
            matches = []
            for kind, fn in (("gcd", gcd), ("lcm", lcm)):
                meter.charge()
                if all(fn(*xs) == y for xs, y in rows):
                    matches.append(kind)
            if len(matches) != 1:
                return None
            params = dict(names=list(names), kind=matches[0], signed_divisors=True)
            if _verify(problem, params, bits, degree, signed, meter):
                return _Arithmetic(names, matches[0], bits, meter.used, signed_divisors=True)
            return None
        data = sorted(tuple(_integer(r[n], bits) for n in names) + (_integer(y, bits),)
                      for r, y in zip(problem.train_x, problem.train_y))
        cache, rows = {}, []
        for record in data:
            for n in record:
                if n not in cache:
                    meter.charge()
                    cache[n] = _factor(n, meter)
            rows.append(tuple(cache[n] for n in record))

        meter.charge()
        solution = _unique(_equations(rows, meter), len(names))
        kind, coefficient, powers = None, 1, ()
        if solution and all(e.denominator == 1 and 0 <= e <= degree for e in solution):
            powers = tuple(map(int, solution))
            coefficient, remainder = divmod(data[0][-1], _product(data[0][:-1], powers, 1, bits))
            if coefficient and not remainder:
                kind = "monomial"
        if not kind:
            if len({r[-1] for r in data}) < 2 or any(
                    all(r[i] == r[-1] for r in data) for i in range(len(names))):
                return None
            matches = list(_maps(rows, names, meter))
            if len(matches) != 1:
                return None
            kind = matches[0]
        model = _Arithmetic(names, kind, bits, meter.used, coefficient, powers)
        if _verify(problem, model.parameters, bits, degree, signed, meter):
            return _Arithmetic(names, kind, bits, meter.used, coefficient, powers)
    except (_Unsupported, ArithmeticError):
        return None
    return None
