"""One-measurement, integer-domain ambiguity challenge. Exploratory, constructed."""
from __future__ import annotations

from collections import Counter
from itertools import product
import json
from random import Random

from scientia_x.core import Experiment, Hypothesis, HypothesisArchive
from scientia_x.proposers import DiscoveryProblem, evaluate_expression
from scientia_x.verification import verify_polynomial_equivalence
from scientia_x.witness_search import _grid, challenge, design_probe, search, verify


def cases():
    names = ("x", "z", "w")
    x, z, w = (("var", n) for n in names)
    square = ("mul", x, x)
    targets = (x, square, ("mul", square, x), ("add", square, z), ("sub", z, square),
               ("mul", square, z), ("mul", x, z), ("add", x, z), ("mul", x, w),
               ("add", ("mul", x, z), w), ("mul", ("add", x, z), w), ("sub", x, w))
    sets = {"binary": list(product(range(2), repeat=3)),
            "coupled": [(a, a, b) for a, b in product((-1, 0, 1, 2), repeat=2)],
            "axis": [tuple(a if j == i else 0 for j in range(3))
                     for i in range(3) for a in (-2, -1, 1, 2)]}
    for group, points in sets.items():
        rows = tuple(dict(zip(names, row)) for row in points)
        for k, target in enumerate(targets):
            ys = tuple(evaluate_expression(target, x) for x in rows)
            p = DiscoveryProblem(f"{group}-{k}", names, rows, ys)
            yield group, p, target


def entropy_choices(signatures, grid):
    """Use the unmodified repository planner, equal unit costs and exact labels.

    A prior proportional to syntactic multiplicity gives the same information
    gain as assigning equal probability to every surviving tree. Collapse
    copies first to avoid building redundant likelihood tables.
    """
    lookup, experiments = {}, []
    for j, point in enumerate(grid):
        labels = {str(i): str(int(sig[j])) for i, sig in enumerate(signatures)}
        support = sorted(set(labels.values()))
        if len(support) < 2:
            continue
        key = f"probe-{j:04d}"
        likelihoods = {k: {y: float(y == label) for y in support} for k, label in labels.items()}
        experiments.append(Experiment(key, str(point), 1.0, likelihoods))
        lookup[key] = point
    choices = {}
    for mode in ("eig_classes", "eig_trees"):
        weights = list(signatures.values()) if mode == "eig_trees" else [1]*len(signatures)
        archive = HypothesisArchive(Hypothesis(str(i), f"class {i}", w/sum(weights))
                                    for i, w in enumerate(weights))
        try:
            scores = archive.score_experiments(experiments)
        finally:
            archive.ledger.close()
        highest = scores[0].expected_information_gain_bits
        # Resolve floating point ties in grid order, as for minimax.
        winner = min(s.experiment_id for s in scores
                     if highest - s.expected_information_gain_bits <= 1e-12)
        choices[mode] = lookup[winner]
    return choices


