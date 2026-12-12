"""Replay reference-free discovery on fixed synthetic tasks with disjoint holdouts.

Run with PYTHONPATH=src python3 scripts/bench_discovery_portfolio.py.
Only the separate source task used to seed the transfer library has a proof.
"""

import json
from itertools import product
from math import exp, sin

from scientia_x import DiscoveryBudget, DiscoveryPortfolio, DiscoveryProblem, PolynomialDiscovery


TRAIN = tuple(product((-3, 0, 2), (-2, 1, 3)))
UNSEEN = tuple(product((-7, -5, 4, 6), repeat=2))


def _trial(case, group, function, train, unseen, budget, *, library=None, tolerance=0.0):
    names = ("x",) if len(train[0]) == 1 else ("w", "z") if library else ("x", "z")

    def problem(points, suffix):
        labels = tuple(function(*point) for point in points)
        if tolerance and suffix == "train":
            labels = tuple(y + 0.002 * sin(17*i + 3) for i, y in enumerate(labels))
        rows = tuple(dict(zip(names, p)) for p in points)
        return DiscoveryProblem(f"{case}-{suffix}", names, rows, labels)

    training = problem(train, "train")
    holdout = problem(unseen, "test")
    if set(train).intersection(unseen):
        raise ValueError("training and holdout overlap")
    queries = set()

    def measure(row):
        point = tuple(row[name] for name in names)
        if point in unseen or point in train or point in queries:
            raise ValueError("held-out or repeated query")
        if max(map(abs, point)) > budget.max_coordinate or len(queries) >= budget.max_queries:
            raise ValueError("measurement exceeds budget")
        queries.add(point)
        return function(*point)

    oracle = measure if group in ("sparse", "grid") else None
    result = DiscoveryPortfolio(library=library).solve(
        training, holdout, budget=budget, tolerance=tolerance, oracle=oracle)
    if result.queries != len(queries):
        raise ValueError("inconsistent acquisition accounting")
    record = dict(id=case, group=group, status=result.status, strategy=result.strategy,
                  family=result.family, queries=result.queries, max_error=result.max_error,
                  tolerance=tolerance, holdout_rows=len(unseen), training_rows=len(train))
    if library is not None:
        cold = DiscoveryPortfolio().solve(training, holdout, budget=budget, tolerance=tolerance)
        record.update(cold_status=cold.status, cold_queries=cold.queries)
    return record


def benchmark():
    results = []
    for case, fn in (
        ("interaction", lambda x, z: 7*x**3*z - 3*z**4 + 11),
        ("signed", lambda x, z: x*z**5 - 9*x**2 + 5*z - 17),
        ("mixed", lambda x, z: 4*x**6 - 5*x**2*z**2 + 13),
    ):
        results.append(_trial(case, "sparse", fn, ((0, 0),), UNSEEN, DiscoveryBudget()))
    for degree in (3, 4, 5):
        def surface(x, z, d=degree):
            return (x - 2*z)**d + 3*x*z + 11

        budget = DiscoveryBudget(max_degree=degree, max_coordinate=(degree + 1)//2, max_queries=21)
        results.append(_trial(f"surface-{degree}", "grid", surface, ((0, 0),), UNSEEN, budget))
    passive = DiscoveryBudget(max_queries=0)
    for case, fn in (
        ("offset", lambda x, z: x*z + 1),
        ("difference", lambda x, z: x*x - z),
        ("sum", lambda x, z: x + z*z),
    ):
        results.append(_trial(case, "residual", fn, TRAIN, UNSEEN, passive))
    train = tuple((i/10,) for i in range(-20, 21))
    unseen = tuple(((i + 0.5)/10,) for i in range(-22, 22))
    for case, fn in (
        ("ratio", lambda x: (1.3 - 1.7*x)/(1 + 0.2*x)),
        ("wave", lambda x: 2.8*sin(2*x - 0.5) + 1.1),
        ("decay", lambda x: 0.7*exp(-x) - 0.9),
    ):
        results.append(_trial(case, "scientific", fn, train, unseen, passive, tolerance=0.02))

    def op(x):
        return x**3 + 7*x

    library = PolynomialDiscovery()
    x = ("var", "x")
    ref = ("add", ("mul", ("mul", x, x), x), ("mul", ("const", 7), x))
    seed = DiscoveryProblem("source", ("x",), ({"x": -2},), (op(-2),))
    source = library.solve_sparse(seed, oracle=lambda r: op(r["x"]), reference=ref, max_terms=2)
    if source.status != "VERIFIED_EQUIVALENT" or not library.operations:
        raise ValueError("source operation was not certified")
    for case, fn in (
        ("weighted", lambda w, z: w * op(z)),
        ("translated", lambda w, z: op(z) + w),
        ("reversed", lambda w, z: z - op(w)),
    ):
        results.append(_trial(case, "transfer", fn, TRAIN, UNSEEN, passive, library=library))

    # Test the same proved polynomial as a feature in unseen function families.
    # Training labels are noisy and the coefficients must be learned anew.
    domain = tuple((i/40,) for i in range(-20, 21))
    audit = tuple(((i + 0.5)/40,) for i in range(-22, 22))
    for case, fn in (
        ("transfer-ratio", lambda x: (2 - op(x))/(1 + 0.12*op(x))),
        ("transfer-wave", lambda x: 1.4*sin(op(x) + 0.3) - 0.2),
        ("transfer-exp", lambda x: 0.8*exp(op(x)) + 1.3),
    ):
        results.append(_trial(case, "transfer", fn, domain, audit, passive,
                              library=library, tolerance=0.01))

    def counts(rows):
        return dict(targets=len(rows), validated=sum(r["status"] == "VALIDATED" for r in rows),
                    queries=sum(r["queries"] for r in rows))

    groups = {g: counts([r for r in results if r["group"] == g])
              for g in sorted({r["group"] for r in results})}
    source_queries = sum(o.kind == "experiment" for o in source.observations)
    return dict(**counts(results), groups=groups, results=results,
                source=dict(status=source.status, queries=source_queries))


if __name__ == "__main__":
    print(json.dumps(benchmark(), allow_nan=False, indent=2))
