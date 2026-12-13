"""Blind, dimensionless scans with isolated slope reversals and controls."""

from math import expm1, log1p, tanh
from random import Random
from typing import Callable, NamedTuple


class _Scan(NamedTuple):
    start: float
    span: float
    offset: float
    scale: float
    noise: float
    center: float
    shape: Callable[[float], float]
    spike: bool = False


# Shapes use signed displacement from a nominal center in normalized scan
# coordinates. Positive cases have opposite nonzero one-sided derivatives.
_REVERSALS = (
    _Scan(1., 3.5, 0., 1., .003, .47, lambda d: -1.9*abs(d)),
    _Scan(250., 76., 18., 42., .009, .34, lambda d: -2.4*d if d < 0 else 1.1*d),
    _Scan(.003, .016, 2e-6, 8e-6, .006, .66,
          lambda d: .9*d - 1.6*d*d if d < 0 else -2.2*d + .6*d*d),
    _Scan(1250., 130., 5500., .8, .008, .56,
          lambda d: -expm1(2.2*d) if d < 0 else expm1(.8*d)),
    _Scan(.065, 2.75, -70., 4., .017, .39,
          lambda d: -2.8*d + .3*d*d if d < 0 else .85*d + 2.6*d*d),
    _Scan(.2, .69, .1, 2.7e4, .014, .525,
          lambda d: -log1p(-2*d) if d < 0 else -1.2*d),
)

_CONTROLS = (
    _Scan(1.2, 3.5, 0., 1., .003, .47, lambda d: 1.3*d),
    _Scan(242., 76., 18., 42., .009, .34, lambda d: 0.),
    _Scan(.004, .016, 2e-6, 8e-6, .006, .66, lambda d: -3*d*d),
    _Scan(1240., 130., 5500., .8, .008, .56, lambda d: tanh(3*d)**2),
    _Scan(.072, 2.75, -70., 4., .017, .39, lambda d: .1*d, spike=True),
    _Scan(.21, .69, .1, 2.7e4, .014, .525, lambda d: d + .45*abs(d)),
)


def _sample(scan, rng, reversal):
    center = scan.center + rng.uniform(-.02, .02)
    grid = [0.] + [(i + rng.uniform(-.25, .25))/48 for i in range(1, 48)] + [1.]
    # One fresh interior measurement in each block of three training gaps.
    held = []
    for start in range(0, 48, 3):
        i = start + rng.randrange(3)
        held.append(grid[i] + rng.uniform(.25, .75)*(grid[i+1]-grid[i]))

    def observe(t, spike=False):
        sigma = scan.scale*scan.noise*(.8 + .4*t)
        signal = scan.offset + scan.scale*(scan.shape(t-center) + int(spike))
        return scan.start + scan.span*t, signal + rng.gauss(0., sigma), sigma

    train = tuple(observe(t, scan.spike and i == 21) for i, t in enumerate(grid))
    holdout = tuple(observe(t) for t in held)
    truth = scan.start + scan.span*center if reversal else None
    return train, holdout, truth


def suite(seed=42137):
    """Return anonymous (id, training, holdout, true knot or None) records.

    Each row contains x, observation and the known Gaussian noise deviation.
    The spike control adds one deterministic training fault beyond that noise.
    Keep the final two fields out of fitting and model selection.
    """
    if type(seed) is not int:
        raise ValueError("expected an integer seed")
    rng = Random(seed)
    scans = [(s, True) for s in _REVERSALS] + [(s, False) for s in _CONTROLS]
    rng.shuffle(scans)
    return tuple((f"series-{i:02}", *_sample(s, rng, reversal))
                 for i, (s, reversal) in enumerate(scans))
