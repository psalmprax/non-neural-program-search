"""Exact low-rank reconstruction of a complete integral Cartesian grid.

The certificate proves rank and identity of the interpolating polynomial on
the grid. Extrapolation to unseen points still needs independent validation.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations, product
from math import factorial, prod
import re
from typing import Mapping

from ._sparse import SparseLimits
from .discovery import _integer
from .proposers import DiscoveryProblem


def _limits(width, options):
    if not isinstance(options, Mapping) or set(options) - {"max_degree", "max_bits", "max_rank"}:
        raise ValueError("invalid tensor options")

    def get(key, default, low, high):
        x = options.get(key, default)
        if type(x) is not int or not low <= x <= high:
            raise ValueError(f"{key} must be an integer in [{low}, {high}]")
        return x

    return (get("max_rank", 2 if width == 2 else 1, 1, 4 if width == 2 else 1),
            get("max_degree", 3, 0, 8), SparseLimits(max_bits=get("max_bits", 512, 1, 2048)))


def _grid(problem, check):
    names = problem.variable_names
    if not 2 <= len(names) <= 6 or len(problem.train_x) > 256:
        raise ValueError("unsupported tensor shape")
    cells = {}
    for row, y in zip(problem.train_x, problem.train_y):
        point = tuple(check(_integer(row[n])) for n in names)
        value = check(_integer(y))
        if cells.setdefault(point, value) != value:
            raise ValueError("inconsistent duplicate")
    axes = tuple(tuple(sorted(set(col))) for col in zip(*cells))
    if any(not 2 <= len(a) <= 16 for a in axes) or prod(map(len, axes)) != len(cells):
        raise ValueError("need a complete grid with 2 to 16 coordinates per axis")
    return axes, cells


def _polynomial(nodes, values, check):
    """Newton divided differences converted to ascending power coefficients."""
    d = list(values)
    for k in range(1, len(nodes)):
        for i in reversed(range(k, len(nodes))):
            d[i] = check(check(d[i] - d[i-1]) / check(nodes[i] - nodes[i-k]))
    coeff = [d[-1]]
    for i in reversed(range(len(nodes) - 1)):
        out = [d[i], *coeff]
        for j, c in enumerate(coeff):
            out[j] = check(out[j] - check(nodes[i] * c))
        coeff = out
    while len(coeff) > 1 and not coeff[-1]:
        coeff.pop()
    return tuple(coeff)


@dataclass(frozen=True)
class TensorModel:
    names: tuple
    axes: tuple
    pivots: tuple
    factors: tuple
    work_used: int
    limits: SparseLimits
    family = "tensor_factorization"

    @property
    def parameters(self):
        return dict(names=list(self.names), axes=list(map(list, self.axes)),
                    rank=len(self.factors), pivots=list(map(list, self.pivots)),
                    factors=[[list(map(str, f)) for f in term] for term in self.factors])

    @property
    def formula(self):
        def label(name, f):
            terms = [f"({c})*{name}^{i}" if i else str(c) for i, c in enumerate(f) if c]
            return "(" + " + ".join(terms) + ")"
        return " + ".join("*".join(map(label, self.names, t)) for t in self.factors) or "0"

    def predict(self, row):
        if not isinstance(row, Mapping) or set(row) != set(self.names):
            raise ValueError("unexpected tensor inputs")
        check = self.limits.check
        xs = tuple(check(_integer(row[n])) for n in self.names)
        total = Fraction()
        for term in self.factors:
            value = Fraction(1)
            for x, f in zip(xs, term):
                acc = Fraction()
                for c in reversed(f):
                    acc = check(check(acc * x) + c)
                value = check(value * acc)
            total = check(total + value)
        return int(total) if total.denominator == 1 else float(total)


def _identity(cells, pivots, factors, check):
    # A nonzero pivot minor proves the matrix rank lower bound. For a single
    # higher-order term a nonzero cell suffices. No elimination is repeated.
    rank = len(pivots)
    determinant = 0
    for p in permutations(range(rank)):
        inversions = sum(p[i] > p[j] for i in range(rank) for j in range(i+1, rank))
        term = (-1)**inversions
        for i, j in enumerate(p):
            term = check(term * cells[pivots[i][:1] + pivots[j][1:]])
        determinant = check(determinant + term)
    if not determinant:
        return False

    # Direct powers, independent of both Newton fitting and Horner prediction.
    # Each axis degree is below its grid cardinality, so equality on all
    # cells certifies the unique tensor-product interpolant.
    for point, expected in cells.items():
        total = 0
        for component in factors:
            value = 1
            for x, f in zip(point, component):
                acc = 0
                for degree, c in enumerate(f):
                    acc = check(acc + check(c * check(x**degree)))
                value = check(value * acc)
            total = check(total + value)
        if total != expected:
            return False
    return True


def verify_tensor(problem: DiscoveryProblem, parameters: dict, *, options=None) -> bool:
    """Check a JSON decomposition against the original grid and fitting bounds."""
    try:
        cap, degree, limits = _limits(len(problem.variable_names), {} if options is None else options)
        axes, cells = _grid(problem, limits.check)
        rank = parameters["rank"]
        if (type(rank) is not int or not 0 <= rank <= cap
                or parameters["names"] != list(problem.variable_names)
                or parameters["axes"] != list(map(list, axes))
                or len(parameters["factors"]) != rank or len(parameters["pivots"]) != rank):
            return False
        pivots = []
        for point in parameters["pivots"]:
            if (len(point) != len(axes) or any(type(x) is not int for x in point)
                    or tuple(point) not in cells):
                return False
            pivots.append(tuple(point))
        factors = []
        for term in parameters["factors"]:
            if len(term) != len(axes):
                return False
            component = []
            for axis, f in zip(axes, term):
                if not isinstance(f, list) or not 1 <= len(f) <= min(len(axis), degree + 1):
                    return False
                coeff = []
                for s in f:
                    if (not isinstance(s, str) or len(s) > 1240
                            or not re.fullmatch(r"-?[0-9]+(?:/[0-9]+)?", s)):
                        return False
                    q = limits.check(Fraction(s))
                    if str(q) != s:
                        return False
                    coeff.append(q)
                if not coeff[-1]:
                    return False
                component.append(tuple(coeff))
            factors.append(tuple(component))
        return _identity(cells, pivots, factors, limits.check)
    except (ValueError, KeyError, TypeError, ArithmeticError):
        return False


def fit_tensor(problem: DiscoveryProblem, *, budget: int, options: dict) -> TensorModel | None:
    """Fit rank ≤4 matrices or rank ≤1 higher-order grids.

    Work counts input rows, sampled fibers, interpolation table entries,
    residual updates, and verifier cells and determinant terms.
    """
    if type(budget) is not int or budget < 1:
        raise ValueError("expected a positive integer tensor budget")
    names = problem.variable_names
    cap, degree, limits = _limits(len(names), options)
    check = limits.check
    used = 0

    def charge(count):
        nonlocal used
        used += count
        if used > budget:
            raise ArithmeticError("tensor work limit")

    try:
        charge(len(problem.train_x))
        axes, cells = _grid(problem, check)
        residual = {x: Fraction(cells[x]) for x in product(*axes)}
        pivots, factors = [], []
        while (pivot := next((x for x in residual if residual[x]), None)) is not None:
            if len(pivots) >= cap:
                return None
            pivots.append(pivot)
            charge(len(cells))
            fibers, component = [], []
            for i, axis in enumerate(axes):
                count = min(degree + 1, len(axis))
                charge(len(axis) + count**2)
                scale = residual[pivot] if i else 1
                fiber = {v: check(residual[pivot[:i] + (v,) + pivot[i+1:]] / scale) for v in axis}
                fibers.append(fiber)
                component.append(_polynomial(axis[:count], [fiber[v] for v in axis[:count]], check))
            factors.append(tuple(component))
            for point in residual:
                value = 1
                for fiber, x in zip(fibers, point):
                    value = check(value * fiber[x])
                residual[point] = check(residual[point] - value)
        rank = len(factors)
        charge(len(cells)*max(rank, 1) + factorial(rank))
        if not _identity(cells, pivots, factors, check):
            return None
        return TensorModel(names, axes, tuple(pivots), tuple(factors), used, limits)
    except (ValueError, ArithmeticError):
        return None
