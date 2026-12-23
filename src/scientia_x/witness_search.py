"""Experimental witness-guided screening for SCIENTIA-X integer problems.

Memory affects example order only. A complete run returns the exact fit set
in a finite grammar. Verify the receipt before consuming a result. The
budget here counts candidate/row comparisons, not ProposalBatch work.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
from itertools import combinations_with_replacement
import json

import numpy as np

from .proposers import (DiscoveryProblem, _exact_size_expressions, _leaf_nodes,
                        evaluate_expression)
from .verification import verify_polynomial_equivalence
from .witness_kernel import PLANS, pack, screen, first_failure
from .witness_memory import Memory, keys, transition

VERSION = "scientia-witness-v1"
CONSTANTS = (-1, 0, 1)
OPS = ("add", "sub", "mul")
POLICIES = ("input", "random", "magnitude", "diversity", "predict", "bandit")


@dataclass(frozen=True)
class Space:
    trees: tuple
    words: np.ndarray
    groups: np.ndarray


@lru_cache(maxsize=8)
def _space(names):
    dummy = DiscoveryProblem("grammar", names, (dict.fromkeys(names, 0),), (0,),
                             target_name=next("goal" + str(i) for i in range(10)
                                              if "goal" + str(i) not in names))
    slots = {leaf: i for i, leaf in enumerate(_leaf_nodes(dummy, CONSTANTS))}
    trees = tuple(t for group in _exact_size_expressions(dummy, CONSTANTS, OPS, 5)
                  for t in group)
    words = np.array([pack(t, slots) for t in trees], dtype=np.uint32)
    groups = np.array([OPS.index(t[0]) + 1 if t[0] in OPS else 0 for t in trees])
    words.flags.writeable = groups.flags.writeable = False
    return Space(trees, words, groups)


def _inputs(problem):
    if not isinstance(problem, DiscoveryProblem):
        raise TypeError("expected a DiscoveryProblem")
    names = problem.variable_names
    n, d = len(problem.train_y), len(names)
    if not 1 <= d <= 8 or not 1 <= n <= 256 or any(
            not name.isidentifier() or len(name) > 64 for name in names):
        raise ValueError("use 1..8 identifier variables and 1..256 examples")
    x = np.asarray([[row[k] for k in names] for row in problem.train_x])
    y = np.asarray(problem.train_y)
    if (np.max(np.abs(x)) > 1024 or np.max(np.abs(y)) > 2**40
            or not np.array_equal(x, np.trunc(x)) or not np.array_equal(y, np.trunc(y))):
        raise ValueError("bounded integer data required")
    rows = np.zeros((n, 16), dtype=np.int64)
    rows[:, :d], rows[:, d:d+3] = x, CONSTANTS
    binding = json.dumps([VERSION, names, x.tolist(), y.tolist()], separators=(",", ":"))
    return _space(names), rows, y.astype(np.int64), hashlib.sha256(binding.encode()).hexdigest()


@dataclass(frozen=True)
class Receipt:
    problem_digest: str
    order: tuple[int, ...]
    # One row index per refuted tree. -1 denotes a surviving candidate.
    witnesses: tuple[int, ...]
    checks: int
    complete: bool


@dataclass(frozen=True)
class Result:
    receipt: Receipt
    predictions: tuple  # step, chosen row, predicted and actual transition
    writes: int


def _counts(space, ids):
    return np.bincount(space.groups[ids], minlength=4)


def search(problem, *, policy="input", memory=None, adapt=False, plan="numpy",
           max_checks=None, seed=0, decisions=3, fuse=False):
    """Screen a full live set per step. No mutation of the caller's memory.

    After 'decisions' selected probes use the remaining rows in input order.
    A budget interruption leaves all remaining hypotheses unresolved.
    If fuse is set, run the static suffix in a single launch whenever the
    remaining budget permits the worst-case cost.
    """
    if (policy not in POLICIES or plan not in PLANS or type(adapt) is not bool or type(fuse) is not bool
            or type(decisions) is not int or not 0 <= decisions <= 256
            or (max_checks is not None and (type(max_checks) is not int or max_checks < 0))):
        raise ValueError("invalid search options")
    predictive = policy in ("predict", "bandit")
    if predictive and not isinstance(memory, Memory):
        raise ValueError("supply a trained or cold Memory")
    if adapt and not predictive:
        raise ValueError("adaptation requires a predictive policy")
    local = memory.fork() if adapt else memory
    space, rows, y, digest = _inputs(problem)
    ids = np.arange(len(space.trees))
    witnesses = np.full(ids.size, -1, dtype=int)
    remaining = list(range(len(y)))
    x = rows[:, :len(problem.variable_names)]
    if policy == "random":
        np.random.default_rng(seed).shuffle(remaining)
    elif policy == "magnitude":
        remaining.sort(key=lambda i: -abs(int(y[i])))
    elif policy == "diversity":
        remaining.sort(key=lambda i: (-len(set(x[i])), -int(np.abs(x[i]).sum())))
    checks = 0
    order, trace = [], []
    while remaining and ids.size:
        if max_checks is not None and checks + ids.size > max_checks:
            break
        guided = predictive and len(order) < decisions
        if fuse and not guided and (max_checks is None or checks + len(remaining)*ids.size <= max_checks):
            failures = first_failure(space.words[ids], rows[remaining], y[remaining], plan)
            steps = np.where(failures == 0, len(remaining), failures)
            checks += int(steps.sum())
            order.extend(remaining[:int(steps.max())])
            reject = failures != 0
            witnesses[ids[reject]] = np.asarray(remaining)[failures[reject]-1]
            remaining.clear()
            break
        if guided:
            counts = _counts(space, ids)
            features = keys(x[remaining], y[remaining], counts)
            index = int(np.argmax(local.scores(features, counts, bandit=policy == "bandit")))
            key = features[index]
            prediction = local.predict(key)[:4].tolist()
        else:
            index = 0
        row = remaining.pop(index)
        order.append(row)
        checks += int(ids.size)
        matched = screen(space.words[ids], rows[row], int(y[row]), plan)
        witnesses[ids[~matched]] = row
        ids = ids[matched]
        if guided:
            after = _counts(space, ids)
            trace.append((len(order), row, tuple(prediction), tuple(transition(counts, after).tolist())))
            if adapt:
                local.observe(key, counts, after)
    return Result(Receipt(digest, tuple(order), tuple(witnesses.tolist()), checks,
                          not remaining or ids.size == 0), tuple(trace), len(trace) if adapt else 0)


def verify(problem, receipt):
    """Replay the claimed order with the original scalar interpreter.

    Return the surviving ASTs for a complete, verified run only. Does not
    rely on the kernel, the learned scores, or the branch's timing data.
    """
    space, _, _, digest = _inputs(problem)
    n = len(problem.train_y)
    if (type(receipt) is not Receipt or receipt.problem_digest != digest
            or type(receipt.checks) is not int or receipt.complete is not True
            or type(receipt.order) is not tuple or len(receipt.order) > n
            or any(type(i) is not int or not 0 <= i < n for i in receipt.order)
            or len(set(receipt.order)) != len(receipt.order)
            or type(receipt.witnesses) is not tuple or len(receipt.witnesses) != len(space.trees)):
        raise ValueError("invalid, incomplete or misbound receipt")
    checks, longest, survivors = 0, 0, []
    for tree, claim in zip(space.trees, receipt.witnesses):
        actual = -1
        for step, i in enumerate(receipt.order, 1):
            checks += 1
            if evaluate_expression(tree, problem.train_x[i]) != problem.train_y[i]:
                actual = i
                longest = max(longest, step)
                break
        if type(claim) is not int or claim != actual:
            raise ValueError("incorrect elimination witness")
        if actual == -1:
            survivors.append(tree)
    if checks != receipt.checks or len(receipt.order) != (n if survivors else longest):
        raise ValueError("incomplete coverage or incorrect work")
    return tuple(survivors)


def challenge(problem, receipt):
    """Return a distinguishing input, or establish agreement within this grammar.

    A total-degree <=3 polynomial vanishing at every nonnegative multi-index
    of sum <=3 is zero by multivariate Newton interpolation. At d<=8 this
    requires at most 165 probes of the first inequivalent pair.
    """
    survivors = verify(problem, receipt)
    if not survivors:
        return {"status": "NO_FIT"}
    names = problem.variable_names
    first = survivors[0]
    for other in survivors[1:]:
        verdict = verify_polynomial_equivalence(first, other, variables=names)
        if verdict.status == "VERIFIED_EQUIVALENT":
            continue
        if verdict.status != "NOT_EQUIVALENT":
            return {"status": "UNRESOLVED"}
        for row in _grid(names):
            a, b = (int(evaluate_expression(t, row)) for t in (first, other))
            if a != b:
                return {"status": "AMBIGUOUS", "input": row, "predictions": (a, b),
                        "programs": (first, other)}
        raise ArithmeticError("identity check disagrees with distinguishing grid")
    return {"status": "ONE_POLYNOMIAL_IN_GRAMMAR", "representative": first}


def teach(memory, problem, *, mode, seed, prefix=0):
    """Observe one action after a common random prefix of previously seen rows.

    The prefix costs actual surviving comparisons. For a fixed seed the two
    curricula have the same prefix and the final probe has the same cost.
    The chosen example is the only one whose outcome is used as a label.
    """
    if mode not in ("uniform", "ucb"):
        raise ValueError("unknown curriculum")
    space, rows, y, _ = _inputs(problem)
    if type(prefix) is not int or not 0 <= prefix < len(y):
        raise ValueError("invalid prefix")
    order = np.random.default_rng(seed).permutation(len(y))
    ids = np.arange(len(space.trees))
    checks = 0
    for i in order[:prefix]:
        checks += int(ids.size)
        mask = screen(space.words[ids], rows[i], int(y[i]))
        ids = ids[mask]
        if not ids.size:
            return checks
    counts = _counts(space, ids)
    available = order[prefix:]
    batch = keys(rows[available, :len(problem.variable_names)], y[available], counts)
    pick = 0 if mode == "uniform" else int(np.argmax(
        memory.scores(batch, counts, bandit=True, explore=0.5)))
    i = available[pick]
    keep = screen(space.words[ids], rows[i], int(y[i]))
    after = _counts(space, ids[keep])
    memory.observe(batch[pick], counts, after)
    return checks + int(ids.size)


def _grid(names):
    for k in range(4):
        for combo in combinations_with_replacement(names, k):
            yield {name: combo.count(name) for name in names}


def design_probe(problem, receipt, *, allowed=None, max_trees=512, backend=None):
    """Minimise worst-case remaining polynomial classes on a finite probe grid.

    Only for tasks for which new measurements on this grid are admissible.
    Syntactic multiplicity has no voting power. No oracle is called here.
    Set allowed to a list of permitted integer input dictionaries to
    prevent extrapolating beyond a constrained experimental domain.
    """
    if type(max_trees) is not int or not 1 <= max_trees <= 2048:
        raise ValueError("invalid design budget")
    names = problem.variable_names
    grid = list(_grid(names))
    if allowed is not None:
        if type(allowed) not in (tuple, list) or len(allowed) > 1024:
            raise ValueError("supply at most 1024 admissible rows")
        grid = []
        for point in allowed:
            if (type(point) is not dict or set(point) != set(names)
                    or any(type(v) is not int or abs(v) > 1024 for v in point.values())):
                raise ValueError("invalid admissible input")
            grid.append(point.copy())
    survivors = verify(problem, receipt)
    if not survivors:
        return {"status": "NO_FIT"}
    if len(survivors) > max_trees:
        return {"status": "UNRESOLVED", "surviving_trees": len(survivors)}
    unique = {}
    for tree in survivors:
        verdict = verify_polynomial_equivalence(tree, survivors[0], variables=names)
        if verdict.status == "UNRESOLVED":
            return {"status": "UNRESOLVED"}
        form = tuple((tuple(t["powers"]), tuple(t["coefficient"]))
                     for t in verdict.certificate["left_normal_form"])
        unique.setdefault(form, tree)
    if len(unique) == 1:
        return {"status": "ONE_POLYNOMIAL_IN_GRAMMAR", "representative": survivors[0]}
    # Optional AXIOM-GTC scores backend. An accelerator can recommend a
    # row but cannot change the certificate. Replay the integer partitions
    # before allowing it to determine the experiment, including ties.
    predictions = None
    if backend is not None and grid:
        predictions = [[int(evaluate_expression(t, x)) for t in unique.values()] for x in grid]
        proposed = backend(tuple(map(tuple, predictions)), [0]*len(grid))
        if type(proposed) is not tuple or len(proposed) != len(grid):
            raise ArithmeticError("invalid backend shape")
    best = None
    tests = 0
    for j, row in enumerate(grid):
        groups = {}
        values = (predictions[j] if predictions is not None else
                  (int(evaluate_expression(t, row)) for t in unique.values()))
        for value in values:
            tests += 1
            groups[value] = groups.get(value, 0) + 1
        score = (max(groups.values()), sum(c*c for c in groups.values()))
        if predictions is not None and proposed[j] != (score[0], (score[1]-len(unique))//2):
            raise ArithmeticError("accelerator disagrees with partition sizes")
        if best is None or score < best[0]:
            best = (score, row, groups)
        if score[0] == 1 and predictions is None:
            break
    if allowed is not None and (best is None or best[0][0] == len(unique)):
        return {"status": "NO_SEPARATING_PROBE", "classes": len(unique),
                "design_checks": tests}
    (worst, _), row, partitions = best
    if worst >= len(unique):
        raise ArithmeticError("no separating input despite distinct normal forms")
    return {"status": "AMBIGUOUS", "input": row, "classes": len(unique),
            "worst_remaining": worst, "partitions": sorted(partitions.items()),
            "design_checks": tests}
