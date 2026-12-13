"""Five recursive integer maps, fresh promotions, and a frozen transfer audit."""

import argparse
from itertools import product
from math import gcd
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x import DiscoveryProblem, Evidence
from scientia_x.rdte import design
from scientia_x.self_improvement import Generation, Task


def dataset(seed=314159, generations=5):
    """Only development tasks for the recursive maps receive exact references."""
    if type(generations) is not int or not 1 <= generations <= 5:
        raise ValueError("expected 1 to 5 generations")
    rng = Random(seed)
    names = ("x", "z")
    first = design(2)
    # Separate coordinate bands for compositions, positive arithmetic and
    # Cartesian grids. Each split consumes fresh points without replacement.
    mixed = [(x, z) for x, z in product(range(-13, 14), repeat=2)
             if x*z and min(x, z) < 0 and (x, z) not in first]
    positive = list(product(range(51, 91), range(93, 141)))
    rng.shuffle(mixed)
    rng.shuffle(positive)
    ids = iter(rng.sample(range(1 << 30), 100))
    blocks = iter(rng.sample(range(20, 50), 12))

    def task(f, pool=mixed, *, train=None, reference=None):
        def split(points):
            values = tuple(f(x, z) for x, z in points)
            if any(abs(y) >= 2**53 for y in values):
                raise ValueError("target outside exact integer range")
            rows = tuple(dict(x=x, z=z) for x, z in points)
            return DiscoveryProblem(f"case-{next(ids):08x}", names, rows, values)

        if train is None:
            train = tuple(pool.pop() for _ in range(rng.randint(9, 11)))
        training = split(train)
        test = split(tuple(pool.pop() for _ in range(rng.randint(5, 7))))
        return Task(training, Evidence(test, reference=reference))

    def tensor():
        base = 8*next(blocks)
        grid = tuple(product(range(base, base+4), range(-39, -36)))
        extras = list(product(range(base+4, base+8), range(-36, -33)))
        rng.shuffle(extras)
        k = rng.randint(2, 9)
        return task(lambda x, z: (x*x + k)*(z + k), extras, train=grid)

    def arithmetic():
        return task(gcd, positive)

    offsets = (5, -7, 11, -13)

    def value(level, x, z):
        t = x + 3*z
        for i in range(level):
            t = t*(x if i % 2 == 0 else z) + offsets[i]
        return t

    # Reserve the blind tasks before sampling development and promotion.
    # These use different outer functions from all promotion examples.
    last = generations - 1
    audit = (
        task(lambda x, z: 3*(value(last, x, z)*z)**2 - 7),
        task(lambda x, z: 5*(value(last, x, z) - x)**2 + 23),
        task(lambda x, z: -11*value(last, x, z) + 2),
        task(lambda x, z: 2*value(last//2, x, z)**2 - 19),
        task(lambda x, z: 4*value(0, x, z)**3 - 3*x - 9*z),
        tensor(), arithmetic(), task(lambda x, z: abs(x*z - 3*z + 1)),
        # Cold-solvable tasks expose regressions and the cost of a larger library.
        task(lambda x, z: 7*(x*z)**2 - 13),
        task(lambda x, z: (x+z)**3 + 1),
        task(lambda x, z: 3*(x*x + z)**2 - 7),
    )

    reference = ("add", ("var", "x"), ("mul", ("const", 3), ("var", "z")))
    rounds = []
    for i in range(generations):
        if i:
            raw = ("var", names[(i-1) % 2])
            reference = ("add", ("mul", reference, raw), ("const", offsets[i-1]))
        learn = task(lambda x, z: value(i, x, z), train=first if i == 0 else None,
                     reference=reference)
        control = tensor if i % 2 else arithmetic

        # A polynomial of the map alone could absorb its latest offset.
        # Compose one additional raw axis to require the newly acquired map.
        def next_axis(x, z):
            return value(i, x, z)*(z if i % 2 == 0 else x)

        promotion = [
            task(lambda x, z: next_axis(x, z)**2 + (i+2)*next_axis(x, z) - 5),
            task(lambda x, z: (value(i, x, z) + z)**2 + 2*i + 1),
            control(),
        ]
        if i:
            promotion.append(task(lambda x, z: (i+1)*value(i-1, x, z)**2 + 3))
        rounds.append(Generation((learn, control()), tuple(promotion)))
    return tuple(rounds), audit


def main():
    from scientia_x.representation_evolution import evolve, verify_evolution
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=314159)
    parser.add_argument("--generations", type=int, default=5)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = dataset(args.seed, args.generations)
    run = evolve(*data)
    if args.verify and not verify_evolution(run.archive, run.digest, *data):
        raise SystemExit("experiment replay failed")
    if args.archive:
        print(run.save(args.archive))
    else:
        print(run.to_json())


if __name__ == "__main__":
    main()
