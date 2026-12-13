"""Paired cold-start discovery on seeded synthetic compositions and a noise control."""

import argparse
from collections import Counter
import json
from math import exp, sin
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


def run(seed=314159):
    budget = DiscoveryBudget(max_models=48, max_queries=0)
    cases = []
    arms = {"legacy": False, "autonomous": True}
    for family, train, evidence in _tasks(seed):
        case = {"family": family}
        for arm, invent in arms.items():
            report = discover(train, budget, evidence, options=dict(folds=3, seed=seed, invent=invent))
            accepted = report.status == "VALIDATED"
            checked = accepted and replay(train, evidence, report.certificate, report.digest)
            if report.queries or accepted != checked:
                raise RuntimeError(f"Budget or replay failure for {arm} on {family}")
            # Only validated reports expose the feature count. The paired
            # model caps do not imply equal computational work.
            screened = report.candidate["parameters"].get("features_screened", 0) if checked else None
            case[arm] = dict(status=report.status, queries=report.queries, replayed=checked,
                             features_screened=screened)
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
    print(json.dumps(run(parser.parse_args().seed), sort_keys=True))
