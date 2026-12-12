"""Exact, bounded polynomial discovery with active queries and transferable operations."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import chain, combinations_with_replacement, permutations, product
from math import prod
from typing import Callable, Mapping, Sequence

from .proposers import (
    DEFAULT_CONSTANTS, DiscoveryProblem, Expression, _leaf_nodes, expression_complexity,
)
from .verification import (
    Polynomial, PolynomialCheck, _add, _compile_expression, _scale, verify_polynomial_equivalence,
)

Point = tuple[int, ...]


@dataclass(frozen=True)
class Observation:
    kind: str
    point: Point
    value: Fraction
    eliminated: int


@dataclass(frozen=True)
class DiscoveryResult:
    status: str
    program: Expression | None
    proof: PolynomialCheck | None
    observations: tuple[Observation, ...]
    remaining: int
    attempts: int
    equivalent_pruned: int
    truncated: bool


def _integer(value: float) -> int:
    # DiscoveryProblem stores its examples as floats. Reject lossy integer ranges.
    if (type(value) not in (int, float) or abs(value) >= 2**53
            or not float(value).is_integer()):
        raise ValueError("expected an exactly representable integer below 2**53 in magnitude")
    return int(value)


def _predict(poly: Polynomial, point: Point) -> Fraction:
    return sum((c * prod(x**e for x, e in zip(point, powers))
                for powers, c in poly.items()), Fraction())


def _witness(difference: Polynomial) -> Point:
    """Specialize one variable at a time, keeping a nonzero polynomial.

    At least one coefficient in the remaining variables is a nonzero univariate
    polynomial of degree <= d. It cannot vanish at all d + 1 integers.
    """
    point = []
    while next(iter(difference)):
        degree = max(p[0] for p in difference)
        for x in range(degree + 1):
            reduced: Polynomial = {}
            for powers, coeff in difference.items():
                rest = powers[1:]
                reduced[rest] = reduced.get(rest, Fraction()) + coeff * x**powers[0]
            reduced = {p: c for p, c in reduced.items() if c}
            if reduced:
                point.append(x)
                difference = reduced
                break
    return tuple(point)


def _rename(expr: Expression, mapping: Mapping[str, str]) -> Expression:
    if expr[0] == "var":
        return ("var", mapping[expr[1]])
    if expr[0] == "const":
        return expr
    return (expr[0], _rename(expr[1], mapping), _rename(expr[2], mapping))


def _variables(expr: Expression) -> set[str]:
    if expr[0] == "var":
        return {expr[1]}
    if expr[0] == "const":
        return set()
    return _variables(expr[1]) | _variables(expr[2])


def _combine(layers, size):
    for left in range(1, size, 2):
        right = size - 1 - left
        a, b = layers[left], layers[right]
        if left <= right:
            pairs = combinations_with_replacement(a, 2) if left == right else product(a, b)
            for x, y in pairs:
                yield ("add", x, y)
                yield ("mul", x, y)
        for x, y in product(a, b):
            yield ("sub", x, y)


class PolynomialDiscovery:
    """Share one instance across tasks to reuse proved formulas as atomic operations.

    Search uses integer examples and +, -, * with constants -1, 0, 1. Returned
    programs are fully expanded. Only reference proofs can extend the library.
    """

    def __init__(self):
        self._operations: dict[Expression, tuple[str, ...]] = {}

    @property
    def operations(self) -> tuple[Expression, ...]:
        return tuple(self._operations)

    def _learn(self, program: Expression) -> None:
        names = sorted(_variables(program))
        # Bound expansion even across many generations of composed operations.
        if names and 3 <= expression_complexity(program) <= 63:
            params = tuple(f"arg{i}" for i in range(len(names)))
            template = _rename(program, dict(zip(names, params)))
            self._operations[template] = params

    def _instances(self, names):
        for template, params in self._operations.items():
            for binding in permutations(names, len(params)):
                yield _rename(template, dict(zip(params, binding)))

    def solve(
        self, problem: DiscoveryProblem, *, reference: Expression | None = None,
        oracle: Callable[[dict[str, int]], int] | None = None,
        experiments: Sequence[Mapping[str, int]] | None = None,
        max_nodes: int = 5, budget: int = 4096, max_queries: int = 8,
        max_counterexamples: int = 8,
    ) -> DiscoveryResult:
        """Query only discriminating points, then refine by exact counterexamples.

        With no experiment pool, derive a separating input automatically. A
        consistent result is relative to the enumerated grammar and observations.
        """
        for limit, lower in ((max_nodes, 1), (budget, 1), (max_queries, 0),
                             (max_counterexamples, 0)):
            if type(limit) is not int or limit < lower:
                raise ValueError("invalid discovery limit")
        names = problem.variable_names
        indices = {name: i for i, name in enumerate(names)}

        def point(row):
            if set(row) != set(names):
                raise ValueError("experiment must supply exactly the problem variables")
            return tuple(_integer(row[name]) for name in names)

        examples = [(point(row), _integer(y)) for row, y in zip(problem.train_x, problem.train_y)]
        pool = tuple(map(point, experiments)) if experiments is not None else None
        layers = {}
        seen = set()
        fits = []
        attempts = 0
        truncated = False
        for size in range(1, max_nodes + 1, 2):
            layers[size] = []
            expressions = (chain(_leaf_nodes(problem, DEFAULT_CONSTANTS), self._instances(names))
                           if size == 1 else _combine(layers, size))
            for expr in expressions:
                if attempts == budget:
                    truncated = True
                    break
                attempts += 1
                poly = _compile_expression(expr, names, indices)
                key = frozenset(poly.items())
                if key in seen:
                    continue
                seen.add(key)
                layers[size].append(expr)
                if all(_predict(poly, x) == y for x, y in examples):
                    fits.append((expr, poly))
            if truncated:
                break

        history = []

        def observe(kind, x, value):
            before = len(fits)
            fits[:] = [item for item in fits if _predict(item[1], x) == value]
            history.append(Observation(kind, x, Fraction(value), before - len(fits)))

        def finish(status, proof=None):
            return DiscoveryResult(status, fits[0][0] if fits else None, proof,
                                   tuple(history), len(fits), attempts, attempts - len(seen),
                                   truncated)

        if oracle is not None:
            for _ in range(max_queries):
                if len(fits) < 2:
                    break
                if pool is None:
                    a, b = fits[0][1], fits[1][1]
                    x = _witness(_add(a, _scale(b, Fraction(-1))))
                else:
                    # Minimize expected survivors under a uniform prior.
                    def score(x):
                        counts = Counter(_predict(p, x) for _, p in fits)
                        return sum(n*n for n in counts.values())

                    x = min(pool, key=score, default=None)
                    if x is None or score(x) == len(fits)**2:
                        break
                observe("experiment", x, _integer(oracle(dict(zip(names, x)))))

        failures = 0
        while fits:
            candidate, poly = fits[0]
            if reference is None:
                return finish("CONSISTENT" if len(fits) == 1 else "AMBIGUOUS")
            check = verify_polynomial_equivalence(candidate, reference, variables=names)
            if check.status == "VERIFIED_EQUIVALENT":
                self._learn(candidate)
                return finish(check.status, check)
            if check.status == "UNRESOLVED":
                return finish(check.status, check)
            if failures == max_counterexamples:
                return finish("COUNTEREXAMPLE_LIMIT", check)
            difference = {tuple(t["powers"]): Fraction(*t["coefficient"])
                          for t in check.certificate["difference_normal_form"]}
            x = _witness(difference)
            observe("counterexample", x, _predict(poly, x) - _predict(difference, x))
            failures += 1
        return finish("BUDGET_EXHAUSTED" if truncated else "NO_FIT")
