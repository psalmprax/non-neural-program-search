"""Small-domain reference. Compile the grammar once, solve probe ordering by subset DP."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import itertools

import numpy as np

from .proposers import evaluate_expression
from .witness_search import _inputs, _space, Receipt


@dataclass(frozen=True)
class Schedule:
    receipt: Receipt
    states: int
    transitions: int


class BinaryIndex:
    """A target-free truth table for up to three binary variables.

    Build once and share across problems with these names. Every bit is one
    syntactic program. The index knows the grammar and input domain only.
    """

    def __init__(self, names):
        names = tuple(names)
        if not (1 <= len(names) <= 3 and all(type(k) is str and k.isidentifier()
                                             and len(k) <= 64 for k in names)
                and len(set(names)) == len(names)):
            raise ValueError("use one to three identifier variables")
        self.names = names
        space = _space(names)
        self.mask = (1 << len(space.trees)) - 1
        self.build_checks = 0
        self._index = {}
        for point in itertools.product((0, 1), repeat=len(names)):
            x = dict(zip(names, point))
            values = {}
            for i, t in enumerate(space.trees):
                v = int(evaluate_expression(t, x))
                values[v] = values.get(v, 0) | (1 << i)
                self.build_checks += 1
            self._index[point] = values

    def solve(self, problem):
        """Optimal scalar first-failure work among permutations of these rows.

        This counts the work the scalar verifier will perform. Planning and
        index build cost are separate. A duplicate cannot eliminate any more
        programs after its first occurrence, so move duplicates to the end.
        """
        space, rows, y, digest = _inputs(problem)
        d = len(self.names)
        if (problem.variable_names != self.names or (rows[:, :d] < 0).any()
                or (rows[:, :d] > 1).any()):
            raise ValueError("binary index does not match problem")
        unique, repeats, seen = [], [], set()
        for i in range(len(rows)):
            obs = (tuple(map(int, rows[i, :d])), int(y[i]))
            if obs in seen:
                repeats.append(i)
                continue
            seen.add(obs)
            unique.append((i, self._index[obs[0]].get(obs[1], 0)))
        if len(unique) > 10:
            raise ValueError("at most ten distinct observations including contradictions")
        transitions = 0
        full = (1 << len(unique)) - 1

        @lru_cache(maxsize=None)
        def plan(used):
            nonlocal transitions
            live = self.mask
            for j, (_, mask) in enumerate(unique):
                if used & (1 << j):
                    live &= mask
            if not live:
                return 0, ()
            if used == full:
                return live.bit_count() * len(repeats), ()
            best = None
            for j in range(len(unique)):
                if not used & (1 << j):
                    transitions += 1
                    cost, suffix = plan(used | (1 << j))
                    option = (cost + live.bit_count(), (j,) + suffix)
                    if best is None or option < best:
                        best = option
            return best

        cost, order = plan(0)
        live = self.mask
        witnesses = np.full(len(space.trees), -1, dtype=int)
        # Reconstruct only the optimal prefix using bitsets. Any excluded
        # program needs exactly one concrete row index in the receipt.
        indices = []
        for j in order:
            row, mask = unique[j]
            indices.append(row)
            rejected = live & ~mask
            packed = rejected.to_bytes((len(witnesses)+7)//8, "little")
            bits = np.unpackbits(np.frombuffer(packed, np.uint8), bitorder="little")
            witnesses[bits[:len(witnesses)] != 0] = row
            live &= mask
        if live:
            indices.extend(repeats)
        receipt = Receipt(digest, tuple(indices), tuple(witnesses.tolist()), cost, True)
        result = Schedule(receipt, plan.cache_info().currsize, transitions)
        plan.cache_clear()
        return result
