"""Ground truth and blind sampling contracts for ordered scans."""

from math import isfinite
from pathlib import Path
from random import Random
import runpy

import pytest


fixture = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" /
                             "transition_challenges.py"))
suite = fixture["suite"]


def test_reproducible_anonymous_scans():
    cases = suite()
    assert cases == suite(42137) and cases != suite(42138)
    assert len({name for name, *_ in cases}) == len(cases) == 12
    with pytest.raises(ValueError):
        suite(True)


@pytest.mark.parametrize("seed", [42137, 718, 0])
def test_disjoint_ordered_scans_and_interior_truth(seed):
    seen = set()
    knots = 0
    for _, train, held, truth in suite(seed):
        assert len(train) == 49 and len(held) == 16
        for rows in train, held:
            assert all(a[0] < b[0] for a, b in zip(rows, rows[1:]))
            for x, y, sigma in rows:
                assert all(type(v) is float and isfinite(v) for v in (x, y, sigma))
                assert x > 0 and sigma > 0 and x not in seen
                seen.add(x)
        assert all(train[3*i][0] < x < train[3*i+3][0] for i, (x, _, _) in enumerate(held))
        if truth is not None:
            knots += 1
            assert train[0][0] < truth < train[-1][0] and truth not in seen
    assert knots == 6


def test_noiseless_shapes_distinguish_reversals_from_smooth_turns():
    def slopes(scan):
        h = 1e-6
        f = scan.shape
        return (f(0)-f(-h))/h, (f(h)-f(0))/h

    slopes_at_knots = [slopes(s) for s in fixture["_REVERSALS"]]
    assert sum(left > 0 > right for left, right in slopes_at_knots) == 3
    assert sum(left < 0 < right for left, right in slopes_at_knots) == 3
    for control in fixture["_CONTROLS"]:
        left, right = slopes(control)
        assert left*right >= 0 or max(abs(left), abs(right)) < 1e-4


def test_single_training_fault_leaves_the_holdout_clean():
    class Quiet(Random):
        def gauss(self, mu, sigma):
            return mu

    spike, = [s for s in fixture["_CONTROLS"] if s.spike]
    train, held, truth = fixture["_sample"](spike, Quiet(3), False)
    assert truth is None
    slope = (train[-1][1]-train[0][1])/spike.span

    def faults(rows):
        return [y - train[0][1] - slope*(x-spike.start) for x, y, _ in rows
                if abs(y - train[0][1] - slope*(x-spike.start)) > 1e-10]

    assert faults(train) == pytest.approx([spike.scale])
    assert faults(held) == []
