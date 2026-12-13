"""Paired cold-start discovery on seeded synthetic compositions and a noise control."""

import argparse
from collections import Counter
import json
from math import cos, exp, sin
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay


def _tasks(seed):
    rng = Random(seed)
    # These generators and their names stay outside the discovery inputs.
    families = (
        ("sin", lambda x, z, k: sin(x)),
        ("abs_sin", lambda x, z, k: abs(sin(x))),
        ("sin_exp", lambda x, z, k: sin(exp(x))),
        ("exp_abs", lambda x, z, k: exp(abs(x))),
        ("exp_square", lambda x, z, k: exp(x*x)),
        ("sin_square", lambda x, z, k: sin(x*x)),
        ("square_sin", lambda x, z, k: sin(x)**2),
        ("abs_plus_trend", lambda x, z, k: abs(x) + k*x),
        ("sin_minus_trend", lambda x, z, k: sin(x) - k*x),
        ("additive_two_inputs", lambda x, z, k: sin(x) + k*exp(z)),
        ("noise", lambda x, z, k: rng.gauss(0, 1)),
    )
    for i, (family, law) in enumerate(families):
        scale = rng.choice((-1, 1)) * rng.uniform(0.5, 2)
        offset, k = rng.uniform(-1, 1), rng.uniform(0.4, 1.8)
        names = ("x", "z") if family == "additive_two_inputs" else ("x",)
        # Draw without replacement so the two splits never share a point.
        columns = [rng.sample(range(-16384, 16385), 60) for _ in names]
        rows = tuple(dict(zip(names, (v / 10000 for v in point))) for point in zip(*columns))
        ys = tuple(offset + scale*law(row["x"], row.get("z"), k) for row in rows)
        train = DiscoveryProblem(f"train-{i}", names, rows[:36], ys[:36])
        test = DiscoveryProblem(f"test-{i}", names, rows[36:], ys[36:])
        yield family, train, Evidence(test, tolerance=1e-7)


def _trial(train, evidence, budget, **options):
    report = discover(train, budget, evidence, options=options)
    if report.queries or report.status not in {"VALIDATED", "VALIDATION_FAILED"}:
        raise RuntimeError(f"Unexpected result on {train.problem_id} with {options}: {report.status}")
    accepted = report.status == "VALIDATED"
    if accepted and not replay(train, evidence, report.certificate, report.digest):
        raise RuntimeError(f"Replay failure on {train.problem_id}")
    # Rejected candidates do not expose their terms or screening counts.
    screened = report.candidate["parameters"].get("features_screened", 0) if accepted else None
    return dict(status=report.status, queries=report.queries, replayed=accepted,
                features_screened=screened)


def compare_rankings(seed):
    """Compare two feature orderings with the same depth and screening cap."""
    rng = Random(seed)
    unary = (abs, sin, cos, lambda x: x*x, lambda x: exp(-x*x))
    budget = DiscoveryBudget(max_models=32, max_queries=0)
    cases = []
    for k in range(40):
        family = "nested" if k < 20 else "additive"
        a, b, c = (rng.uniform(0.3, 1.9) for _ in range(3))
        f, g = rng.choices(unary, k=2)

        def sample(n):
            xs = [dict(x=rng.uniform(-1.7, 1.7), z=rng.uniform(-1.7, 1.7)) for _ in range(n)]
            if family == "nested":
                ys = [a*f(g(r["x"] - r["z"])) + c for r in xs]
            else:
                ys = [a*f(r["x"]) + b*g(r["z"]) + c for r in xs]
            return DiscoveryProblem(str(k), ("x", "z"), xs, ys)

        train, evidence = sample(48), Evidence(sample(80), tolerance=1e-7)
        case = dict(family=family, index=k)
        for ranking in ("linear", "hybrid"):
            case[ranking] = _trial(train, evidence, budget, folds=3, seed=k, ranking=ranking,
                                   max_depth=5, max_features=1024)
        cases.append(case)
    return dict(seed=seed, max_models=budget.max_models, max_queries=budget.max_queries,
                max_features=1024, max_depth=5, train_points=48, test_points=80,
                validated={r: sum(row[r]["replayed"] for row in cases) for r in ("linear", "hybrid")},
                cases=cases)


def run(seed=314159):
    budget = DiscoveryBudget(max_models=48, max_queries=0)
    cases = []
    arms = {"legacy": False, "autonomous": True}
    for family, train, evidence in _tasks(seed):
        case = {"family": family}
        for arm, invent in arms.items():
            case[arm] = _trial(train, evidence, budget, folds=3, seed=seed, invent=invent)
        cases.append(case)

    summary = {}
    for arm in arms:
        results = [case[arm] for case in cases if case["family"] != "noise"]
        statuses = Counter(r["status"] for r in results)
        summary[arm] = dict(targets=len(results), validated=statuses["VALIDATED"],
                            replayed=sum(r["replayed"] for r in results), statuses=dict(statuses),
                            queries=sum(c[arm]["queries"] for c in cases),
                            noise_accepted=any(c[arm]["replayed"] for c in cases if c["family"] == "noise"))
    return dict(seed=seed, max_models=budget.max_models, max_queries=budget.max_queries,
                comparison="Same model and query caps. Autonomous fitting also screens features.",
                folds=3, train_points=36, test_points=24, tolerance=1e-7, summary=summary, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=314159)
    parser.add_argument("--ranking", action="store_true", help="compare two-variable feature rankings")
    args = parser.parse_args()
    print(json.dumps((compare_rankings if args.ranking else run)(args.seed), sort_keys=True))
