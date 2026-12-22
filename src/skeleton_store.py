"""Append-only, hash-chained JSON Lines store for the skeleton miner (docs/umsd_skeleton_miner_v0.1.md, section 8).

Every line is a JSON object whose "prev" field is the SHA-256 of the previous line's bytes (64 zeros for the
first line), so any edit, insertion or deletion breaks the chain; verify() walks it.
"""
from __future__ import annotations

import hashlib
import json
import os

GENESIS = "0" * 64


class StoreIntegrityError(RuntimeError):
    pass


def _dumps(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)


class SkeletonStore:
    def __init__(self, path: str):
        self.path = path
        self._last = GENESIS
        if os.path.exists(path):
            self._last = verify(path)

    def append(self, record: dict) -> str:
        if "prev" in record:
            raise ValueError("records may not carry their own 'prev'")
        line = _dumps({**record, "prev": self._last})
        with open(self.path, "a", encoding="ascii") as f:
            f.write(line + "\n")
        self._last = hashlib.sha256(line.encode("ascii")).hexdigest()
        return self._last


def verify(path: str) -> str:
    """Walk the chain; return the hash of the last line, or raise StoreIntegrityError."""
    prev = GENESIS
    with open(path, encoding="ascii") as f:
        for number, raw in enumerate(f, start=1):
            line = raw.rstrip("\n")
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise StoreIntegrityError(f"line {number} is not JSON") from exc
            if obj.get("prev") != prev:
                raise StoreIntegrityError(f"line {number} does not follow line {number - 1}")
            if _dumps(obj) != line:
                raise StoreIntegrityError(f"line {number} is not in canonical form")
            prev = hashlib.sha256(line.encode("ascii")).hexdigest()
    return prev


def read(path: str) -> list[dict]:
    verify(path)
    with open(path, encoding="ascii") as f:
        return [json.loads(line) for line in f if line.strip()]
