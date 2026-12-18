"""Exact, bounded polynomial discovery with active queries and transferable operations."""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from fractions import Fraction
from itertools import chain, combinations, combinations_with_replacement, product
from math import prod
from operator import add, mul, sub
from typing import Callable, Mapping, Sequence

from ._sparse import SparseLimitExceeded, SparseLimits, prime_bases, recover
from .isolation import IsolationError, explain_unsupported, run_isolated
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

    def evaluate(self, row: Mapping[str, int | float]) -> Fraction:
        """Execute the AST with exact integers, independent of proof normalization."""
        if self.program is None:
            raise ValueError("no program to evaluate")
        return Fraction(_execute(self.program, row))


_OPS = {"add": add, "mul": mul, "sub": sub}


def _execute(expr: Expression, row: Mapping[str, int | float], limits=SparseLimits()) -> int:
    if expr[0] == "const":
        return limits.check(expr[1])
    if expr[0] == "var":
        value = row[expr[1]]
        return limits.check(value if type(value) is int else _integer(value))
    return limits.check(_OPS[expr[0]](_execute(expr[1], row, limits), _execute(expr[2], row, limits)))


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


def _counterexample(check: PolynomialCheck, poly: Polynomial) -> tuple[Point, Fraction]:
    difference = {tuple(t["powers"]): Fraction(*t["coefficient"])
                  for t in check.certificate["difference_normal_form"]}
    x = _witness(difference)
    return x, _predict(poly, x) - _predict(difference, x)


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


def _parameter_groups(template, params):
    """A swap preserves the operation iff it preserves every monomial coefficient."""
    poly = _compile_expression(template, params, {p: i for i, p in enumerate(params)})
    groups = {}
    for j, name in enumerate(params):
        for i, group in groups.items():
            if all(poly.get(p[:i] + (p[j],) + p[i+1:j] + (p[i],) + p[j+1:]) == c
                   for p, c in poly.items()):
                group.append(name)
                break
        else:
            groups[j] = [name]
    return tuple(groups.values())


def _bindings(groups, names):
    if not groups:
        yield {}
        return
    for values in combinations(names, len(groups[0])):
        rest = tuple(n for n in names if n not in values)
        for binding in _bindings(groups[1:], rest):
            binding.update(zip(groups[0], values))
            yield binding


def _candidates(leaves, instances, max_nodes, forms):
    """Alternate grammars. Each grows its own representatives from shared normal forms."""
    def expand(roots):
        layers = {}
        retained = set()
        for size in range(1, max_nodes + 1, 2):
            layers[size] = []
            for expr in roots if size == 1 else _combine(layers, size):
                if expr not in forms:
                    yield expr  # The caller records the form before expansion resumes.
                key = forms[expr]
                if key not in retained:
                    retained.add(key)
                    layers[size].append(expr)

    streams = deque([expand(leaves)])
    if instances is not None:
        streams.append(expand(chain(instances, leaves)))
    while streams:
        stream = streams.popleft()
        expr = next(stream, None)
        if expr is not None:
            yield expr
            streams.append(stream)


