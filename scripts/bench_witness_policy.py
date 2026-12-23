"""Can two permitted measurements separate every remaining polynomial?"""
import argparse
from itertools import product
import json

from axiom_gtc.adaptive_design import solve_two, next_action
from bench_witness_design import cases
from scientia_x.proposers import evaluate_expression
from scientia_x.witness_search import _grid, design_probe, verify, search


def run(plan):
    records = []
    for _, task, _ in cases():
        receipt = search(task).receipt
        found = design_probe(task, receipt)
        if found["status"] == "ONE_POLYNOMIAL_IN_GRAMMAR":
            continue
        trees = verify(task, receipt)
        for label, grid in (("simplex", list(_grid(task.variable_names))),
                            ("cube", [dict(zip(task.variable_names, x))
                                      for x in product(range(4), repeat=3)])):
            signatures = sorted({tuple(int(evaluate_expression(t, x)) for x in grid) for t in trees})
            if len(signatures) != found["classes"]:
                raise ArithmeticError("grid and polynomial normal forms disagree")
            table = list(zip(*signatures))
            out = solve_two(table, [0]*len(grid), plan=plan)
            # Replay every possible answer, including those from programs
            # other than the synthetic source. Recompute the full feasible
            # first-action set without a scoring kernel.
            choices = []
            for j, row in enumerate(table):
                groups = [[i for i,v in enumerate(row) if v == label] for label in sorted(set(row))]
                if all(any(len({trial[i] for i in g}) == len(g) for trial in table) for g in groups):
                    choices.append(j)
            if choices != out["valid_first"]:
                raise ArithmeticError("incorrect feasibility claim")
            first = out["first"]
            worst = None
            if first is not None:
                worst = 1
                for i, sig in enumerate(signatures):
                    live = [k for k, s in enumerate(signatures) if s[first] == sig[first]]
                    j = next_action(out, live)
                    if j is not None:
                        live = [k for k in live if signatures[k][j] == sig[j]]
                        worst = 2
                    if live != [i]:
                        raise ArithmeticError("incorrect contingent identification")
            records.append(dict(case=task.problem_id, grid=label, classes=len(signatures),
                                worst=worst, possible_first=len(choices),
                                first=first, branches=out["branches"]))
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", default="cpu")
    print(json.dumps(run(parser.parse_args().plan), indent=2))
