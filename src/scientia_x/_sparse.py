"""Exact Ben-Or–Tiwari interpolation for sparse integer polynomials.

At point (2**k, 3**k, ...), each monomial contributes c * root**k,
where the prime factorization of root encodes its exponents. The resulting
sequence obeys a linear recurrence with one distinct positive root per term.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import reduce
from itertools import count
from math import isqrt
from typing import Sequence

from .proposers import Expression


class SparseLimitExceeded(ArithmeticError):
    """The next probe or a retained arithmetic value would exceed a limit."""


@dataclass(frozen=True)
class SparseLimits:
    max_bits: int | None = None
    max_coordinate: int | None = None

    def __post_init__(self):
        for value in (self.max_bits, self.max_coordinate):
            if value is not None and (type(value) is not int or value < 1):
                raise ValueError("sparse bit and coordinate limits must be positive integers")

    def check(self, value):
        # Both integers and Fractions expose numerator and denominator. Bound
        # each normalized result before using it in any more arithmetic.
        if self.max_bits is not None and (
            value.numerator.bit_length() > self.max_bits
            or value.denominator.bit_length() > self.max_bits
        ):
            raise SparseLimitExceeded
        return value

    def advance(self, point, bases):
        """Check the next coordinate against both caps before multiplying."""
        for x, p in zip(point, bases):
            if self.max_coordinate is not None and x > self.max_coordinate // p:
                raise SparseLimitExceeded
            if self.max_bits is not None and x.bit_length() + p.bit_length() > self.max_bits:
                if x > ((1 << self.max_bits) - 1) // p:
                    raise SparseLimitExceeded
        return tuple(x * p for x, p in zip(point, bases))

    def power(self, base: int, exponent: int) -> int:
        if self.max_bits is not None and (base.bit_length() - 1) * exponent >= self.max_bits:
            raise SparseLimitExceeded
        return self.check(base**exponent)

    def predict(self, poly, point):
        result = Fraction()
        for powers, coefficient in poly.items():
            term = self.check(coefficient)
            for x, exponent in zip(point, powers):
                if exponent:
                    term = self.check(term * self.power(x, exponent))
            result = self.check(result + term)
        return result


def prime_bases(width: int) -> tuple[int, ...]:
    if width < 1:
        raise ValueError('at least one variable required')
    primes = []
    for n in count(2):
        if all(n % p for p in primes if p <= isqrt(n)):
            primes.append(n)
            if len(primes) == width:
                return tuple(primes)


def _solve(rows: list[list[int]], limits: SparseLimits) -> list[int] | None:
    """Solve a square augmented system. Require a unique integral answer."""
    check = limits.check
    matrix = [[Fraction(check(value)) for value in row] for row in rows]
    n = len(matrix)
    for i in range(n):
        pivot = next((j for j in range(i, n) if matrix[j][i]), None)
        if pivot is None:
            return None
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        row = matrix[i]
        for j in range(i + 1, n):
            if matrix[j][i]:
                factor = check(matrix[j][i] / row[i])
                for k in range(i, n + 1):
                    matrix[j][k] = check(matrix[j][k] - check(factor * row[k]))
    result = [0] * n
    for i in reversed(range(n)):
        row = matrix[i]
        remainder = row[-1]
        for j in range(i + 1, n):
            remainder = check(remainder - check(row[j] * result[j]))
        x = check(remainder / row[i])
        if x.denominator != 1:
            return None
        result[i] = x.numerator
    return result


def _divide(poly: list[int], x: int, limits: SparseLimits) -> tuple[list[int], int]:
    """Synthetic division by t - x, highest coefficient first."""
    quotient = []
    carry = poly[0]
    for coefficient in poly[1:]:
        quotient.append(carry)
        carry = limits.check(limits.check(carry * x) + coefficient)
    return quotient, carry


def _above_roots(poly: list[int], x: int, limits: SparseLimits) -> bool:
    # All coefficients of P(t+x) are nonnegative exactly when x is at
    # or above the largest root of a monic polynomial with all real roots.
    while len(poly) > 1:
        poly, remainder = _divide(poly, x, limits)
        if remainder < 0:
            return False
    return True


def _roots(poly: list[int], bound: int, limits: SparseLimits) -> list[int] | None:
    """Isolate positive integer roots without scanning the monomial space."""
    roots = []
    while len(poly) > 1:
        lo, hi = 1, min(bound, -poly[1])  # sum of remaining positive roots
        if hi < lo:
            return None
        while lo < hi:
            mid = lo + (hi - lo) // 2
            if _above_roots(poly, mid, limits):
                hi = mid
            else:
                lo = mid + 1
        poly, remainder = _divide(poly, lo, limits)
        if remainder:
            return None
        roots.append(lo)
        bound = lo - 1
    return roots


def recover(samples: Sequence[int], bases: tuple[int, ...], names: tuple[str, ...],
            max_degree: int, *, limits: SparseLimits = SparseLimits()) -> Expression | None:
    """Try exactly s terms from 2s consecutive moments. Caller checks all evidence."""
    if not any(samples):
        return ("const", 0)
    s = len(samples) // 2
    # H = V diag(coefficients) V^T, nonsingular for s distinct active terms.
    recurrence = _solve([list(samples[i:i + s]) + [-samples[i + s]] for i in range(s)], limits)
    if recurrence is None:
        return None
    # The sum of positive roots also bounds each root. Use it alone if the
    # optional degree bound would itself require an oversized power.
    bound = -recurrence[-1]
    if limits.max_bits is None or bases[-1].bit_length() * max_degree <= limits.max_bits:
        bound = min(bound, bases[-1] ** max_degree)
    roots = _roots([1, *reversed(recurrence)], bound, limits)
    if roots is None:
        return None
    coefficients = _solve([[limits.power(r, i) for r in roots] + [samples[i]]
                           for i in range(s)], limits)
    if coefficients is None:
        return None
    terms = []
    for root, coefficient in zip(roots, coefficients):
        factors = []
        for name, prime in zip(names, bases):
            while root % prime == 0:
                root //= prime
                factors.append(("var", name))
                if len(factors) > max_degree:
                    return None
        if root != 1:
            return None
        if coefficient != 1 or not factors:
            factors.insert(0, ("const", coefficient))
        terms.append(reduce(lambda a, b: ("mul", a, b), factors))
    return reduce(lambda a, b: ("add", a, b), terms)
