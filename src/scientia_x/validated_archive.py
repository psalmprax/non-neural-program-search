"""Bounded project-local forecasts selected by pre-update errors on verified receipts."""
from collections import OrderedDict
from hashlib import sha256
import struct
import numpy as np
from .compact_archive import encode, decode, route, SIZE
from .witness_archive import transitions, _domain
from .witness_memory import Memory, transition
from .witness_search import search, verify

_MAGIC = b'SXVAL01'
_ENTRY = struct.Struct('<HBQdd')


def signature(task):
    """Use only the supplied training examples. Retain the identity of columns."""
    schema = route(task)
    x = np.asarray([[r[k] for k in task.variable_names] for r in task.train_x], dtype=float)
    y = np.asarray(task.train_y, dtype=float)
    if x.shape[0] != y.size or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('invalid observations')
    x -= x.mean(axis=0)
    y = y-y.mean()
    norms = np.linalg.norm(x, axis=0)*np.linalg.norm(y)
    corr = np.divide(x.T @ y, norms, out=np.zeros_like(norms), where=norms > 0)
    j = int(np.argmax(abs(corr)))
    feature = 0 if abs(corr[j]) < .5 else 1+2*j+int(corr[j] < 0)
    return schema*17+feature


def loss(memory, rows):
    return float(np.mean([(memory.predict(x)[:4]-transition(a, b))**2 for x, a, b in rows]))


def updated(memory, rows):
    for row in rows:
        memory.observe(*row)
    blob = encode(memory)
    decode(blob)
    return blob


class ValidatedArchive:
    """One pooled model per project plus a bounded number of specialists.

    Reads return copies. Explicit protection prevents eviction, not later
    verified writes to the same specialist. No raw examples are persisted.
    """
    def __init__(self, project, capacity=2):
        if type(capacity) is not int or not 1 <= capacity <= 63:
            raise ValueError('capacity must be 1..63')
        self.project = _domain(project)
        self.capacity = capacity
        self._pool = encode(Memory.empty())
        self._slots = OrderedDict()

    def select(self, task):
        key = signature(task)
        slot = self._slots.get(key)
        if slot:
            protected, count, local, pooled, blob = slot
            if count >= 3 and local < pooled:
                return 'specialist', decode(blob)
        return 'pooled', decode(self._pool)

    def read(self, task):
        return self.select(task)[1]

    def solve(self, task):
        source, model = self.select(task)
        result = search(task, policy='predict', memory=model, fuse=True)
        return source, result, verify(task, result.receipt)

    def protect(self, task, value=True):
        if type(value) is not bool:
            raise ValueError('expected boolean')
        key = signature(task)
        self._slots[key] = (value, *self._slots[key][1:])

    def learn(self, task, receipt):
        rows = list(transitions(task, receipt))
        if not rows or not receipt.complete:
            raise ValueError('complete verified receipt required')
        key = signature(task)
        slots = self._slots.copy()
        evicted = None
        if key not in slots and len(slots) == self.capacity:
            evicted = next((k for k, s in slots.items() if not s[0]), None)
            if evicted is None:
                raise ValueError('all slots protected')
            del slots[evicted]
        if key in slots:
            locked, count, a, b, blob = slots.pop(key)
            local = decode(blob)
        else:
            locked, count, a, b, local = False, 0, 0., 0., Memory.empty()
        pool = decode(self._pool)
        # Both models are frozen until both errors have been measured.
        rate = max(.2, 1/(count+1))
        a += rate*(loss(local, rows)-a)
        b += rate*(loss(pool, rows)-b)
        slots[key] = (locked, count+1, a, b, updated(local, rows))
        self._pool, self._slots = updated(pool, rows), slots
        return evicted

    def snapshot(self):
        parts = [_MAGIC, bytes((len(self.project), self.capacity, len(self._slots))),
                 self.project, self._pool]
        for k, (locked, count, a, b, blob) in self._slots.items():
            parts.extend((_ENTRY.pack(k, locked, count, a, b), blob))
        raw = b''.join(parts)
        return raw, sha256(raw).hexdigest()

    @classmethod
    def load(cls, raw, expected, *, project):
        if (type(raw) is not bytes or not 10+SIZE <= len(raw) <= 58+SIZE+63*(_ENTRY.size+SIZE)
                or raw[:7] != _MAGIC or sha256(raw).hexdigest() != expected):
            raise ValueError('invalid checkpoint')
        n, capacity, count = raw[7:10]
        instance = cls(project, capacity)
        pos = 10+n
        if (count > capacity or raw[10:pos] != instance.project or
                len(raw) != pos+SIZE+count*(_ENTRY.size+SIZE)):
            raise ValueError('project, size or capacity mismatch')
        instance._pool = raw[pos:pos+SIZE]
        pooled = decode(instance._pool)
        pos += SIZE
        for _ in range(count):
            key, locked, seen, local, base = _ENTRY.unpack_from(raw, pos)
            pos += _ENTRY.size
            blob = raw[pos:pos+SIZE]
            pos += SIZE
            schema, feature = divmod(key, 17)
            if (schema >= 16 or feature > 2*(1+schema//2) or key in instance._slots or locked > 1
                    or not 1 <= seen <= decode(blob).writes <= pooled.writes
                    or not np.isfinite([local, base]).all() or min(local, base) < 0):
                raise ValueError('invalid specialist')
            instance._slots[key] = (bool(locked), seen, local, base, blob)
        return instance
