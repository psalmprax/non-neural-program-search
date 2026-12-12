"""Bounded multivariate Newton interpolation on a centered integer simplex."""

from itertools import combinations_with_replacement
from math import comb

from .proposers import Expression

Point = tuple[int, ...]


def points(width: int, degree: int, *, cap: int) -> tuple[Point, ...]:
    """Return a lower set in graded order, or reject it before allocation."""
    if (type(width) is not int or not 1 <= width <= 64
            or type(degree) is not int or not 0 <= degree <= 8
            or type(cap) is not int or not 1 <= cap <= 256):
        raise ValueError("invalid grid bounds")
    if comb(width + degree, degree) > cap:
        raise ValueError("grid exceeds point cap")
    origin = -(degree // 2)
    grid = []
    for total in range(degree + 1):
        for axes in combinations_with_replacement(range(width), total):
            point = [origin] * width
            for axis in axes:
                point[axis] += 1
            grid.append(tuple(point))
    return tuple(grid)


def recover(names: tuple[str, ...], degree: int, values: dict[Point, int], *,
            max_bits: int) -> Expression | None:
    """Return an integer polynomial or None for missing or incompatible data.

    Only the required simplex is read. The caller checks any extra evidence.
    Bound coordinates, labels and difference numerators before division.
    """
    if (type(max_bits) is not int or max_bits < 1
            or any(not isinstance(n, str) or not n.strip() for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("invalid bit limit or variable names")
    grid = points(len(names), degree, cap=256)
    origin = grid[0][0]
    if (origin + degree).bit_length() > max_bits:
        raise OverflowError("grid coordinate exceeds bit limit")
    table = {}
    for point in grid:
        value = values.get(point)
        if type(value) is not int:
            return None
        if value.bit_length() > max_bits:
            raise OverflowError("grid label exceeds bit limit")
        table[point] = value

    # Each predecessor is one grade lower. Descending order keeps it intact
    # until all successors have consumed the previous divided difference.
    for axis in range(len(names)):
        for order in range(1, degree + 1):
            for point in reversed(grid):
                if point[axis] - origin < order:
                    continue
                prev = point[:axis] + (point[axis] - 1,) + point[axis + 1:]
                delta = table[point] - table[prev]
                if delta.bit_length() > max_bits:
                    raise OverflowError("grid difference exceeds bit limit")
                table[point], remainder = divmod(delta, order)
                if remainder:
                    return None

    # Keep the factored Newton basis. Each factor is monic over the integers.
    terms = []
    for point, coefficient in table.items():
        if not coefficient:
            continue
        term = ("const", coefficient)
        for name, end in zip(names, point):
            for node in range(origin, end):
                var = ("var", name)
                factor = ("sub", var, ("const", node)) if node else var
                term = factor if term == ("const", 1) else ("mul", term, factor)
        terms.append(term)
    while len(terms) > 1:
        pairs = [("add", a, b) for a, b in zip(terms[::2], terms[1::2])]
        terms = pairs + (terms[-1:] if len(terms) % 2 else [])
    return terms[0] if terms else ("const", 0)
