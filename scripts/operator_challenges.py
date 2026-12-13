"""Independent integer challenges for learning and transferring output maps."""

from itertools import product
from math import comb
from random import Random

from scientia_x import DiscoveryProblem, Evidence
from scientia_x.self_improvement import Task


_POSITIVE = range(1, 25)
_SIGNED = range(-13, 14)

# Latent quantities, each derived from a different counting or geometry problem.
_CASES = (
    # Edges of a rectangular lattice of cells.
    (("cols", "rows"), _POSITIVE, lambda w, h: 2*w*h + w + h),
    # Directed round robins, with two fixtures in the second league.
    (("home", "away"), _POSITIVE, lambda a, b: a*(a-1) + 2*b*(b-1)),
    # Squared distance in a triangular lattice.
    (("u", "v"), _SIGNED, lambda u, v: u*u + u*v + v*v),
    # Exterior faces of a cuboid built from unit cubes.
    (("height", "length", "width"), _POSITIVE, lambda a, b, c: 2*(a*b + b*c + c*a)),
    # Anisotropic squared distance to a displaced center.
    (("east", "up", "north"), _SIGNED, lambda a, b, c: (a-2)**2 + (b+3)**2 + 2*(c-1)**2),
    # Valid sliding windows across a batch.
    (("taps", "batch", "samples"), _POSITIVE, lambda k, b, n: b*(n-k+1)),
    # Fixed overhead and three classes of instructions.
    (("loads", "stores", "branches"), _POSITIVE, lambda a, b, c: 3*a + 5*b + 11*c + 7),
    # Pairwise squared contrasts.
    (("red", "green", "blue"), _SIGNED, lambda a, b, c: (a-b)**2 + (b-c)**2 + (c-a)**2),
    # Record header plus two widths of packed fields.
    (("count", "shorts", "triples"), _POSITIVE, lambda n, s, t: 19 + n*(2*s + 3*t)),
)
_SHIFT = (("row", "column"), _POSITIVE, lambda r, c: 4*(r-1)**2 + 3*c + 5)


def _operators(rng):
    for degree in rng.sample((3, 4, 5), 3):
        tail = [rng.randrange(10) for _ in range(degree-2)] + [rng.randint(1, 9)]
        # The linear term affects only the constant of the first difference.
        linear = rng.randint(max(-9, 1-sum(tail)), 9)
        yield (rng.randint(1, 9), linear, *tail)


def _problem(label, names, rows):
    points = tuple(dict(zip(names, point)) for point, _ in rows)
    labels = tuple(value for _, value in rows)
    return DiscoveryProblem(label, names, points, labels)


def suite(seed=42137):
    """Return three unlabelled maps and nine transfer tasks plus two controls."""
    if type(seed) is not int:
        raise ValueError("expected an integer seed")
    rng = Random(seed)
    maps = [tuple(sum(c*t**i for i, c in enumerate(coeffs)) for t in range(701))
            for coeffs in _operators(rng)]
    # One point per selected interval, leaving at least one unused position.
    samples = [3*i + rng.randrange(2) for i in rng.sample(range(234), 36)]
    used = [set(samples[i:i+12]) for i in range(0, 36, 12)]
    demos = tuple(_problem(f"sample-{i}", ("t",), [((t,), values[t]) for t in sorted(used[i])])
                  for i, values in enumerate(maps))
    assignment = rng.sample([0, 1, 2]*3, 9) + [rng.randrange(3)]
    seen = set()
    audit = []

    def append(kind, names, rows):
        if len(rows) != 28:
            raise RuntimeError("insufficient distinct challenge rows")
        key = f"case-{len(audit)}"
        train = _problem(key, names, rows[:18])
        held = _problem(key+"-held", names, rows[18:])
        audit.append((kind, Task(train, Evidence(held))))

    for slot, (names, axis, quantity) in zip(assignment, (*_CASES, _SHIFT)):
        kind = "shift" if len(audit) == len(_CASES) else "transfer"
        points = list(product(axis, repeat=len(names)))
        rng.shuffle(points)
        rows = []
        for point in points:
            key = tuple(sorted(point))
            q = quantity(*point)
            if key in seen or not 0 <= q <= 700 or q in used[slot]:
                continue
            seen.add(key)
            used[slot].add(q)
            shift = int(kind == "shift" and len(rows) >= 18)
            rows.append((point, maps[slot][q] + shift))
            if len(rows) == 28:
                break
        append(kind, names, rows)

    # Binomial counts below P(700) for every map, with accidental hits removed.
    images = set().union(*maps)
    outside = [((n, k), comb(n, k)) for n in range(12, 30) for k in range(2, n//2+1)
               if (k, n) not in seen and comb(n, k) not in images]
    append("outside", ("items", "selected"), rng.sample(outside, 28))
    return demos, tuple(audit)
