"""Persistent hypothesis lineage and transformation provenance.

This module records derivations without treating a proposer-supplied
transformation or equivalence claim as proof. Lineage is an auditable DAG;
equivalence claims remain explicitly unverified until an independent,
domain-appropriate checker supplies a separate result.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import threading
import uuid
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from .core import (
    HypothesisArchive,
    LedgerIntegrityError,
    _nonempty,
)

LINEAGE_SCHEMA_VERSION = 1


class LineageError(ValueError):
    """Invalid or cyclic scientific hypothesis lineage."""


@dataclass(frozen=True)
class TransformationRecord:
    transformation_id: str
    source_hypothesis_ids: tuple[str, ...]
    target_hypothesis_id: str
    operator: str
    input_digest: str
    output_digest: str
    metadata: Mapping[str, Any]
    event_hash: str


@dataclass(frozen=True)
class EquivalenceClaim:
    claim_id: str
    left_hypothesis_id: str
    right_hypothesis_id: str
    method: str
    certificate_digest: str
    certificate: Mapping[str, Any]
    status: str
    event_hash: str


def _plain_json(value: Any) -> Any:
    """Convert immutable ledger containers to canonical JSON-native values."""
    if isinstance(value, Mapping):
        return {str(key): _plain_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain_json(item) for item in value]
    return value


def _canonical(value: Any) -> str:
    try:
        return json.dumps(
            _plain_json(value), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"value must be finite JSON data: {exc}") from exc


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _freeze_json(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


def _mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be a mapping")
    return json.loads(_canonical(dict(value)))


class HypothesisLineage:
    """Append-only derivation graph bound to one hypothesis archive.

    A transformation edge runs from each source hypothesis to its target.
    The graph must remain acyclic. Representations and their digests are
    retained in the ledger so a later verifier can independently replay or
    inspect the claimed operation. This class does not execute operators or
    certify mathematical equivalence.
    """

    TRANSFORMATION_EVENT = "scientia_x.transformation_recorded"
    EQUIVALENCE_EVENT = "scientia_x.equivalence_claimed"

    def __init__(self, archive: HypothesisArchive) -> None:
        if not isinstance(archive, HypothesisArchive):
            raise TypeError("archive must be a HypothesisArchive")
        self.archive = archive
        self.ledger = archive.ledger
        self._known_ids = frozenset(archive.posterior)
        self._lock = threading.RLock()
        self._transformations: list[TransformationRecord] = []
        self._equivalence_claims: list[EquivalenceClaim] = []
        self._children: dict[str, set[str]] = {item: set() for item in self._known_ids}
        self._latest_transformation_hash: str | None = None
        self._replay()

    @property
    def transformations(self) -> tuple[TransformationRecord, ...]:
        with self._lock:
            return tuple(self._transformations)

    @property
    def equivalence_claims(self) -> tuple[EquivalenceClaim, ...]:
        with self._lock:
            return tuple(self._equivalence_claims)

    def _require_hypothesis(self, hypothesis_id: str) -> str:
        value = _nonempty(hypothesis_id, "hypothesis_id")
        if value not in self._known_ids:
            raise LineageError(f"unknown hypothesis_id {value!r}")
        return value

    def _has_path(self, start: str, goal: str) -> bool:
        pending = [start]
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current == goal:
                return True
            if current in visited:
                continue
            visited.add(current)
            pending.extend(self._children.get(current, ()))
        return False

    def _validate_transformation(self, payload: Mapping[str, Any]) -> TransformationRecord:
        try:
            if payload.get("schema_version") != LINEAGE_SCHEMA_VERSION:
                raise ValueError("unsupported lineage schema version")
            transformation_id = _nonempty(payload["transformation_id"], "transformation_id")
            sources_raw = payload["source_hypothesis_ids"]
            if not isinstance(sources_raw, (list, tuple)) or not sources_raw:
                raise ValueError("at least one source hypothesis is required")
            sources = tuple(self._require_hypothesis(item) for item in sources_raw)
            if len(set(sources)) != len(sources):
                raise ValueError("source hypothesis IDs must be unique")
            target = self._require_hypothesis(payload["target_hypothesis_id"])
            if target in sources:
                raise LineageError("a hypothesis cannot be its own transformation source")
            operator = _nonempty(payload["operator"], "operator")
            input_representation = payload["input_representation"]
            output_representation = payload["output_representation"]
            if _digest(input_representation) != payload["input_digest"]:
                raise ValueError("input representation digest mismatch")
            if _digest(output_representation) != payload["output_digest"]:
                raise ValueError("output representation digest mismatch")
            metadata = _mapping(payload.get("metadata", {}), "metadata")
            if any(self._has_path(target, source) for source in sources):
                raise LineageError("transformation would introduce a lineage cycle")
            return TransformationRecord(
                transformation_id, sources, target, operator,
                payload["input_digest"], payload["output_digest"],
                _freeze_json(metadata), "",
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"malformed transformation record: {exc}") from exc

    def _apply_transformation(self, payload: Mapping[str, Any], event_hash: str) -> None:
        record = self._validate_transformation(payload)
        if any(item.transformation_id == record.transformation_id
               for item in self._transformations):
            raise ValueError("duplicate transformation_id")
        record = TransformationRecord(
            record.transformation_id, record.source_hypothesis_ids,
            record.target_hypothesis_id, record.operator, record.input_digest,
            record.output_digest, record.metadata, event_hash,
        )
        for source in record.source_hypothesis_ids:
            self._children[source].add(record.target_hypothesis_id)
        self._transformations.append(record)

    def _replay(self) -> None:
        with self._lock:
            self._transformations = []
            self._equivalence_claims = []
            self._children = {item: set() for item in self._known_ids}
            self._latest_transformation_hash = None
            for event in self.ledger.events:
                payload = dict(event.payload)
                if event.event_type == self.TRANSFORMATION_EVENT:
                    try:
                        self._apply_transformation(payload, event.event_hash)
                    except (KeyError, TypeError, ValueError) as exc:
                        raise LedgerIntegrityError(
                            f"invalid transformation event {event.sequence}: {exc}"
                        ) from exc
                    self._latest_transformation_hash = event.event_hash
                elif event.event_type == self.EQUIVALENCE_EVENT:
                    try:
                        claim = self._validate_equivalence(payload, event.event_hash)
                    except (KeyError, TypeError, ValueError) as exc:
                        raise LedgerIntegrityError(
                            f"invalid equivalence claim event {event.sequence}: {exc}"
                        ) from exc
                    self._equivalence_claims.append(claim)

    def _validate_equivalence(
        self, payload: Mapping[str, Any], event_hash: str
    ) -> EquivalenceClaim:
        if payload.get("schema_version") != LINEAGE_SCHEMA_VERSION:
            raise ValueError("unsupported equivalence-claim schema version")
        claim_id = _nonempty(payload["claim_id"], "claim_id")
        left = self._require_hypothesis(payload["left_hypothesis_id"])
        right = self._require_hypothesis(payload["right_hypothesis_id"])
        if left == right:
            raise ValueError("an equivalence claim requires two distinct hypotheses")
        method = _nonempty(payload["method"], "method")
        certificate = _mapping(payload["certificate"], "certificate")
        digest = _digest(certificate)
        if digest != payload["certificate_digest"]:
            raise ValueError("equivalence certificate digest mismatch")
        if payload.get("status") != "UNVERIFIED":
            raise ValueError("proposer claims cannot set an equivalence verification status")
        return EquivalenceClaim(
            claim_id, left, right, method, digest,
            _freeze_json(certificate), "UNVERIFIED", event_hash,
        )

    def record_transformation(
        self,
        source_hypothesis_ids: Sequence[str],
        target_hypothesis_id: str,
        operator: str,
        input_representation: Any,
        output_representation: Any,
        *,
        metadata: Mapping[str, Any] | None = None,
        transformation_id: str | None = None,
    ) -> TransformationRecord:
        """Record a derivation after validating IDs, representation digests and DAG safety."""
        with self._lock:
            if isinstance(source_hypothesis_ids, (str, bytes)):
                raise ValueError("source_hypothesis_ids must be a sequence of IDs")
            sources = tuple(self._require_hypothesis(item) for item in source_hypothesis_ids)
            if not sources or len(set(sources)) != len(sources):
                raise ValueError("source hypotheses must be non-empty and unique")
            target = self._require_hypothesis(target_hypothesis_id)
            operation = _nonempty(operator, "operator")
            identifier = _nonempty(transformation_id or str(uuid.uuid4()), "transformation_id")
            before = json.loads(_canonical(input_representation))
            after = json.loads(_canonical(output_representation))
            clean_metadata = _mapping(metadata or {}, "metadata")
            payload = {
                "schema_version": LINEAGE_SCHEMA_VERSION,
                "transformation_id": identifier,
                "source_hypothesis_ids": list(sources),
                "target_hypothesis_id": target,
                "operator": operation,
                "input_representation": before,
                "output_representation": after,
                "input_digest": _digest(before),
                "output_digest": _digest(after),
                "metadata": clean_metadata,
            }
            self._validate_transformation(payload)
            event = self.ledger.append(
                self.TRANSFORMATION_EVENT, payload,
                event_id=f"scientia-x:transformation:{identifier}",
                expected_latest=(self.TRANSFORMATION_EVENT, self._latest_transformation_hash),
            )
            self._replay()
            return next(item for item in self._transformations
                        if item.transformation_id == identifier)

    def record_equivalence_claim(
        self,
        left_hypothesis_id: str,
        right_hypothesis_id: str,
        method: str,
        certificate: Mapping[str, Any],
        *,
        claim_id: str | None = None,
    ) -> EquivalenceClaim:
        """Record a checkable claim, never merge hypotheses or mark it verified."""
        with self._lock:
            identifier = _nonempty(claim_id or str(uuid.uuid4()), "claim_id")
            clean_certificate = _mapping(certificate, "certificate")
            payload = {
                "schema_version": LINEAGE_SCHEMA_VERSION,
                "claim_id": identifier,
                "left_hypothesis_id": self._require_hypothesis(left_hypothesis_id),
                "right_hypothesis_id": self._require_hypothesis(right_hypothesis_id),
                "method": _nonempty(method, "method"),
                "certificate": clean_certificate,
                "certificate_digest": _digest(clean_certificate),
                "status": "UNVERIFIED",
            }
            claim = self._validate_equivalence(payload, "")
            self.ledger.append(
                self.EQUIVALENCE_EVENT, payload,
                event_id=f"scientia-x:equivalence-claim:{identifier}",
            )
            self._replay()
            return next(item for item in self._equivalence_claims
                        if item.claim_id == identifier)

    def ancestors(self, hypothesis_id: str) -> tuple[str, ...]:
        """Return transitive source hypotheses in deterministic order."""
        target = self._require_hypothesis(hypothesis_id)
        parents: dict[str, set[str]] = {item: set() for item in self._known_ids}
        for source, children in self._children.items():
            for child in children:
                parents[child].add(source)
        found: set[str] = set()
        pending = list(parents[target])
        while pending:
            item = pending.pop()
            if item not in found:
                found.add(item)
                pending.extend(parents[item])
        return tuple(sorted(found))

    def descendants(self, hypothesis_id: str) -> tuple[str, ...]:
        """Return transitive derived hypotheses in deterministic order."""
        source = self._require_hypothesis(hypothesis_id)
        found: set[str] = set()
        pending = list(self._children[source])
        while pending:
            item = pending.pop()
            if item not in found:
                found.add(item)
                pending.extend(self._children[item])
        return tuple(sorted(found))
