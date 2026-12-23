"""Domain-routed recursive memory with verified, atomic writes and bounded storage."""
from collections import OrderedDict
from hashlib import sha256
import numpy as np

from .witness_memory import Memory, keys
from .witness_search import _inputs, _counts, verify

_MAGIC = b'SXROUTE1'
_BYTES = len(Memory.empty().snapshot()[0])


def _domain(name):
    if type(name) is not str or not name.isascii() or not name.isidentifier() or len(name) > 48:
        raise ValueError("use a short ASCII identifier")
    return name.encode("ascii")


def transitions(problem, receipt):
    """Derive the entire causal trace only after the scalar interpreter accepts it."""
    verify(problem, receipt)
    space, x, y, _ = _inputs(problem)
    x = x[:, :len(problem.variable_names)]
    before = _counts(space, np.arange(len(space.trees)))
    witnesses = np.asarray(receipt.witnesses)
    # Aggregate first failures once, including survivors in the unused last row.
    removed = np.zeros((len(y)+1, 4), dtype=int)
    np.add.at(removed, (witnesses, space.groups), 1)
    for i in receipt.order:
        after = before - removed[i]
        yield keys(x[i:i+1], y[i:i+1], before)[0], before, after
        before = after


class Archive:
    """Least recently written domain is evicted. Reads never affect eviction."""
    def __init__(self, capacity):
        if type(capacity) is not int or not 1 <= capacity <= 64:
            raise ValueError("capacity must be 1..64")
        self.capacity = capacity
        self._models = OrderedDict()

    @property
    def domains(self):
        return tuple(self._models)

    def read(self, domain):
        _domain(domain)
        return self._models[domain].fork()

    def learn(self, domain, problem, receipt):
        _domain(domain)
        fresh = self.read(domain) if domain in self._models else Memory.empty()
        for key, before, after in transitions(problem, receipt):
            fresh.observe(key, before, after)
        self._models[domain] = fresh
        self._models.move_to_end(domain)
        if len(self._models) > self.capacity:
            return self._models.popitem(last=False)[0]
        return None

    def snapshot(self):
        parts = [_MAGIC, bytes((self.capacity, len(self._models)))]
        for name, memory in self._models.items():
            label = _domain(name)
            parts.extend([bytes([len(label)]), label, memory.snapshot()[0]])
        raw = b''.join(parts)
        return raw, sha256(raw).hexdigest()

    @classmethod
    def restore(cls, raw, *, expected_digest):
        if (type(raw) is not bytes or not 10 <= len(raw) <= 10+64*(49+_BYTES)
                or raw[:8] != _MAGIC or sha256(raw).hexdigest() != expected_digest):
            raise ValueError("unrecognized or unpinned archive")
        model = cls(raw[8])
        pos = 10
        if raw[9] > model.capacity:
            raise ValueError("over capacity")
        for _ in range(raw[9]):
            if pos >= len(raw):
                raise ValueError("missing label")
            n = raw[pos]
            name = raw[pos+1:pos+1+n].decode("ascii")
            pos += 1+n
            _domain(name)
            if name in model._models:
                raise ValueError("duplicate domain")
            block = raw[pos:pos+_BYTES]
            model._models[name] = Memory.restore(block, expected_digest=sha256(block).hexdigest())
            pos += _BYTES
        if pos != len(raw):
            raise ValueError("trailing bytes")
        return model