class PolynomialDiscovery:
    """Share one instance across tasks to reuse proved formulas as atomic operations.

    solve enumerates +, -, * with constants -1, 0, 1. solve_sparse recovers
    integer coefficients directly. Both return expanded programs and require
    exact reference proofs before extending the shared operation library.
    """

    def __init__(self, *, verification_timeout=None, verification_memory_bytes=None):
        if verification_timeout is None and verification_memory_bytes is not None:
            raise ValueError("isolated verification requires a timeout")
        self.verification_timeout = verification_timeout
        self.verification_memory_bytes = verification_memory_bytes
        self._operations: dict[Expression, tuple[str, ...]] = {}

    def _verify(self, program, reference, names):
        if self.verification_timeout is None:
            return verify_polynomial_equivalence(program, reference, variables=names)
        from .verification import _freeze, _plain

        def verify():
            return _plain(vars(verify_polynomial_equivalence(program, reference, variables=names)))

        payload = run_isolated(verify, timeout=self.verification_timeout,
                               memory_bytes=self.verification_memory_bytes)
        return PolynomialCheck(**_freeze(payload))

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
            if len(params) <= len(names):
                for binding in _bindings(_parameter_groups(template, params), names):
                    yield _rename(template, binding)

    def solve_sparse(
        self, problem: DiscoveryProblem, *,
        oracle: Callable[[dict[str, int]], int] | None = None,
        reference: Expression | None = None,
        max_terms: int = 4, max_degree: int = 12, max_queries: int = 8,
        max_bits: int | None = None, max_coordinate: int | None = None,
    ) -> DiscoveryResult:
        """Recover an integer polynomial from geometric measurements.

        Request (2**k, 3**k, ...) in variable order, reusing any training rows
        on that path. The oracle must use exact integers, including for large
        powers. Without a proof, require all 2 * max_terms measurements and
        report only consistency. A reference can certify a smaller model early.
        Attempts count interpolation orders, not enumerated expression trees.
        max_coordinate bounds generated probes. max_bits bounds inputs,
        measurements, and normalized integer and rational values during
        interpolation and replay. It excludes the external oracle, reference
        verifier, and temporary storage inside arithmetic operations. A blocked
        solve reports RESOURCE_LIMIT and records every completed measurement.

        >>> task = DiscoveryProblem("gain", ("x",), ({"x": 0},), (1,))
        >>> result = PolynomialDiscovery().solve_sparse(
        ...     task, oracle=lambda r: 7*r["x"]**5 + 1, max_terms=2)
        >>> result.status, result.evaluate({"x": -2})
        ('CONSISTENT', Fraction(-223, 1))
        """
        names = problem.variable_names
        if (type(max_terms) is not int or not 1 <= max_terms <= 16
                or type(max_degree) is not int or not 0 <= max_degree <= 64
                or type(max_queries) is not int or max_queries < 0 or len(names) > 64):
            raise ValueError("invalid sparse bounds (1–16 terms, 0–64 degree, ≤64 variables)")
        limits = SparseLimits(max_bits, max_coordinate)
        predict = _predict if max_bits is None else limits.predict
        bases = prime_bases(len(names))
        indices = {name: i for i, name in enumerate(names)}
        measured: dict[Point, int] = {}
        history: list[Observation] = []
        attempts = 0

        def finish(status, program=None, proof=None):
            return DiscoveryResult(status, program, proof, tuple(history),
                                   int(program is not None), attempts, 0,
                                   status in {"QUERY_LIMIT", "RESOURCE_LIMIT"})

        for row, y in zip(problem.train_x, problem.train_y):
            try:
                point = tuple(limits.check(_integer(row[name])) for name in names)
                value = limits.check(_integer(y))
            except SparseLimitExceeded:
                return finish("RESOURCE_LIMIT")
            if measured.setdefault(point, value) != value:
                return finish("INCONSISTENT_DATA")

        constraints: dict[Point, Fraction] = {}
        samples = []
        queries = 0
        fit = None
        point = (1,) * len(names)
        for k in range(2 * max_terms):
            if k:
                try:
                    point = limits.advance(point, bases)
                except SparseLimitExceeded:
                    return finish("RESOURCE_LIMIT")
            if point not in measured:
                if oracle is None:
                    return finish("INSUFFICIENT_DATA")
                if queries == max_queries:
                    return finish("QUERY_LIMIT")
                value = oracle(dict(zip(names, point)))
                if type(value) is not int:
                    raise ValueError("sparse oracle must return an exact integer")
                measured[point] = value
                queries += 1
                history.append(Observation("experiment", point, Fraction(value), 0))
                if max_bits is not None and value.bit_length() > max_bits:
                    return finish("RESOURCE_LIMIT")
            if point in constraints and measured[point] != constraints[point]:
                return finish("INCONSISTENT_DATA")
            samples.append(measured[point])
            try:
                if fit is not None and predict(fit[1], point) != samples[-1]:
                    fit = None
                if len(samples) % 2 or fit is not None:
                    continue
                attempts += 1
                program = recover(samples, bases, names, max_degree, limits=limits)
                if program is None:
                    continue
                poly = _compile_expression(program, names, indices)
                if any(predict(poly, x) != y for x, y in chain(measured.items(), constraints.items())):
                    continue
            except SparseLimitExceeded:
                return finish("RESOURCE_LIMIT")
            if reference is None:
                fit = program, poly
                continue
            try:
                check = self._verify(program, reference, names)
            except IsolationError as exc:
                explain_unsupported(exc)
                return finish(exc.status)
            if check.status == "VERIFIED_EQUIVALENT":
                self._learn(program)
                return finish(check.status, program, check)
            if check.status == "UNRESOLVED":
                return finish(check.status, program, check)
            # Refute underspecified low-order fits. Never derive new model
            # coefficients from the reference or charge it as an oracle call.
            x, expected = _counterexample(check, poly)
            history.append(Observation("counterexample", x, expected, 1))
            constraints[x] = expected
            if x in measured and measured[x] != expected:
                return finish("INCONSISTENT_DATA")
        if fit is not None:
            return finish("CONSISTENT", fit[0])
        return finish("NO_FIT")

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
        leaves = _leaf_nodes(problem, DEFAULT_CONSTANTS)
        instances = self._instances(names) if self._operations else None
        forms = {}
        seen = set()
        fits = []
        attempts = 0
        truncated = False
        for expr in _candidates(leaves, instances, max_nodes, forms):
            if attempts == budget:
                truncated = True
                break
            attempts += 1
            poly = _compile_expression(expr, names, indices)
            forms[expr] = key = frozenset(poly.items())
            if key in seen:
                continue
            seen.add(key)
            if all(_predict(poly, x) == y for x, y in examples):
                fits.append((expr, poly))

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
            try:
                check = self._verify(candidate, reference, names)
            except IsolationError as exc:
                explain_unsupported(exc)
                fits.clear()
                return finish(exc.status)
            if check.status == "VERIFIED_EQUIVALENT":
                self._learn(candidate)
                return finish(check.status, check)
            if check.status == "UNRESOLVED":
                return finish(check.status, check)
            if failures == max_counterexamples:
                return finish("COUNTEREXAMPLE_LIMIT", check)
            x, value = _counterexample(check, poly)
            observe("counterexample", x, value)
            failures += 1
        return finish("BUDGET_EXHAUSTED" if truncated else "NO_FIT")
