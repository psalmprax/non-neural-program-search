"""Exact masked inverse multiplication with charged lazy index construction."""
from collections import defaultdict
from fractions import Fraction


class ProbeLimit(Exception):
    """The caller's attempt budget cannot fund the next operation."""


def quotient(y, a):
    if type(y) is int and type(a) is int:
        q, r = divmod(y, a)
        if r == 0:
            return q
    return Fraction(y) / Fraction(a)


class MultiplicativeIndex:
    """B entries are (expression, normal form, exact observation vector).

    Equal projected vectors retain every entry, in original order. A zero
    factor imposes no partner constraint unless its target coordinate is
    nonzero. All index entries and probes are charged before execution.
    """

    def __init__(self, partners, charge, *, full_index=None, remaining=None):
        self.partners = partners
        self.charge = charge
        # Reuse the caller's already charged, identical full-vector index.
        self.full_index = full_index
        self.remaining = remaining
        self.support_visits = defaultdict(int)
        self.adaptive_scans = self.adaptive_indexes = self.adaptive_reuses = 0
        self.indexes = {}
        self.probes = self.insertions = self.impossible = 0

    def _tick(self):
        if not self.charge():
            raise ProbeLimit

    def lookup(self, factor, target, *, adaptive=False):
        self._tick()
        self.probes += 1
        support = tuple(i for i, a in enumerate(factor) if a != 0)
        if any(a == 0 and y != 0 for a, y in zip(factor, target)):
            self.impossible += 1
            return ()
        if not support:
            if adaptive:
                self.adaptive_scans += 1
            return self.partners
        if len(support) == len(factor) and self.full_index is not None:
            if adaptive:
                self.adaptive_reuses += 1
            key = tuple(quotient(y, a) for a, y in zip(factor, target))
            return self.full_index.get(key, ())
        if adaptive:
            self.support_visits[support] += 1
            if support in self.indexes:
                self.adaptive_reuses += 1
            elif (self.support_visits[support] < 2 or len(self.partners) < 8
                  or len(self.indexes) >= 8 or self.remaining is None
                  or self.remaining() < 2 * len(self.partners)):
                # Avoid one-off build cost and leave room for candidates.
                self.adaptive_scans += 1
                return self.partners
            else:
                self.adaptive_indexes += 1
        if support not in self.indexes:
            index = defaultdict(list)
            for b in self.partners:
                self._tick()
                self.insertions += 1
                index[tuple(b[2][i] for i in support)].append(b)
            self.indexes[support] = index
        key = tuple(quotient(target[i], factor[i]) for i in support)
        return self.indexes[support].get(key, ())
