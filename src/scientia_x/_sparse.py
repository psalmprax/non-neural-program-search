"""Exact Ben-Or–Tiwari interpolation for sparse integer polynomials.

At point (2**k, 3**k, ...), each monomial contributes c * root**k,
where the prime factorization of root encodes its exponents. The resulting
sequence obeys a linear recurrence with one distinct positive root per term.
"""

from __future__ import annotations

from fractions import Fraction
from functools import reduce
from itertools import count
from math import isqrt
from typing import Sequence

from .proposers import Expression


def prime_bases(width: int) -> tuple[int, ...]:
    if width < 1:
        raise ValueError('at least one variable required')
    primes = []
    for n in count(2):
        if all(n % p for p in primes if p <= isqrt(n)):
            primes.append(n)
            if len(primes) == width:
                return tuple(primes)


def _solve(rows: list[list[int]]) -> list[int] | None:
    """Solve a square augmented system. Require a unique integral answer."""
    matrix = [list(map(Fraction, row)) for row in rows]
    n = len(matrix)
    for i in range(n):
        pivot = next((j for j in range(i, n) if matrix[j][i]), None)
        if pivot is None:
            return None
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        row = matrix[i]
        for j in range(i + 1, n):
            if matrix[j][i]:
                factor = matrix[j][i] / row[i]
                for k in range(i, n + 1):
                    matrix[j][k] -= factor * row[k]
    result = [0] * n
    for i in reversed(range(n)):
        row = matrix[i]
        x = (row[-1] - sum(row[j] * result[j] for j in range(i + 1, n))) / row[i]
        if x.denominator != 1:
            return None
        result[i] = x.numerator
    return result


def _divide(poly: list[int], x: int) -> tuple[list[int], int]:
    """Synthetic division by t - x, highest coefficient first."""
    quotient = []
    carry = poly[0]
    for coefficient in poly[1:]:
        quotient.append(carry)
        carry = carry * x + coefficient
    return quotient, carry


def _above_roots(poly: list[int], x: int) -> bool:
    # All coefficients of P(t+x) are nonnegative exactly when x is at
    # or above the largest root of a monic polynomial with all real roots.
    while len(poly) > 1:
        poly, remainder = _divide(poly, x)
        if remainder < 0:
            return False
    return True


def _roots(poly: list[int], bound: int) -> list[int] | None:
    """Isolate positive integer roots without scanning the monomial space."""
    roots = []
    while len(poly) > 1:
        lo, hi = 1, min(bound, -poly[1])  # sum of remaining positive roots
        if hi < lo:
            return None
        while lo < hi:
            mid = (lo + hi) // 2
            if _above_roots(poly, mid):
                hi = mid
            else:
                lo = mid + 1
        poly, remainder = _divide(poly, lo)
        if remainder:
            return None
        roots.append(lo)
        bound = lo - 1
    return roots


def recover(samples: Sequence[int], bases: tuple[int, ...], names: tuple[str, ...],
            max_degree: int) -> Expression | None:
    """Try exactly s terms from 2s consecutive moments. Caller checks all evidence."""
    if not any(samples):
        return ("const", 0)
    s = len(samples) // 2
    # H = V diag(coefficients) V^T, nonsingular for s distinct active terms.
    recurrence = _solve([list(samples[i:i + s]) + [-samples[i + s]] for i in range(s)])
    if recurrence is None:
        return None
    roots = _roots([1, *reversed(recurrence)], bases[-1] ** max_degree)
    if roots is None:
        return None
    coefficients = _solve([[r**i for r in roots] + [samples[i]] for i in range(s)])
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
