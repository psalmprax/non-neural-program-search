"""One-use grading in a separate process and split conformal intervals."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, isfinite
import os
import subprocess
import sys
from threading import Lock


@dataclass(frozen=True)
class ValidationReceipt:
    commitment: str
    submission: str
    rows: int
    max_error: float


def _encode(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":")).encode() + b"\n"


def _error(p, y, exact):
    if type(p) not in (int, float) or (type(p) is float and not isfinite(p)):
        raise ValueError("invalid prediction")
    if exact and (type(p) is not int or abs(y) >= 2**53 or not y.is_integer()):
        raise ValueError("unrepresentable integer")
    # Keep integer differences exact even in mixed numerical validation.
    if type(p) is int and y.is_integer():
        y = int(y)
    return abs(p - y)


def _grade():
    # The evaluator receives only data. Never execute submitted expressions.
    raw = sys.stdin.buffer.readline()
    labels = json.loads(raw)
    salt = os.urandom(32)
    commitment = sha256(salt + raw).hexdigest()
    print(commitment, flush=True)
    submission = sys.stdin.buffer.readline()
    if not submission:
        return
    exact, predictions = json.loads(submission)
    if type(exact) is not bool or len(labels) != len(predictions):
        raise ValueError("invalid submission")
    errors = [_error(p, y, exact) for y, p in zip(labels, predictions)]
    digest = sha256(commitment.encode() + submission).hexdigest()
    sys.stdout.buffer.write(_encode([digest, max(errors), salt.hex()]))


class SealedHoldout:
    """Give the solver a one-use handle, keeping labels in a private grader.

    Construct on the data-owner side and close with a context manager.
    Protects against accidental leakage and retry, not a hostile host.
    """

    def __init__(self, data):
        if not 1 <= len(data.train_y) <= 4096:
            raise ValueError("invalid holdout size")
        self.variable_names = data.variable_names
        self.target_name = data.target_name
        self.train_x = data.train_x
        self.metadata = {k: data.metadata[k] for k in ("units", "missing") if k in data.metadata}
        self.opening = None
        self._lock = Lock()
        self._used = False
        self._worker = subprocess.Popen(
            [sys.executable, "-I", __file__], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL)
        try:
            self._worker.stdin.write(_encode(data.train_y))
            self._worker.stdin.flush()
            self.commitment = self._worker.stdout.readline().decode().strip()
            if len(self.commitment) != 64:
                raise RuntimeError("grader startup failed")
        except BaseException:
            self.close()
            raise

    def submit(self, predictions, *, exact, timeout):
        with self._lock:
            if self._used:
                raise ValueError("holdout already consumed")
            self._used = True
        try:
            payload = _encode([exact, predictions])
            output, _ = self._worker.communicate(payload, timeout=timeout)
            if self._worker.returncode:
                raise ValueError("invalid holdout submission")
            digest, error, self.opening = json.loads(output)
            if digest != sha256(self.commitment.encode() + payload).hexdigest():
                raise ValueError("holdout receipt mismatch")
            return ValidationReceipt(self.commitment, digest, len(self.train_x), error)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("holdout deadline") from exc
        finally:
            self.close()

    def close(self):
        self._used = True
        if self._worker.poll() is None:
            self._worker.kill()
        self._worker.wait()
        self._worker.stdin.close()
        self._worker.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def calibration_rank(size: int, alpha: float) -> int:
    if type(alpha) not in (int, float) or not 0 < alpha < 1:
        raise ValueError("miscoverage must lie in (0,1)")
    rank = ceil((size + 1) * (1 - Fraction(str(alpha))))
    if rank > size:
        raise ValueError("too few calibration rows for a finite interval")
    return rank


if __name__ == "__main__":
    _grade()
