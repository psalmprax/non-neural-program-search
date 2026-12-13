"""Compare adaptive and frozen ranking proposals on paired synthetic tasks."""

import argparse
from itertools import count
import json
from math import cos, exp, sin
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, ScienceOptions
from scientia_x.self_improvement import Generation, Task, evolve


def _splits(seed, generations):
    rng = Random(seed)
    ids = count()
    coordinates = list(range(-18000, 18001))
    rng.shuffle(coordinates)

    def task(width, depth):
        names = ("x", "z")[:width]
        # Consume every coordinate at most once, even across different tasks.
        rows = tuple({n: coordinates.pop()/10000 for n in names} for _ in range(36))
        scale = rng.choice((-1, 1)) * rng.uniform(0.5, 2)
        offset = rng.uniform(-1, 1)
        trend = rng.choice((0, rng.uniform(-1.5, 1.5)))
        first = rng.choice((abs, sin, exp, lambda x: x*x))
        pair = rng.choice((lambda x, z: x*z, lambda x, z: x-z, lambda x, z: x+z))
        middle = rng.choice((abs, sin, lambda x: x*x)) if depth == 3 else lambda x: x
        last = rng.choice((sin, cos, lambda x: exp(-x)))

        def target(row):
            x = row["x"]
            inner = first(x) if width == 1 else pair(x, row["z"])
            return offset + scale*last(middle(inner)) + trend*x

        ys = tuple(map(target, rows))
        index = next(ids)
        train = DiscoveryProblem(f"train-{index}", names, rows[:24], ys[:24])
        test = DiscoveryProblem(f"test-{index}", names, rows[24:], ys[24:])
        return Task(train, Evidence(test, tolerance=1e-7))

    def batch():
        depth = rng.choice((2, 3))
        return task(1, depth), task(2, 5 - depth)

    # Fix the audit before drawing any generations so its distribution and
    # examples stay unchanged when the generation cap changes.
    audit = tuple(task(width, depth) for depth in (2, 3) for width in (1, 2))
    return tuple(Generation(batch(), batch()) for _ in range(generations)), audit


def run(seed=314159, generations=2, archive_dir=None):
    if not 1 <= generations <= 10:
        raise ValueError("expected 1 to 10 generations")
    rounds, audit = _splits(seed, generations)
    budget = DiscoveryBudget(max_models=10, max_queries=0)
    options = ScienceOptions(seed=seed, folds=2, max_models=10, max_features=112, max_depth=3)
    report = dict(seed=seed, generations=generations, proposals=3, max_queries=budget.max_queries,
                  max_models=budget.max_models, max_features=options.max_features,
                  max_depth=options.max_depth, folds=options.folds)
    if archive_dir is not None:
        archive_dir.mkdir(parents=True, exist_ok=False)
    for arm, adaptive in (("frozen", False), ("adaptive", True)):
        result = evolve(rounds, audit, budget=budget, options=options, proposals=3,
                        seed=seed, adaptive=adaptive)
        if archive_dir is not None:
            (archive_dir / f"{arm}.json").write_text(result.to_json(), encoding="utf-8")
        history = [dict(generation=row["generation"], promoted=row["promoted"], rule=row["rule"],
                        mutations=[p["edit"] for p in row["proposals"]],
                        wins=row["promotion"]["wins"], losses=row["promotion"]["losses"])
                   for row in result.history]
        report[arm] = dict(rule=result.rule, history=history, audit=result.audit,
                           trials=result.trials, cpu_us=result.cpu_us, wall_us=result.wall_us,
                           digest=result.digest)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=314159)
    parser.add_argument("--generations", type=int, choices=range(1, 11), default=2)
    parser.add_argument("--archive-dir", type=Path, help="new directory for replayable runs")
    args = parser.parse_args()
    print(json.dumps(run(args.seed, args.generations, args.archive_dir), sort_keys=True))
