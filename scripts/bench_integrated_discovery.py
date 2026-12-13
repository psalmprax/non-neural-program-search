"""Paired development controls using the stage portfolio and PR #40 worker.

Each arm sees identical evidence, a fresh cache, and no active oracle. Search
work units differ. End-to-end time includes process and grader startup.
"""

from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns

from scientia_x import (
    DiscoveryBudget, DiscoveryPortfolio, DiscoveryProblem, ResidualEngine, SealedHoldout,
)


CASES = (
    ("offset", lambda x, z: x*z + 1),
    ("difference", lambda x, z: x*x - z),
    ("interaction", lambda x, z: x*z + z),
    ("quartic", lambda x, z: x**4),
    ("mixed", lambda x, z: x*x*z*z),
    ("cubic", lambda x, z: x**3 - z),
    ("cached_powers", lambda x, z: x**5 + z**5),
    ("unsupported", lambda x, z: abs(x-z)),
)


def _problem(name, fn, points):
    rows = tuple(dict(x=x, z=z) for x, z in points)
    return DiscoveryProblem(name, ("x", "z"), rows, tuple(fn(**r) for r in rows))


def benchmark():
    records = []
    arms = ("stage", "pr40", "combined")
    for (name, fn), cached in product(CASES, (False, True)):
        # Compare both regular grids and grids with cached geometric probes.
        inputs = tuple(product(range(-2, 3), repeat=2))
        if cached:
            inputs += ((2, 3), (4, 9), (8, 27))
        train = _problem(name, fn, inputs)
        test = _problem(name, fn, product((-5, -3, 3, 5), repeat=2))
        for arm in arms:
            start = monotonic_ns()
            with TemporaryDirectory() as tmp, SealedHoldout(test) as grader:
                worker = None if arm == "stage" else ResidualEngine(Path(tmp))
                result = DiscoveryPortfolio(residual_engine=worker).solve(
                    train, grader, strategies=("metered",) if arm == "pr40" else None,
                    budget=DiscoveryBudget(max_terms=2, max_queries=0))
                receipt = result.worker
                valid = result.status == "VALIDATED"
                if valid and not (result.validation and result.max_error == 0):
                    raise AssertionError("missing exact validation")
                if not valid and result.program is not None:
                    raise AssertionError("rejected candidate leaked")
                records.append(dict(
                    case=name, arm=arm, cached=cached, training_rows=len(inputs),
                    status=result.status, validated=valid,
                    strategy=result.strategy, queries=result.queries,
                    elapsed_us=(monotonic_ns() - start)//1000,
                    worker_cpu_us=receipt.cpu_us if receipt else 0,
                    worker_work=receipt.work_used if receipt else 0,
                    worker_peak_kib=receipt.peak_rss_kib if receipt else 0,
                    submission=result.validation.submission if result.validation else None))
    counts = {arm: sum(r["validated"] for r in records if r["arm"] == arm) for arm in arms}
    return dict(validated=counts, cases=len(CASES)*2, holdout_rows=16,
                results=records)


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
