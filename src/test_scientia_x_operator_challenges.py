"""Fixture contracts checked independently of any discovery strategy."""

from fractions import Fraction
from math import comb
from pathlib import Path
import runpy

import pytest

from scientia_x.self_improvement import Task


fixture = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" /
                             "operator_challenges.py"))
suite = fixture["suite"]


def _interpolate(problem):
    """Recover the monomial coefficients from six rows by Lagrange interpolation."""
    xs = [int(r["t"]) for r in problem.train_x[:6]]
    result = [0]*6
    for x, y in zip(xs, problem.train_y):
        term = [Fraction(int(y))]
        for z in xs:
            if z != x:
                term = [(a-z*b)/(x-z) for a, b in zip([0]+term, term+[0])]
        result = [a+b for a, b in zip(result, term)]
    assert all(c.denominator == 1 and abs(c) <= 9 for c in result)
    return tuple(map(int, result))


def test_seeded_fixtures():
    assert suite() == suite(42137)
    assert suite() != suite(42138)
    with pytest.raises(ValueError):
        suite(True)


@pytest.mark.parametrize("seed", [42137, 19576])
def test_positive_differences_hidden_maps_and_disjoint_controls(seed):
    demos, audit = suite(seed)
    assert len(demos) == 3
    tables, used, degrees = [], [], []
    for demo in demos:
        assert not demo.metadata and demo.variable_names == ("t",)
        xs = [int(row["t"]) for row in demo.train_x]
        assert len(xs) == 12 and min(xs) >= 0 and all(b-a > 1 for a, b in zip(xs, xs[1:]))
        coeffs = _interpolate(demo)
        degree = max(i for i, c in enumerate(coeffs) if c)
        degrees.append(degree)
        assert coeffs[degree] > 0
        delta = [sum(comb(i, j)*coeffs[i] for i in range(j+1, 6)) for j in range(5)]
        assert delta[0] > 0 and min(delta) >= 0
        table = [sum(c*t**i for i, c in enumerate(coeffs)) for t in range(701)]
        assert tuple(table[t] for t in xs) == demo.train_y
        assert max(map(abs, table)) < 2**53
        tables.append(table)
        used.append(set(xs))
    assert sorted(degrees) == [3, 4, 5]
    assert [kind for kind, _ in audit] == ["transfer"]*9 + ["shift", "outside"]
    cases = {names: fn for names, _, fn in (*fixture["_CASES"], fixture["_SHIFT"])}
    seen, assignments = set(), []
    for kind, task in audit:
        assert isinstance(task, Task) and task.evidence.reference is None
        names = task.training.variable_names
        assert 2 <= len(names) <= 3
        pairs = []
        for part, count in ((task.training, 18), (task.evidence.holdout, 10)):
            assert part.variable_names == names and len(part.train_x) == count and not part.metadata
            for row, y in zip(part.train_x, part.train_y):
                point = tuple(row[n] for n in names)
                assert all(x == int(x) for x in point) and y == int(y) and abs(y) < 2**53
                key = tuple(sorted(point))
                assert key not in seen
                seen.add(key)
                if kind == "outside":
                    assert y == comb(*map(int, point)) and all(y not in table for table in tables)
                    continue
                q = cases[names](*map(int, point))
                assert 0 <= q <= 700
                pairs.append((q, y-int(kind == "shift" and count == 10)))
        if pairs:
            slot, = [i for i, table in enumerate(tables) if all(table[q] == y for q, y in pairs)]
            codes = {q for q, _ in pairs}
            assert len(codes) == 28 and used[slot].isdisjoint(codes)
            used[slot].update(codes)
            if kind == "transfer":
                assignments.append(slot)
    assert sorted(assignments) == [0]*3 + [1]*3 + [2]*3
