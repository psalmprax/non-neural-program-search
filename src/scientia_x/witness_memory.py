"""Bounded regression memory for active example ordering in exact synthesis."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import struct
import numpy as np


def keys(inputs, goals, counts):
    """Fixed coordinates. No candidate execution or access to held-out rows."""
    n, d = inputs.shape
    x = inputs.astype(float)
    y = goals.astype(float)
    ax = np.abs(x)
    ay = np.abs(y)
    ordered = np.sort(x, axis=1)
    distinct = 1 + np.count_nonzero(np.diff(ordered, axis=1), axis=1)
    base = np.column_stack((
        np.ones(n), (x == 0).mean(axis=1), (ax == 1).mean(axis=1),
        (x < 0).mean(axis=1), distinct / d,
        np.log1p(ax.max(axis=1)) / 7, np.log1p(ax).mean(axis=1) / 7,
        np.log1p(ay) / 7, ay == 0, ay == 1, y < 0,
        (x == y[:, None]).mean(axis=1), (ax == ay[:, None]).mean(axis=1),
        ay > ax.max(axis=1), np.log1p(ay) / (1 + np.log1p(ax.max(axis=1))),
        (ax > 1).mean(axis=1) ** 2,
    ))
    mass = counts.sum()
    # Tensor product lets the same example have a different forecast later.
    state = np.r_[1., np.log1p(mass) / 10, counts / mass]
    features = (base[:, :, None] * state).reshape(n, -1)
    return features / np.linalg.norm(features, axis=1, keepdims=True)


def transition(before, after):
    """Four masked targets: smoothed log survival of leaves, +, -, *."""
    return np.log1p(after) - np.log1p(before)


@dataclass
class Memory:
    """Recursive ridge regression, four outputs plus a contextual bandit head.

    Copies isolate each experiment. Use observe only on training data. The
    gain matrix is shared because every write observes all four coordinates.
    """
    precision_inv: np.ndarray
    weights: np.ndarray
    writes: int = 0

    @classmethod
    def empty(cls):
        return cls(np.eye(96) * 10, np.zeros((96, 5)))

    @property
    def nbytes(self):
        return self.precision_inv.nbytes + self.weights.nbytes

    def fork(self):
        return Memory(self.precision_inv.copy(), self.weights.copy(), self.writes)

    def snapshot(self):
        """Fixed-size, non-executable little-endian checkpoint plus a pin."""
        raw = (struct.pack("<8sQ", b"SXWIT001", self.writes)
               + self.precision_inv.astype("<f8").tobytes()
               + self.weights.astype("<f8").tobytes())
        return raw, sha256(raw).hexdigest()

    @classmethod
    def restore(cls, raw, *, expected_digest):
        if (type(raw) is not bytes or len(raw) != 16 + 96*101*8
                or raw[:8] != b"SXWIT001" or sha256(raw).hexdigest() != expected_digest):
            raise ValueError("unrecognised or unpinned memory")
        writes = struct.unpack_from("<Q", raw, 8)[0]
        data = np.frombuffer(raw, offset=16, dtype="<f8").astype(float, copy=True)
        p, w = data[:96*96].reshape(96, 96), data[96*96:].reshape(96, 5)
        if (not np.isfinite(data).all() or not np.array_equal(p, p.T)
                or np.abs(p).max() > 10.000001 or np.abs(w).max() > 1e9):
            raise ValueError("invalid memory matrices")
        try:
            np.linalg.cholesky(p)
        except np.linalg.LinAlgError as error:
            raise ValueError("invalid ridge matrix") from error
        return cls(p, w, writes)

    def predict(self, batch):
        return batch @ self.weights

    def observe(self, key, before, after):
        if (key.shape != (96,) or not np.isfinite(key).all()
                or abs(float(key @ key) - 1) > 1e-8
                or before.shape != (4,) or after.shape != (4,)
                or not np.isfinite([before, after]).all() or before.sum() <= 0
                or (after < 0).any() or (after > before).any()):
            raise ValueError("invalid transition")
        # Reward credits relative reduction. The four targets keep track of
        # which classes remain, even for equal total survivor counts.
        reward = np.log1p(before.sum()) - np.log1p(after.sum())
        target = np.r_[transition(before, after), reward]
        u = self.precision_inv @ key
        gain = u / (1. + key @ u)
        w = self.weights + np.outer(gain, target - key @ self.weights)
        p = self.precision_inv - np.outer(gain, u)
        if not (np.isfinite(w).all() and np.isfinite(p).all()):
            raise ArithmeticError("nonfinite write")
        self.weights, self.precision_inv = w, (p + p.T) * 0.5
        self.writes += 1

    def scores(self, batch, counts, *, bandit=False, explore=0.):
        pred = self.predict(batch)
        if bandit:
            scores = pred[:, 4]
        else:
            remaining = np.expm1(np.log1p(counts) + np.minimum(0., pred[:, :4]))
            scores = -np.log1p(np.maximum(remaining, 0).sum(axis=1))
        if explore:
            radius = np.sqrt(np.maximum(0., ((batch @ self.precision_inv) * batch).sum(axis=1)))
            scores = scores + explore * radius
        if not np.isfinite(scores).all():
            raise ArithmeticError("nonfinite forecast")
        # Equal feature vectors represent the very same scoring function.
        # BLAS may nevertheless produce distinct last bits for identical rows
        # occupying different matrix-kernel lanes. Preserve the score of the
        # first occurrence throughout each exact-coordinate equivalence class;
        # np.argmax then implements the documented input-order tie break. Do
        # not quantize scores or coalesce merely close feature vectors.
        if batch.dtype == np.dtype("float64"):
            # keys() produces float64. Normalize signed zero (equal by
            # coordinate comparison), then use exact row bytes as dictionary
            # keys. Python's dictionary resolves hash collisions by byte
            # equality; there is no approximate hash or score rounding.
            canonical = np.array(batch, copy=True, order="C")
            canonical[canonical == 0.] = 0.
            first = {}
            indices = [first.setdefault(row.tobytes(), i)
                       for i, row in enumerate(canonical)]
            return scores[indices]
        # Preserve numeric equality for other supported array dtypes without
        # depending on padding bytes or converting to a narrower float.
        _, first, inverse = np.unique(batch, axis=0, return_index=True,
                                       return_inverse=True)
        return scores[first[inverse]]
