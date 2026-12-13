"""Replay sparse integer targets with shared evidence. Run with PYTHONPATH=src.

Enumeration and sparse recovery see the same nine labels. Active recovery starts
with one and pays for additional labels. Each trial starts with an empty library.
The grammars and units of work differ, so attempts are specific to each solver.
"""

from functools import reduce
from itertools import product
import json
from math import prod
from time import process_time

from scientia_x import DiscoveryProblem, PolynomialDiscovery


NAMES = ("x", "z", "w")
SEED = (dict(zip(NAMES, (-1, 2, -3))),)
SHARED = SEED + tuple({n: p**k for n, p in zip(NAMES, (2, 3, 5))} for k in range(8))
HELDOUT = tuple(dict(zip(NAMES, xs)) for xs in product((-2, 0, 3), repeat=3))
LIMITS = {
    "enumeration": dict(max_nodes=9, budget=4096),
    "sparse": dict(max_terms=4, max_degree=12, max_queries=8),
}
# (integer coefficient, product of variables). Include cancellations at k=0.
TARGETS = (
    ((1, "x"),),
    ((1, "x"), (-1, "z")),
    ((1, "zw"),),
    ((1, "xx"), (1, "")),
    ((1, "xz"), (-1, "w")),
    ((1, "xzw"),),
    ((7, "xxz"), (-3, "www"), (11, "")),
    ((-13, "xz"), (13, "zw")),
    ((1, "xxxxxxx"), (-1, "x")),
    ((1, "xxxzz"), (1, "ww"), (-2, "")),
    ((-5, "zzz"), (9, "xx"), (-1, "w"), (6, "")),
    ((2, "xxzw"), (-3, "xww"), (4, "zz"), (-3, "")),
)


def trial(index, terms, mode):
    def value(row):
        return sum(c * prod(row[v] for v in factors) for c, factors in terms)

    def monomial(c, factors):
        return reduce(lambda a, v: ("mul", a, ("var", v)), factors, ("const", c))

    reference = reduce(lambda a, b: ("add", a, b), (monomial(*t) for t in terms))
    rows = SEED if mode == "active" else SHARED
    labels = tuple(map(value, rows))
    if any(abs(y) >= 2**53 for y in labels):
        raise ValueError("training label exceeds the supported integer range")
    problem = DiscoveryProblem(f"case-{index}", NAMES, rows, labels)
    queries = 0

    def oracle(row):
        nonlocal queries
        queries += 1
        return value(row)

    search = PolynomialDiscovery()
    start = process_time()
    if mode == "enumeration":
        result = search.solve(problem, reference=reference, **LIMITS["enumeration"])
    else:
        result = search.solve_sparse(problem, oracle=oracle, reference=reference, **LIMITS["sparse"])
    elapsed = process_time() - start
    passed = result.program is not None and all(result.evaluate(r) == value(r) for r in HELDOUT)
    return dict(status=result.status, attempts=result.attempts, queries=queries,
                heldout_passed=passed, cpu_seconds=elapsed)


def benchmark():
    modes = ("enumeration", "sparse", "active")
    results = [
        {"terms": terms, **{m: trial(i, terms, m) for m in modes}}
        for i, terms in enumerate(TARGETS)
    ]
    verified = {
        m: sum(r[m]["status"] == "VERIFIED_EQUIVALENT" and r[m]["heldout_passed"]
               for r in results)
        for m in modes
    }
    return dict(targets=len(results), limits=LIMITS, shared_rows=len(SHARED),
                active_initial_rows=len(SEED), heldout_rows=len(HELDOUT),
                verified=verified, results=results)


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
