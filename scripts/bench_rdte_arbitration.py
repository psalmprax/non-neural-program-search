"""Pair initial, specialist-only and guarded policies on fresh integer tasks."""

import argparse
from dataclasses import asdict
from itertools import product
import json
from math import gcd
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from bench_representation_evolution import dataset
from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
from scientia_x.representation_evolution import Policy, evolve
from scientia_x.self_improvement import Task, _cpu


SEEDS = (16382, 19576, 731929)
FAMILIES = {
    "sum": lambda x, z: x + z,
    "product_plus_one": lambda x, z: x*z + 1,
    "square_add": lambda x, z: x*x + z,
    "cube_add": lambda x, z: x**3 + z,
    "product": lambda x, z: x*z,
    "gcd": gcd,
}


def cases(seed):
    """Disjoint per seed. The evolution fixture uses separate coordinate bands."""
    rng = Random(seed)
    pool = list(product(range(15, 50), range(17, 49)))
    rng.shuffle(pool)

    def task(name, function, points, shift=0):
        def split(tag, rows, offset):
            return DiscoveryProblem(f"{seed}-{name}-{tag}", ("x", "z"),
                                    tuple(dict(x=x, z=z) for x, z in rows),
                                    tuple(function(*p) + offset for p in rows))

        return Task(split("train", points[:12], 0), Evidence(split("test", points[12:], shift)))

    for domain in ("signed", "positive"):
        for label, fn in FAMILIES.items():
            points = [pool.pop() for _ in range(22)]
            if domain == "signed":
                points = [(-x if i % 2 else x, z) for i, (x, z) in enumerate(points)]
            yield "transfer", task(f"{domain}-{label}", fn, points)
    # Rank three exceeds the default tensor cap even on this complete grid.
    grid = list(product(rng.sample(range(60, 75), 4), rng.sample(range(65, 80), 3)))
    yield "grid", task("grid", lambda x, z: (x+z)**2, grid + [pool.pop() for _ in range(10)])
    # A perfect specialist training fit must still face the changed labels.
    yield "shift", task("shift", FAMILIES["product"], [pool.pop() for _ in range(22)], 1)


def _trial(arm, policy, task, budget):
    problem, evidence = task.training, task.evidence
    start = _cpu()
    if arm == "unguarded":
        route = policy.choose(problem)
        options = {"edits": list(policy.edits)} if route == "rdte" else {}
        report = discover(problem, budget, evidence, strategy=route,
                          library=policy._library(), options=options)
    else:
        report = policy.solve(problem, budget, evidence)
    cpu = _cpu() - start
    if report.queries or report.status not in {"VALIDATED", "VALIDATION_FAILED", "UNSUPPORTED",
                                               "NO_FIT", "UNRESOLVED_BUDGET"}:
        raise RuntimeError(f"{arm} {problem.problem_id}: {report.status}, {report.queries} queries")
    if report.status == "VALIDATED" and not replay(
            problem, evidence, report.certificate, report.digest, library=policy._library()):
        raise RuntimeError(f"{arm} {problem.problem_id}: validation replay failed")
    return report, cpu


def run(seeds=SEEDS):
    seeds = tuple(seeds)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("expected distinct seeds")
    budget = DiscoveryBudget(max_queries=0)
    start = _cpu()
    policy = evolve(*dataset(), budget=budget).policy
    training_cpu = _cpu() - start
    policies = {"initial": Policy(), "unguarded": policy, "guarded": policy}
    arms = {name: dict(solved=0, total=12*len(seeds), wins=0, losses=0, grid_solved=0,
                       shift_rejected=0, replayed=0, queries=0, cpu_us=0) for name in policies}
    rows = []
    for seed in seeds:
        for kind, task in cases(seed):
            row = dict(task=task.training.problem_id, kind=kind)
            for name, current in policies.items():
                report, cpu = _trial(name, current, task, budget)
                arm = arms[name]
                row[name] = report.status
                if name == "guarded":
                    row["guard_trace"] = [s for s, _ in report.trace
                                          if s in {"rdte", "tensor_factorization", "prime_exponents",
                                                   "signed_divisors"}]
                passed = report.status == "VALIDATED"
                arm["replayed"] += passed
                arm["cpu_us"] += cpu
                arm["queries"] += report.queries
                if kind == "transfer":
                    initial = row["initial"] == "VALIDATED"
                    arm["solved"] += passed
                    arm["wins"] += passed and not initial
                    arm["losses"] += initial and not passed
                elif kind == "grid":
                    arm["grid_solved"] += passed
                else:
                    arm["shift_rejected"] += report.status == "VALIDATION_FAILED"
            rows.append(row)
    return dict(seeds=list(seeds), budget=asdict(budget), training_cpu_us=training_cpu,
                comparison="transfer cases paired against initial, grid and shift scored separately",
                cpu_scope="solve including policy setup and controls, excluding replay",
                training_rows=12, holdout_rows=10, arms=arms, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, nargs="+", default=SEEDS)
    print(json.dumps(run(parser.parse_args().seed), sort_keys=True))
