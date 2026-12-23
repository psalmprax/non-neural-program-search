"""Reuse scalar interpreter values on recurring input panels, never cache a verdict."""
from collections import OrderedDict
import numpy as np
from .proposers import evaluate_expression
from .witness_kernel import first_failure
from .witness_search import VERSION, Receipt, _inputs, search, verify


class RowMemory:
    """Per-project bounded LRU. A miss takes the ordinary verified search route.

    Prime only input panels likely to recur. Store immutable scalar evaluations
    under ordered variable names and values. Targets are always supplied anew.
    The capacity counts encoded rows, excluding temporary workspaces and keys.
    """
    def __init__(self, limit=2**20):
        if type(limit) is not int or not 1 <= limit <= 2**30:
            raise ValueError('invalid byte budget')
        self.limit = limit
        self.bytes = 0
        self._data = OrderedDict()

    @staticmethod
    def _keys(problem):
        names = problem.variable_names
        return [(VERSION, names, tuple(int(x[k]) for k in names)) for x in problem.train_x]

    def prime(self, problem):
        space = _inputs(problem)[0]
        keys = self._keys(problem)
        if len(set(keys))*len(space.trees)*8 > self.limit:
            return False
        for key, row in zip(keys, problem.train_x):
            if key in self._data:
                self._data.move_to_end(key)
                continue
            # Integer values in this grammar are bounded by 1024**3.
            values = np.fromiter((evaluate_expression(t, row) for t in space.trees),
                                 dtype=np.int64, count=len(space.trees)).tobytes()
            while self.bytes+len(values) > self.limit:
                self.bytes -= len(self._data.popitem(last=False)[1])
            self._data[key] = values
            self.bytes += len(values)
        return True

    def solve(self, problem, *, archive=None, plan='numpy', reorder=True):
        """Return the chosen route, normal receipt, and independently checked survivors."""
        space, x, y, digest = _inputs(problem)
        keys = self._keys(problem)
        if any(key not in self._data for key in keys):
            if archive is not None:
                source, result, survivors = archive.solve(problem)
                return source, result.receipt, survivors
            receipt = search(problem, plan=plan, fuse=True).receipt
            return 'cold', receipt, verify(problem, receipt)
        matches = []
        for i, key in enumerate(keys):
            self._data.move_to_end(key)
            matches.append(np.frombuffer(self._data[key], dtype=np.int64) == y[i])
        order = list(range(len(keys)))
        if reorder:
            order.sort(key=lambda i: np.count_nonzero(matches[i]))
        # Kernel and scalar table are independent. Compare the entire vector of
        # first mismatch positions, including survivors and early termination.
        actual = first_failure(space.words, x[order], y[order], plan)
        expected = np.zeros(len(space.trees), dtype=np.uint16)
        for step, i in enumerate(order, 1):
            expected[(expected == 0) & ~matches[i]] = step
        if not np.array_equal(actual, expected):
            raise ArithmeticError('scalar and packed execution disagree')
        counts = np.where(actual == 0, len(order), actual).astype(np.int64)
        claimed = np.array([-1]+order, dtype=np.int64)[actual]
        receipt = Receipt(digest, tuple(order[:int(counts.max())]), tuple(claimed.tolist()),
                          int(counts.sum()), True)
        survivors = tuple(space.trees[i] for i in np.flatnonzero(actual == 0))
        return 'panel', receipt, survivors


class RecurrentPanels:
    """Bounded reuse detection with a cold verified fallback.

    Only panels observed on multiple calls are primed. Metadata tracks at
    most history panel hashes. If tasks or inputs shift, LRU can forget them.
    This is a conservative reuse heuristic; setup cost can still exceed gains.
    """
    def __init__(self, limit=2**20, history=128, threshold=3):
        if (type(history) is not int or not 1<=history<=4096
                or type(threshold) is not int or not 2<=threshold<=1000):
            raise ValueError('invalid reuse settings')
        self.rows=RowMemory(limit)
        self.history=history
        self.threshold=threshold
        self._seen=OrderedDict()

    def solve(self, problem, *, archive=None, plan='numpy'):
        from hashlib import sha256
        from json import dumps
        _inputs(problem)
        keys=self.rows._keys(problem)
        if not all(key in self.rows._data for key in keys):
            key=sha256(dumps(sorted(set(keys)),separators=(',',':')).encode()).digest()
            count=self._seen.pop(key,0)+1
            if count>=self.threshold:
                self.rows.prime(problem)
                count=0
            self._seen[key]=count
            while len(self._seen)>self.history:
                self._seen.popitem(last=False)
        return self.rows.solve(problem,archive=archive,plan=plan,reorder=False)
