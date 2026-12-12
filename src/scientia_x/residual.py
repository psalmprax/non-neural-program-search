"""Bounded polynomial search with inverse lookups over training outputs."""

from __future__ import annotations

from itertools import combinations_with_replacement, product
from operator import add, sub
from typing import Sequence

from .proposers import (
    DEFAULT_CONSTANTS, DiscoveryProblem, Expression, ProposalBatch,
    _batch, _candidate, _candidate_work_units, _leaf_nodes,
    _validate_constants, _validated_budget,
)


class ResidualExpressionProposer:
    """Search polynomials of up to five nodes using +, - and *.

    Index the first representative of each observed output vector. A fit
    only describes the training rows. Rebuild the index after new evidence.
    """

    proposer_id = "symbolic-residual-v1"

    def __init__(self, *, constants: Sequence[int] = DEFAULT_CONSTANTS) -> None:
        self.constants = _validate_constants(constants)

    def propose(
        self, problem: DiscoveryProblem, *, budget: int, seed: int,
        work_budget: int | None = None,
    ) -> ProposalBatch:
        budget, seed, work_budget = _validated_budget(budget, seed, work_budget)
        leaves: dict[tuple[float, ...], Expression] = {}
        pairs: dict[tuple[float, ...], Expression] = {}
        seen = set()
        candidates = []
        evaluations = probes = work = 0
        out_of_work = False

        def finish() -> ProposalBatch:
            return _batch(
                problem, self.proposer_id, seed, budget, evaluations, candidates,
                work_budget=work_budget, work_used=work, work_budget_exhausted=out_of_work,
            )

        def charge(cost: int) -> bool:
            nonlocal work, out_of_work
            if work_budget is not None and work + cost > work_budget:
                out_of_work = True
                return False
            work += cost
            return True

        def consider(expr: Expression, index=None, *, inverse=False) -> bool:
            """Return true when we have a training fit or have reached a limit."""
            nonlocal evaluations
            if not charge(_candidate_work_units(expr, problem)):
                return True
            evaluations += 1
            outputs = []
            item = _candidate(
                problem, self.proposer_id, expr, evaluation_index=evaluations,
                seed=seed, output_column=outputs,
                metadata={"search": "inverse" if inverse else "forward", "probes_so_far": probes},
            )
            column = tuple(outputs)
            if item is not None and column not in seen:
                seen.add(column)
                candidates.append(item)
                if index is not None:
                    index[column] = expr
                if column == problem.train_y:
                    return True
            return evaluations >= budget

        for leaf in _leaf_nodes(problem, self.constants):
            if consider(leaf, leaves):
                return finish()
        for op in ("add", "sub", "mul"):
            operands = (product(leaves.values(), repeat=2) if op == "sub"
                        else combinations_with_replacement(leaves.values(), 2))
            for x, y in operands:
                if consider((op, x, y), pairs):
                    return finish()

        if not pairs:
            return finish()
        # A five-node binary tree always has a leaf and a three-node child.
        # Probe both subtraction directions. Charge each vector probe as a
        # binary expression over the target and one leaf, including misses.
        attempted = set()
        target = problem.train_y
        for op, reverse in (("add", False), ("sub", False), ("sub", True)):
            for values, leaf in leaves.items():
                if not charge(3 * len(target)):
                    return finish()
                probes += 1
                if op == "add":
                    required = tuple(map(sub, target, values))
                elif reverse:
                    required = tuple(map(add, target, values))
                else:
                    required = tuple(map(sub, values, target))
                other = pairs.get(required)
                if other is not None:
                    expr = (op, other, leaf) if reverse else (op, leaf, other)
                    attempted.add(expr)
                    if consider(expr, inverse=True):
                        return finish()

        # Integer sums and differences within 2**53 are exact in binary64.
        # Otherwise rounding can hide a valid inverse. Scan those operations
        # as well as multiplication, whose inverse is ambiguous at zero.
        safe = all(v.is_integer() and abs(v) <= 2**52 for col in (*leaves, *pairs) for v in col)
        remaining = ("mul",) if safe else ("mul", "add", "sub")
        for op in remaining:
            for leaf in leaves.values():
                for other in pairs.values():
                    args = ((leaf, other), (other, leaf)) if op == "sub" else ((leaf, other),)
                    for left, right in args:
                        expr = (op, left, right)
                        if expr not in attempted and consider(expr):
                            return finish()
        return finish()
