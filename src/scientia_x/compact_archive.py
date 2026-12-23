"""NNPS. Automatically route on the public schema and input support.
Keep compressed Cholesky factors and fit online in float64. No labels used in routing.
"""
from collections import OrderedDict
from hashlib import sha256
import struct
import numpy as np
from scientia_x.witness_archive import transitions
from scientia_x.witness_memory import Memory

TRI = np.tril_indices(96)
SIZE = 8+4*(len(TRI[0])+96*5)
HEADER = b'SXCD001'
LIMIT = len(Memory.empty().snapshot()[0])


def route(problem):
    # Only access X and arity. Row order is irrelevant.
    n = len(problem.variable_names)
    if not 1 <= n <= 8 or not problem.train_x:
        raise ValueError('unsupported schema')
    bit = all(row[k] in (0, 1) for row in problem.train_x for k in problem.variable_names)
    return 2*(n-1)+int(bit)


def encode(model):
    l = np.linalg.cholesky(model.precision_inv)
    arr = np.r_[l[TRI], model.weights.ravel()].astype('<f4')
    if not np.isfinite(arr).all() or np.any(np.diag(l).astype('<f4') <= 0):
        raise ValueError('loss of range')
    return struct.pack('<Q', model.writes)+arr.tobytes()


def decode(raw):
    if len(raw) != SIZE:
        raise ValueError('incorrect length')
    vec = np.frombuffer(raw, offset=8, dtype='<f4').astype(float)
    if not np.isfinite(vec).all():
        raise ValueError('non-finite checkpoint')
    lower = np.zeros((96, 96))
    lower[TRI] = vec[:len(TRI[0])]
    weights = vec[len(TRI[0]):].reshape(96, 5)
    if np.any(np.diag(lower) <= 0) or np.abs(weights).max() > 1e9:
        raise ValueError('invalid factor')
    inv = lower @ lower.T
    if np.max(np.abs(inv)) > 10.001:
        raise ValueError('invalid covariance')
    np.linalg.cholesky(inv)
    return Memory(inv, weights, struct.unpack_from('<Q', raw)[0])


class Compact:
    """Three independent slots within one serialized float64 model budget.

    The least recently written slot is evicted. Reads return detached copies.
    A missed key raises KeyError. Supply an independently trusted digest when
    loading. The compressed size excludes temporary training arrays.
    """
    capacity = (LIMIT-len(HEADER)-1)//(SIZE+1)

    def __init__(self):
        self._bank = OrderedDict()

    def read(self, task):
        return decode(self._bank[route(task)])

    def learn(self, task, receipt):
        key = route(task)
        model = self.read(task) if key in self._bank else Memory.empty()
        for row in transitions(task, receipt):
            model.observe(*row)
        payload = encode(model)
        decode(payload)  # Check the quantized state before replacing the old one.
        self._bank[key] = payload
        self._bank.move_to_end(key)
        if len(self._bank) > self.capacity:
            return self._bank.popitem(last=False)[0]
        return None

    def snapshot(self):
        blob = HEADER+bytes([len(self._bank)])+b''.join(bytes([k])+v for k, v in self._bank.items())
        return blob, sha256(blob).hexdigest()

    @classmethod
    def load(cls, raw, expected):
        if (type(raw) is not bytes or not 8 <= len(raw) <= LIMIT or raw[:7] != HEADER or
                len(raw) != 8+(1+SIZE)*raw[7] or sha256(raw).hexdigest() != expected):
            raise ValueError('invalid archive or pin')
        instance = cls()
        for i in range(8, len(raw), SIZE+1):
            k = raw[i]
            if k >= 16 or k in instance._bank:
                raise ValueError('invalid routing key')
            part = raw[i+1:i+1+SIZE]
            decode(part)
            instance._bank[k] = part
        return instance
