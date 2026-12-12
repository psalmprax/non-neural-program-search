"""Compare verified top proposals at equal static work limits. Run with PYTHONPATH=src."""

from itertools import product
import json

from scientia_x import (
    DiscoveryProblem,
    ExhaustiveExpressionProposer,
    ResidualExpressionProposer,
    evaluate_expression,
    verify_polynomial_equivalence,
)


VARIABLES = ("x", "y")
ROWS = tuple({"x": x, "y": y} for x, y in product(range(-2, 3), repeat=2))
WORK_LIMITS = (1250, 2500, 3750, 5000, 7500, 12500, 25000)
BUDGET = 2000


def problem(name, values):
    return DiscoveryProblem(name, VARIABLES, ROWS, values, target_name="z")


def benchmark():
    baseline = ExhaustiveExpressionProposer(operators=("add", "sub", "mul"))
    residual = ResidualExpressionProposer()
    index = baseline.propose(problem("index", (0,) * len(ROWS)), budget=BUDGET, seed=1)
    if index.stop_reason != "search_space_exhausted":
        raise RuntimeError("Reference grammar was truncated")
    # Each variable has degree at most three. Five distinct values per axis
    # suffice to distinguish these polynomials on the Cartesian product.
    targets = {}
    for c in index.candidates:
        values = tuple(evaluate_expression(c.program, row) for row in ROWS)
        targets.setdefault(values, c.program)

    results = []
    for limit in WORK_LIMITS:
        solved = [set(), set()]
        for i, (values, reference) in enumerate(targets.items()):
            task = problem(f"poly-{i}", values)
            for proposer, successes in zip((baseline, residual), solved):
                batch = proposer.propose(task, seed=1, budget=BUDGET, work_budget=limit)
                if not batch.candidates:
                    continue
                verdict = verify_polynomial_equivalence(
                    batch.candidates[0].program, reference, variables=VARIABLES,
                )
                if verdict.status == "VERIFIED_EQUIVALENT":
                    successes.add(i)
        exhaustive, inverse = solved
        results.append({
            "work_budget": limit,
            "exhaustive": len(exhaustive),
            "residual": len(inverse),
            "exhaustive_only": len(exhaustive - inverse),
            "residual_only": len(inverse - exhaustive),
        })
    return {"targets": len(targets), "rows": len(ROWS), "evaluation_budget": BUDGET, "results": results}


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
