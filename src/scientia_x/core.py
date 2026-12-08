"""Evidence-preserving hypothesis competition and experiment selection.

This module is deliberately domain-neutral. Domain adapters supply predictive
likelihoods for each experiment; SCIENTIA-X uses them to rank experiments by
expected information gain and to update a posterior after an observation.
It is a proposal-and-memory component, not a scientific adjudicator.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
import numbers
import os
import sqlite3
import threading
import uuid
from types import MappingProxyType
from typing import Any, Iterable, Mapping


SCHEMA_VERSION = 1
GENESIS_HASH = "0" * 64


class ScientiaXError(Exception):
    """Base exception for SCIENTIA-X errors."""


class LedgerIntegrityError(ScientiaXError):
    """The persistent evidence ledger is incomplete or has been altered."""


class LedgerConflictError(ScientiaXError):
    """An event identifier was reused for different content."""


class DuplicateObservationError(ScientiaXError):
    """An observation identifier has already been consumed."""


class InconsistentObservationError(ScientiaXError):
    """An observed outcome has zero likelihood under every live hypothesis."""


def _finite_real(value: Any) -> bool:
    return isinstance(value, numbers.Real) and not isinstance(value, bool) and math.isfinite(float(value))


def _canonical_json(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                          allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"value must be finite JSON data: {exc}") from exc


def _json_copy(value: Any) -> Any:
    return json.loads(_canonical_json(value))


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(k): _freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(v) for v in value)
    return value


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(k): _thaw(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_thaw(v) for v in value]
    return value


def _nonempty(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def _probability(value: Any, label: str, *, allow_zero: bool = True) -> float:
    if not _finite_real(value):
        raise ValueError(f"{label} must be a finite probability")
    result = float(value)
    if result < 0.0 or result > 1.0 or (not allow_zero and result == 0.0):
        qualifier = "strictly positive and at most one" if not allow_zero else "between zero and one"
        raise ValueError(f"{label} must be {qualifier}")
    return result


def _entropy_bits(probabilities: Iterable[float]) -> float:
    return -sum(p * math.log2(p) for p in probabilities if p > 0.0)


@dataclass(frozen=True)
class Hypothesis:
    """A competing explanation with an explicit initial prior probability."""

    hypothesis_id: str
    statement: str
    prior: float
    provenance: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "hypothesis_id", _nonempty(self.hypothesis_id, "hypothesis_id"))
        object.__setattr__(self, "statement", _nonempty(self.statement, "statement"))
        object.__setattr__(self, "prior", _probability(self.prior, "prior", allow_zero=False))
        copied = _json_copy(dict(self.provenance))
        object.__setattr__(self, "provenance", _freeze(copied))

    def to_dict(self) -> dict[str, Any]:
        return {"hypothesis_id": self.hypothesis_id, "statement": self.statement,
                "prior": self.prior, "provenance": _thaw(self.provenance)}


@dataclass(frozen=True)
class Experiment:
    """A proposed experiment and its predictive categorical likelihoods.

    likelihoods[hypothesis_id][outcome] is P(outcome | hypothesis, experiment).
    Each hypothesis must define the same outcome set and probabilities must
    sum to one. Measurement noise belongs in these predictive likelihoods,
    not in an unrecorded post-hoc adjustment.
    """

    experiment_id: str
    description: str
    cost: float
    likelihoods: Mapping[str, Mapping[str, float]]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "experiment_id", _nonempty(self.experiment_id, "experiment_id"))
        object.__setattr__(self, "description", _nonempty(self.description, "description"))
        if not _finite_real(self.cost) or float(self.cost) <= 0.0:
            raise ValueError("cost must be a finite positive number")
        object.__setattr__(self, "cost", float(self.cost))
        if not isinstance(self.likelihoods, Mapping) or not self.likelihoods:
            raise ValueError("likelihoods must map every hypothesis to outcome probabilities")
        cleaned: dict[str, dict[str, float]] = {}
        support: set[str] | None = None
        for hypothesis_id, distribution in self.likelihoods.items():
            hid = _nonempty(hypothesis_id, "likelihood hypothesis_id")
            if not isinstance(distribution, Mapping) or len(distribution) < 2:
                raise ValueError("each hypothesis needs at least two categorical outcomes")
            row: dict[str, float] = {}
            for outcome, probability in distribution.items():
                label = _nonempty(outcome, "outcome")
                if label in row:
                    raise ValueError(f"duplicate outcome {label!r}")
                row[label] = _probability(probability, f"P({label}|{hid})")
            current_support = set(row)
            if support is None:
                support = current_support
            elif current_support != support:
                raise ValueError("all hypotheses must define the same outcome set")
            if not math.isclose(sum(row.values()), 1.0, rel_tol=0.0, abs_tol=1e-9):
                raise ValueError(f"outcome probabilities for {hid!r} must sum to one")
            cleaned[hid] = row
        object.__setattr__(self, "likelihoods", _freeze(cleaned))
        object.__setattr__(self, "metadata", _freeze(_json_copy(dict(self.metadata))))

    @property
    def outcomes(self) -> tuple[str, ...]:
        first = next(iter(self.likelihoods.values()))
        return tuple(sorted(first))

    def to_dict(self) -> dict[str, Any]:
        return {"experiment_id": self.experiment_id, "description": self.description,
                "cost": self.cost, "likelihoods": _thaw(self.likelihoods),
                "metadata": _thaw(self.metadata)}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "Experiment":
        return cls(**dict(value))


@dataclass(frozen=True)
class ExperimentScore:
    experiment_id: str
    expected_information_gain_bits: float
    expected_posterior_entropy_bits: float
    cost: float
    information_per_cost: float


@dataclass(frozen=True)
class PosteriorSnapshot:
    observation_id: str
    experiment_id: str
    outcome: str
    outcome_probability: float
    probabilities: Mapping[str, float]


@dataclass(frozen=True)
class LedgerEvent:
    sequence: int
    event_id: str
    event_type: str
    payload: Mapping[str, Any]
    previous_hash: str
    event_hash: str
    recorded_at: str

    def to_dict(self) -> dict[str, Any]:
        return {"sequence": self.sequence, "event_id": self.event_id,
                "event_type": self.event_type, "payload": _thaw(self.payload),
                "previous_hash": self.previous_hash, "event_hash": self.event_hash,
                "recorded_at": self.recorded_at}


def _archive_synchronized(method):
    """Serialize archive reads that depend on the mutable posterior with writes."""
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    wrapped.__name__ = method.__name__
    wrapped.__doc__ = method.__doc__
    return wrapped


def _event_hash(sequence: int, event_id: str, event_type: str, payload: Any,
                previous_hash: str, recorded_at: str) -> str:
    body = {"schema_version": SCHEMA_VERSION, "sequence": sequence,
            "event_id": event_id, "event_type": event_type, "payload": payload,
            "previous_hash": previous_hash, "recorded_at": recorded_at}
    return hashlib.sha256(_canonical_json(body).encode("utf-8")).hexdigest()


class EvidenceLedger:
    """SQLite-backed append-only, hash-chained scientific event ledger.

    SQLite transactions serialize concurrent writers. Database triggers
    reject ordinary UPDATE/DELETE attempts; verify independently checks
    sequence continuity and every hash link. This is tamper-evident audit
    history, not protection against a privileged owner replacing the database
    or removing its triggers.
    """

    def __init__(self, path: str | os.PathLike[str] = ":memory:") -> None:
        self.path = os.fspath(path)
        if self.path != ":memory:":
            parent = os.path.dirname(os.path.abspath(self.path))
            os.makedirs(parent, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(self.path, timeout=30.0,
                                           isolation_level=None, check_same_thread=False)
        self._connection.execute("PRAGMA busy_timeout = 30000")
        if self.path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA synchronous = FULL")
        self._connection.executescript("""
            CREATE TABLE IF NOT EXISTS scientia_events (
                sequence INTEGER PRIMARY KEY,
                event_id TEXT NOT NULL UNIQUE,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL UNIQUE,
                recorded_at TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS scientia_events_no_update
            BEFORE UPDATE ON scientia_events
            BEGIN SELECT RAISE(ABORT, 'SCIENTIA-X evidence events are immutable'); END;
            CREATE TRIGGER IF NOT EXISTS scientia_events_no_delete
            BEFORE DELETE ON scientia_events
            BEGIN SELECT RAISE(ABORT, 'SCIENTIA-X evidence events are immutable'); END;
        """)
        self.verify()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self) -> "EvidenceLedger":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _rows(self):
        return self._connection.execute(
            "SELECT sequence,event_id,event_type,payload_json,previous_hash,event_hash,recorded_at "
            "FROM scientia_events ORDER BY sequence"
        ).fetchall()

    @property
    def events(self) -> tuple[LedgerEvent, ...]:
        with self._lock:
            self.verify()
            rows = self._rows()
            return tuple(LedgerEvent(int(row[0]), row[1], row[2], _freeze(json.loads(row[3])),
                                     row[4], row[5], row[6]) for row in rows)

    def get_event(self, event_id: str) -> LedgerEvent | None:
        event_id = _nonempty(event_id, "event_id")
        with self._lock:
            self.verify()
            row = self._connection.execute(
                "SELECT sequence,event_id,event_type,payload_json,previous_hash,event_hash,recorded_at "
                "FROM scientia_events WHERE event_id=?", (event_id,)
            ).fetchone()
            if row is None:
                return None
            return LedgerEvent(int(row[0]), row[1], row[2], _freeze(json.loads(row[3])),
                               row[4], row[5], row[6])

    def verify(self) -> bool:
        """Verify row order, canonical payloads, and the complete hash chain."""
        with self._lock:
            previous = GENESIS_HASH
            expected_sequence = 1
            try:
                for row in self._rows():
                    sequence, event_id, event_type, payload_json, prev_hash, digest, recorded_at = row
                    payload = json.loads(payload_json)
                    if sequence != expected_sequence or prev_hash != previous:
                        raise LedgerIntegrityError(f"broken ledger link at sequence {sequence}")
                    if _canonical_json(payload) != payload_json:
                        raise LedgerIntegrityError(f"non-canonical payload at sequence {sequence}")
                    actual = _event_hash(sequence, event_id, event_type, payload, prev_hash, recorded_at)
                    if actual != digest:
                        raise LedgerIntegrityError(f"event hash mismatch at sequence {sequence}")
                    previous = digest
                    expected_sequence += 1
            except (TypeError, ValueError, json.JSONDecodeError, sqlite3.DatabaseError) as exc:
                if isinstance(exc, LedgerIntegrityError):
                    raise
                raise LedgerIntegrityError(f"ledger cannot be verified: {exc}") from exc
            return True

    def append(self, event_type: str, payload: Mapping[str, Any], *,
               event_id: str | None = None,
               expected_latest: tuple[str, str | None] | None = None) -> LedgerEvent:
        event_type = _nonempty(event_type, "event_type")
        if not isinstance(payload, Mapping):
            raise ValueError("event payload must be a mapping")
        clean_payload = _json_copy(dict(payload))
        payload_json = _canonical_json(clean_payload)
        event_id = _nonempty(event_id or str(uuid.uuid4()), "event_id")
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                self.verify()
                if expected_latest is not None:
                    expected_type, expected_hash = expected_latest
                    latest = self._connection.execute(
                        "SELECT event_hash FROM scientia_events WHERE event_type=? "
                        "ORDER BY sequence DESC LIMIT 1", (expected_type,)
                    ).fetchone()
                    if (None if latest is None else latest[0]) != expected_hash:
                        raise LedgerConflictError("archive is stale; reopen it before writing")
                existing = self._connection.execute(
                    "SELECT sequence,event_id,event_type,payload_json,previous_hash,event_hash,recorded_at "
                    "FROM scientia_events WHERE event_id=?", (event_id,)
                ).fetchone()
                if existing is not None:
                    if existing[2] != event_type or existing[3] != payload_json:
                        raise LedgerConflictError(f"event_id {event_id!r} already identifies different content")
                    self._connection.execute("COMMIT")
                    return LedgerEvent(int(existing[0]), existing[1], existing[2],
                                       _freeze(json.loads(existing[3])), existing[4], existing[5], existing[6])
                tail = self._connection.execute(
                    "SELECT sequence,event_hash FROM scientia_events ORDER BY sequence DESC LIMIT 1"
                ).fetchone()
                sequence = 1 if tail is None else int(tail[0]) + 1
                previous_hash = GENESIS_HASH if tail is None else tail[1]
                recorded_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
                digest = _event_hash(sequence, event_id, event_type, clean_payload,
                                     previous_hash, recorded_at)
                self._connection.execute(
                    "INSERT INTO scientia_events(sequence,event_id,event_type,payload_json,previous_hash,event_hash,recorded_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (sequence, event_id, event_type, payload_json, previous_hash, digest, recorded_at),
                )
                self._connection.execute("COMMIT")
            except Exception:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise
            return LedgerEvent(sequence, event_id, event_type, _freeze(clean_payload),
                               previous_hash, digest, recorded_at)


class HypothesisArchive:
    """Maintain rival hypotheses and select experiments by expected information gain.

    The archive never promotes a hypothesis to scientific truth. It stores a
    posterior conditional on the supplied likelihood model and selected
    observations. A domain-specific independent referee must still adjudicate
    any scientific claim.
    """

    REGISTRATION_EVENT = "scientia_x.hypotheses_registered"
    SELECTION_EVENT = "scientia_x.experiment_selected"
    OBSERVATION_EVENT = "scientia_x.observation_recorded"

    def __init__(self, hypotheses: Iterable[Hypothesis], *,
                 ledger: EvidenceLedger | None = None) -> None:
        entries = tuple(hypotheses)
        if len(entries) < 2:
            raise ValueError("at least two competing hypotheses are required")
        if any(not isinstance(item, Hypothesis) for item in entries):
            raise TypeError("hypotheses must contain Hypothesis values")
        ids = [item.hypothesis_id for item in entries]
        if len(set(ids)) != len(ids):
            raise ValueError("hypothesis_id values must be unique")
        self.hypotheses = tuple(sorted(entries, key=lambda item: item.hypothesis_id))
        total = sum(item.prior for item in self.hypotheses)
        self._initial = {item.hypothesis_id: item.prior / total for item in self.hypotheses}
        self._posterior = dict(self._initial)
        self._latest_observation_hash: str | None = None
        self.ledger = ledger or EvidenceLedger()
        self._lock = threading.RLock()
        self._restore_or_register()

    @property
    @_archive_synchronized
    def posterior(self) -> Mapping[str, float]:
        return MappingProxyType(dict(self._posterior))

    @property
    @_archive_synchronized
    def entropy_bits(self) -> float:
        return _entropy_bits(self._posterior.values())

    def _registration_payload(self) -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION,
                "hypotheses": [item.to_dict() for item in self.hypotheses],
                "normalised_initial_prior": dict(self._initial)}

    def _restore_or_register(self) -> None:
        events = self.ledger.events
        expected = self._registration_payload()
        if not events:
            self.ledger.append(self.REGISTRATION_EVENT, expected,
                               event_id="scientia-x:hypotheses:v1")
            return
        first = events[0]
        if first.event_type != self.REGISTRATION_EVENT or _canonical_json(_thaw(first.payload)) != _canonical_json(expected):
            raise LedgerConflictError("ledger belongs to a different hypothesis set")
        for event in events[1:]:
            if event.event_type == self.OBSERVATION_EVENT:
                self._replay_observation(_thaw(event.payload))
                self._latest_observation_hash = event.event_hash

    def _validated_experiment(self, experiment: Experiment) -> None:
        if not isinstance(experiment, Experiment):
            raise TypeError("experiment must be an Experiment")
        if set(experiment.likelihoods) != set(self._posterior):
            raise ValueError("experiment must define likelihoods for exactly the registered hypotheses")

    @_archive_synchronized
    def score_experiments(self, experiments: Iterable[Experiment]) -> tuple[ExperimentScore, ...]:
        """Rank experiments by expected information gain per unit cost."""
        scores: list[ExperimentScore] = []
        seen: set[str] = set()
        prior_entropy = self.entropy_bits
        for experiment in experiments:
            self._validated_experiment(experiment)
            if experiment.experiment_id in seen:
                raise ValueError(f"duplicate experiment_id {experiment.experiment_id!r}")
            seen.add(experiment.experiment_id)
            expected_entropy = 0.0
            for outcome in experiment.outcomes:
                p_outcome = sum(self._posterior[hid] * experiment.likelihoods[hid][outcome]
                                for hid in self._posterior)
                if p_outcome <= 0.0:
                    continue
                conditional = {
                    hid: self._posterior[hid] * experiment.likelihoods[hid][outcome] / p_outcome
                    for hid in self._posterior
                }
                expected_entropy += p_outcome * _entropy_bits(conditional.values())
            information_gain = max(0.0, prior_entropy - expected_entropy)
            scores.append(ExperimentScore(
                experiment.experiment_id, information_gain, expected_entropy,
                experiment.cost, information_gain / experiment.cost,
            ))
        return tuple(sorted(scores, key=lambda item: (-item.information_per_cost,
                                                       -item.expected_information_gain_bits,
                                                       item.experiment_id)))

    @_archive_synchronized
    def select_next_experiment(self, experiments: Iterable[Experiment], *,
                               max_cost: float | None = None,
                               min_information_gain_bits: float = 1e-12) -> ExperimentScore | None:
        """Select the best affordable discriminating experiment; never force a zero-gain test."""
        if max_cost is not None and (not _finite_real(max_cost) or float(max_cost) <= 0.0):
            raise ValueError("max_cost must be a finite positive number")
        if (not _finite_real(min_information_gain_bits)
                or float(min_information_gain_bits) < 0.0):
            raise ValueError("min_information_gain_bits must be finite and non-negative")
        eligible = [item for item in experiments if max_cost is None or item.cost <= float(max_cost)]
        ranked = [
            score for score in self.score_experiments(eligible)
            if score.expected_information_gain_bits > float(min_information_gain_bits)
        ]
        if not ranked:
            return None
        selected = ranked[0]
        experiment = next(item for item in eligible if item.experiment_id == selected.experiment_id)
        self.ledger.append(self.SELECTION_EVENT, {
            "experiment": experiment.to_dict(),
            "posterior_before": dict(self._posterior),
            "expected_information_gain_bits": selected.expected_information_gain_bits,
            "expected_posterior_entropy_bits": selected.expected_posterior_entropy_bits,
            "cost": selected.cost,
            "information_per_cost": selected.information_per_cost,
        }, expected_latest=(self.OBSERVATION_EVENT, self._latest_observation_hash))
        return selected

    def _posterior_after(self, experiment: Experiment, outcome: str) -> tuple[dict[str, float], float]:
        if outcome not in experiment.outcomes:
            raise ValueError(f"outcome {outcome!r} is not defined by experiment {experiment.experiment_id!r}")
        weights = {hid: self._posterior[hid] * experiment.likelihoods[hid][outcome]
                   for hid in self._posterior}
        evidence_probability = sum(weights.values())
        if evidence_probability <= 0.0 or not math.isfinite(evidence_probability):
            raise InconsistentObservationError(
                "observed outcome has zero likelihood under every registered hypothesis"
            )
        posterior = {hid: weight / evidence_probability for hid, weight in weights.items()}
        return posterior, evidence_probability

    @_archive_synchronized
    def observe(self, experiment: Experiment, outcome: str, *, observation_id: str,
                details: Mapping[str, Any] | None = None) -> PosteriorSnapshot:
        """Record one actual observation and update the posterior exactly once."""
        self._validated_experiment(experiment)
        observation_id = _nonempty(observation_id, "observation_id")
        event_id = f"scientia-x:observation:{observation_id}"
        if self.ledger.get_event(event_id) is not None:
            raise DuplicateObservationError(f"observation_id {observation_id!r} has already been recorded")
        clean_details = _json_copy(dict(details or {}))
        posterior, evidence_probability = self._posterior_after(experiment, outcome)
        payload = {
            "schema_version": SCHEMA_VERSION,
            "observation_id": observation_id,
            "experiment": experiment.to_dict(),
            "outcome": outcome,
            "details": clean_details,
            "posterior_before": dict(self._posterior),
            "outcome_probability": evidence_probability,
            "posterior_after": posterior,
        }
        event = self.ledger.append(
            self.OBSERVATION_EVENT, payload, event_id=event_id,
            expected_latest=(self.OBSERVATION_EVENT, self._latest_observation_hash),
        )
        self._posterior = posterior
        self._latest_observation_hash = event.event_hash
        return PosteriorSnapshot(observation_id, experiment.experiment_id, outcome,
                                 evidence_probability, MappingProxyType(dict(posterior)))

    def _replay_observation(self, payload: Mapping[str, Any]) -> None:
        if payload.get("schema_version") != SCHEMA_VERSION:
            raise LedgerIntegrityError("unsupported observation event schema")
        before = payload.get("posterior_before")
        if not isinstance(before, Mapping) or set(before) != set(self._posterior):
            raise LedgerIntegrityError("observation event has an invalid prior state")
        for hid, value in before.items():
            if not math.isclose(float(value), self._posterior[hid], rel_tol=0.0, abs_tol=1e-12):
                raise LedgerIntegrityError("observation event prior does not match replayed state")
        try:
            experiment = Experiment.from_dict(payload["experiment"])
            self._validated_experiment(experiment)
            posterior, probability = self._posterior_after(experiment, payload["outcome"])
        except (KeyError, TypeError, ValueError, InconsistentObservationError) as exc:
            raise LedgerIntegrityError(f"invalid observation event: {exc}") from exc
        if not math.isclose(probability, float(payload["outcome_probability"]),
                            rel_tol=0.0, abs_tol=1e-12):
            raise LedgerIntegrityError("observation event likelihood does not replay")
        recorded = payload.get("posterior_after")
        if not isinstance(recorded, Mapping) or set(recorded) != set(posterior):
            raise LedgerIntegrityError("observation event posterior is malformed")
        if any(not math.isclose(float(recorded[hid]), posterior[hid], rel_tol=0.0, abs_tol=1e-12)
               for hid in posterior):
            raise LedgerIntegrityError("observation event posterior does not replay")
        self._posterior = posterior
