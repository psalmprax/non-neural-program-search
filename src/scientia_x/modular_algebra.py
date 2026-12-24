"""Opt-in multi-prime F_p polynomial equivalence screening and exact CRT linear algebra.

Provides zero-false-negative modular non-equivalence proofs for SCIENTIA-X ASTs
(avoiding exponential polynomial expansion on non-equivalent factored trees) and
exact multi-prime CRT + Wang rational reconstruction linear solvers with
unconditional exact rational certificate verification.

A modular witness ``L(a) != R(a) (mod p)`` (with nonzero denominators mod p) is a
deterministic mathematical proof of non-equivalence over Q. Modular agreement is
explicitly labeled ``CANDIDATE_EQUIVALENT`` unless escalated to the exact
rational verifier ``verify_polynomial_equivalence``.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import gcd, isqrt
from typing import Any, Mapping, Sequence

from .verification import PolynomialCheck, verify_polynomial_equivalence

PRIMES_31BIT: tuple[int, ...] = (
    2147483647, 2147483629, 2147483587, 2147483579,
    2147483563, 2147483549, 2147483543, 2147483497,
    2147483489, 2147483477, 2147483423, 2147483399,
)


class _ModEvalError(Exception):
    pass


@lru_cache(maxsize=128)
def _is_prime(p: int) -> bool:
    return all(p % divisor for divisor in range(3, isqrt(p) + 1, 2))


def _validated_primes(values: Sequence[int]) -> tuple[int, ...]:
    """Validate the entire input before letting any point produce a verdict."""
    primes = tuple(values)
    if not primes or any(type(p) is not int or not 3 <= p <= 2**31 - 1
                         or p % 2 == 0 or not _is_prime(p) for p in primes):
        raise ValueError("expected one or more odd primes in the 31-bit range")
    if len(set(primes)) != len(primes):
        raise ValueError("duplicate primes")
    return primes


def _eval_ast_mod(expr: Any, env: Mapping[str, int], p: int) -> int:
    if not isinstance(expr, (tuple, list)) or not expr:
        raise _ModEvalError("malformed expression")
    kind = expr[0]
    if kind == "var":
        if len(expr) != 2 or not isinstance(expr[1], str) or expr[1] not in env:
            raise _ModEvalError("unknown or malformed variable")
        return env[expr[1]] % p
    if kind == "const":
        if len(expr) != 2 or isinstance(expr[1], bool) or not isinstance(expr[1], int):
            raise _ModEvalError("malformed constant")
        return expr[1] % p
    if len(expr) != 3 or kind not in ("add", "sub", "mul", "div"):
        raise _ModEvalError(f"unsupported op {kind!r}")
    lv = _eval_ast_mod(expr[1], env, p)
    rv = _eval_ast_mod(expr[2], env, p)
    if kind == "add":
        return (lv + rv) % p
    if kind == "sub":
        return (lv - rv) % p
    if kind == "mul":
        return (lv * rv) % p
    if rv == 0:
        raise _ModEvalError("zero denominator modulo p")
    return (lv * pow(rv, p - 2, p)) % p


def _det_points(n_vars: int, n_points: int, p: int) -> list[tuple[int, ...]]:
    """Deterministic splitmix-style evaluation points in F_p^n_vars."""
    state = (0x9E3779B97F4A7C15 ^ (p * 0xBF58476D1CE4E5B9)) & 0xFFFFFFFFFFFFFFFF
    pts: list[tuple[int, ...]] = []
    for _ in range(n_points):
        coords: list[int] = []
        for _v in range(n_vars):
            state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
            z = state
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
            z = z ^ (z >> 31)
            coords.append(int(z % (p - 2)) + 1)
        pts.append(tuple(coords))
    return pts


@dataclass(frozen=True)
class ModularEquivalenceScreen:
    """Result of fast multi-prime F_p screening for two polynomial ASTs."""

    status: str  # "DEFINITELY_NOT_EQUIVALENT" | "CANDIDATE_EQUIVALENT" | "UNRESOLVED"
    witness_prime: int | None
    witness_point: tuple[int, ...] | None
    left_mod: int | None
    right_mod: int | None
    primes_checked: int
    points_checked: int
    exact_check: PolynomialCheck | None = None


def modular_equivalence_screen(
    left_expression: Any,
    right_expression: Any,
    *,
    variables: Sequence[str],
    primes: Sequence[int] = PRIMES_31BIT[:3],
    points_per_prime: int = 4,
    escalate_exact: bool = False,
) -> ModularEquivalenceScreen:
    """Screen two polynomial ASTs over F_p with zero false negatives on non-equivalence.

    If any prime ``p`` and point ``a`` produces ``L(a) != R(a) (mod p)`` (with valid
    denominators), returns ``DEFINITELY_NOT_EQUIVALENT`` immediately without expanding
    multinomials. Otherwise returns ``CANDIDATE_EQUIVALENT`` (or invokes
    ``verify_polynomial_equivalence`` when ``escalate_exact=True``).
    """
    primes = _validated_primes(primes)
    if type(points_per_prime) is not int or points_per_prime < 1:
        raise ValueError("expected a positive point count")
    var_names = tuple(variables)
    if len(set(var_names)) != len(var_names):
        raise ValueError("duplicate variable names")
    primes_used = 0
    total_pts = 0
    for p in primes:
        pts = _det_points(len(var_names), points_per_prime, p)
        prime_ok = False
        for pt in pts:
            env = dict(zip(var_names, pt))
            try:
                lv = _eval_ast_mod(left_expression, env, p)
                rv = _eval_ast_mod(right_expression, env, p)
            except _ModEvalError:
                continue
            prime_ok = True
            total_pts += 1
            if lv != rv:
                return ModularEquivalenceScreen(
                    status="DEFINITELY_NOT_EQUIVALENT",
                    witness_prime=p,
                    witness_point=pt,
                    left_mod=lv,
                    right_mod=rv,
                    primes_checked=primes_used + 1,
                    points_checked=total_pts,
                    exact_check=None,
                )
        if prime_ok:
            primes_used += 1

    if total_pts == 0:
        return ModularEquivalenceScreen(
            status="UNRESOLVED",
            witness_prime=None,
            witness_point=None,
            left_mod=None,
            right_mod=None,
            primes_checked=0,
            points_checked=0,
            exact_check=None,
        )

    exact = (
        verify_polynomial_equivalence(left_expression, right_expression, variables=var_names)
        if escalate_exact
        else None
    )
    status = "CANDIDATE_EQUIVALENT"
    if exact is not None:
        if exact.status == "NOT_EQUIVALENT":
            status = "DEFINITELY_NOT_EQUIVALENT"
        elif exact.status == "UNRESOLVED":
            status = "UNRESOLVED"
    return ModularEquivalenceScreen(
        status=status,
        witness_prime=None,
        witness_point=None,
        left_mod=None,
        right_mod=None,
        primes_checked=primes_used,
        points_checked=total_pts,
        exact_check=exact,
    )


def _crt(residues: Sequence[int], moduli: Sequence[int]) -> tuple[int, int]:
    x = residues[0] % moduli[0]
    m = moduli[0]
    for r_i, m_i in zip(residues[1:], moduli[1:]):
        t = ((r_i - x) % m_i) * pow(m % m_i, -1, m_i) % m_i
        x += m * t
        m *= m_i
    return x, m


def _wang_reconstruct(a: int, m: int) -> Fraction | None:
    a_mod = a % m
    if a_mod == 0:
        return Fraction(0)
    bound = isqrt((m - 1) // 2)
    r0, r1 = m, a_mod
    t0, t1 = 0, 1
    while r1 > bound:
        q = r0 // r1
        r0, r1 = r1, r0 - q * r1
        t0, t1 = t1, t0 - q * t1
    if t1 < 0:
        r1, t1 = -r1, -t1
    if t1 == 0 or t1 > bound or abs(r1) > bound or gcd(abs(r1), t1) != 1:
        return None
    if (r1 - a_mod * t1) % m != 0:
        return None
    return Fraction(r1, t1)


def _mod_rref(mat: Sequence[Sequence[int]], p: int) -> tuple[list[list[int]], tuple[int, ...]]:
    m, n = len(mat), len(mat[0])
    a = [[v % p for v in row] for row in mat]
    pivs: list[int] = []
    r = 0
    for c in range(n):
        if r >= m:
            break
        piv = next((i for i in range(r, m) if a[i][c] != 0), -1)
        if piv < 0:
            continue
        if piv != r:
            a[r], a[piv] = a[piv], a[r]
        inv = pow(a[r][c], p - 2, p)
        row_r = a[r]
        for j in range(c, n):
            row_r[j] = (row_r[j] * inv) % p
        for i in range(m):
            if i != r and a[i][c]:
                fac = a[i][c]
                row_i = a[i]
                for j in range(c, n):
                    row_i[j] = (row_i[j] - fac * row_r[j]) % p
        pivs.append(c)
        r += 1
    return a, tuple(pivs)


def exact_modular_linear_solve(
    matrix: Sequence[Sequence[int | Fraction]],
    rhs: Sequence[int | Fraction],
    *,
    primes: Sequence[int] = PRIMES_31BIT,
) -> tuple[tuple[Fraction, ...] | None, tuple[int, ...]]:
    """Solve ``A x = b`` over Q via multi-prime F_p RREF + CRT + exact verification."""
    primes = _validated_primes(primes)
    m = len(matrix)
    if not m or len(rhs) != m:
        raise ValueError("expected exactly one right-hand side per nonempty matrix row")
    n = len(matrix[0])
    if not n or any(len(row) != n for row in matrix):
        raise ValueError("expected a nonempty rectangular matrix")
    a_q = [[Fraction(v) for v in row] for row in matrix]
    b_q = [Fraction(v) for v in rhs]
    aug: list[list[int]] = []
    for i in range(m):
        denom = b_q[i].denominator
        for q in a_q[i]:
            denom = abs(denom // gcd(denom, q.denominator) * q.denominator)
        aug.append([int(q * denom) for q in a_q[i]] + [int(b_q[i] * denom)])

    best_rank = -1
    best_pivs: tuple[int, ...] = ()
    sol_res: list[list[int]] = [[] for _ in range(n)]
    used: list[int] = []

    for p in primes:
        rref, pivs = _mod_rref(aug, p)
        if pivs and pivs[-1] == n:
            continue
        if len(pivs) > best_rank:
            best_rank = len(pivs)
            best_pivs = pivs
            sol_res = [[] for _ in range(n)]
            used = []
        elif pivs != best_pivs:
            continue
        x_p = [0] * n
        for ri, ci in enumerate(pivs):
            x_p[ci] = rref[ri][n]
        for j in range(n):
            sol_res[j].append(x_p[j])
        used.append(p)
        cand: list[Fraction] = []
        ok = True
        for j in range(n):
            x_c, m_c = _crt(sol_res[j], used)
            qj = _wang_reconstruct(x_c, m_c)
            if qj is None:
                ok = False
                break
            cand.append(qj)
        if ok and all(sum(a_q[i][j] * cand[j] for j in range(n)) == b_q[i] for i in range(m)):
            return tuple(cand), tuple(used)
    return None, tuple(used)