def run(*, cube=False):
    totals, results = {}, []
    for group, p, target in cases():
        record = {"case": p.problem_id}
        receipt = search(p).receipt
        allowed = ([dict(zip(p.variable_names, x)) for x in product(range(4), repeat=3)]
                   if cube else None)
        before = design_probe(p, receipt, allowed=allowed)
        if before["status"] == "ONE_POLYNOMIAL_IN_GRAMMAR":
            if verify_polynomial_equivalence(before["representative"], target,
                                             variables=p.variable_names).status != "VERIFIED_EQUIVALENT":
                raise ArithmeticError("incorrect initial equivalence")
            record["status"] = "already_identified"
            results.append(record)
            continue
        if before["status"] != "AMBIGUOUS":
            raise ArithmeticError("unresolved initial design")
        grid = allowed or list(_grid(p.variable_names))
        choices = [x for x in grid if x not in p.train_x]
        plans = {"random": Random("witness-v1-"+p.problem_id).choice(choices),
                 "first_pair": challenge(p, receipt)["input"],
                 "minimax": before["input"]}
        # Score the expectation over the whole uniform unseen grid as well
        # as one seeded draw. Use independent semantic signatures over the
        # full grid to cross-check the project's polynomial normal forms.
        signatures = Counter(tuple(evaluate_expression(t, x) for x in grid) for t in verify(p, receipt))
        plans.update(entropy_choices(signatures, grid))
        if len(signatures) != before["classes"]:
            raise ArithmeticError("grid and normal forms disagree")
        matches, worst = [], []
        for x in choices:
            j = grid.index(x)
            labels = [signature[j] for signature in signatures]
            matches.append(labels.count(evaluate_expression(target, x)))
            worst.append(max(labels.count(y) for y in labels))
        if min(worst) != before["worst_remaining"]:
            raise ArithmeticError("incorrect minimax bound")
        record["uniform_success"] = matches.count(1) / len(matches)
        record["oracle_can_identify"] = 1 in matches
        record.update({"classes": before["classes"], "worst_remaining": before["worst_remaining"],
                       "design_checks": before["design_checks"], "arms": {}})
        for name, row in plans.items():
            # Only after all policies commit is the evaluator consulted.
            value = evaluate_expression(target, row)
            updated = DiscoveryProblem(p.problem_id, p.variable_names,
                                       p.train_x+(row,), p.train_y+(value,))
            answer = design_probe(updated, search(updated).receipt, allowed=allowed)
            if answer["status"] == "ONE_POLYNOMIAL_IN_GRAMMAR":
                if verify_polynomial_equivalence(answer["representative"], target,
                                                 variables=p.variable_names).status != "VERIFIED_EQUIVALENT":
                    raise ArithmeticError("false identification")
                left = 1
            elif answer["status"] == "AMBIGUOUS":
                left = answer["classes"]
            else:
                raise ArithmeticError("incorrect refusal")
            if name == "minimax" and (left > before["worst_remaining"] or
                                      dict(before["partitions"])[int(value)] != left):
                raise ArithmeticError("incorrect partition")
            record["arms"][name] = {"row": row, "remaining": left}
            tally = totals.setdefault(name, {"identified": 0, "remaining": 0, "reduced": 0})
            tally["identified"] += int(left == 1)
            tally["remaining"] += left
            tally["reduced"] += int(left < before["classes"])
        # Further rounds are separate from the single-measurement comparison.
        current, queries = p, []
        while before["status"] == "AMBIGUOUS":
            x = before["input"]
            value = evaluate_expression(target, x)
            queries.append({"input": x, "label": value})
            current = DiscoveryProblem(p.problem_id, p.variable_names,
                                       current.train_x+(x,), current.train_y+(value,))
            answer = design_probe(current, search(current).receipt, allowed=allowed)
            if answer.get("classes", 1) >= before["classes"]:
                raise ArithmeticError("probe did not split the survivors")
            before = answer
        if before["status"] != "ONE_POLYNOMIAL_IN_GRAMMAR" or verify_polynomial_equivalence(
                before["representative"], target, variables=p.variable_names).status != "VERIFIED_EQUIVALENT":
            raise ArithmeticError("unverified final answer")
        record["queries"] = queries
        results.append(record)
    return {"cases": len(results), "ambiguous": sum("classes" in r for r in results),
            "initial_classes_ambiguous_only": sum(r.get("classes", 0) for r in results),
            "uniform_expected_identified": sum(r.get("uniform_success", 0) for r in results),
            "oracle_identifiable_with_one": sum(r.get("oracle_can_identify", 0) for r in results),
            "sequence_lengths": [len(r["queries"]) for r in results if "queries" in r],
            "after_one_measurement": totals, "rows": results}


if __name__ == "__main__":
    print(json.dumps({"simplex": run(), "cube": run(cube=True)}, indent=2))
