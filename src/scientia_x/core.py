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

    verify() always reads and checks every event. Reading events and
    appending check the whole chain too, unless SQLite reports that the
    database has not changed since this object last checked all of it
    (_change_marker): no commit by another connection, no change of schema,
    and no row changed through this connection other than the appends this
    object made itself. Appending to a ledger that nobody else is writing
    therefore costs the same however long the ledger is. full_verifications
    counts the complete checks made.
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
        # (other connections' commits, schema changes, rows changed here) when
        # the whole chain was last checked; None when it must be checked again.
        self._verified_marker: tuple[int, int, int] | None = None
        self.full_verifications = 0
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

    def _change_marker(self) -> tuple[int, int, int]:
        """What SQLite reports about changes to this database.

        PRAGMA data_version changes when any other connection commits, in
        this process or another. PRAGMA schema_version changes when a table
        or trigger is created or dropped. total_changes counts the rows this
        connection has inserted, updated or deleted. If none of the three has
        moved, nothing has been changed through SQLite since they were read.
        A change written into the file behind SQLite's back is not covered;
        it is found the next time the ledger is opened or verify() is called.
        """
        data_version = self._connection.execute("PRAGMA data_version").fetchone()[0]
        schema_version = self._connection.execute("PRAGMA schema_version").fetchone()[0]
        return int(data_version), int(schema_version), int(self._connection.total_changes)

    def _verify_if_changed(self) -> bool:
        """Check the whole chain unless nothing has changed since it was last checked."""
        with self._lock:
            if (
                self._verified_marker is not None
                and self._change_marker() == self._verified_marker
            ):
                return True
            return self.verify()

    @property
    def events(self) -> tuple[LedgerEvent, ...]:
        with self._lock:
            self._verify_if_changed()
            rows = self._rows()
            return tuple(LedgerEvent(int(row[0]), row[1], row[2], _freeze(json.loads(row[3])),
                                     row[4], row[5], row[6]) for row in rows)

    def get_event(self, event_id: str) -> LedgerEvent | None:
        event_id = _nonempty(event_id, "event_id")
        with self._lock:
            self._verify_if_changed()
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
            # Read before the rows: if anything changes while they are being
            # checked, the marker is already out of date and the next call
            # checks everything again.
            self._verified_marker = None
            marker = self._change_marker()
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
            self.full_verifications += 1
            self._verified_marker = marker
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
                self._verify_if_changed()
                verified = self._verified_marker
                if expected_latest is not None:
                    expected_type, expected_hash = expected_latest
                    if expected_type == "*":
                        latest = self._connection.execute(
                            "SELECT event_hash FROM scientia_events "
                            "ORDER BY sequence DESC LIMIT 1"
                        ).fetchone()
                    else:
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
                # The row just added was built from the verified tail inside
                # this transaction, so the chain is still verified if that
                # row is the only thing that has changed. Anything else, and
                # the next read or append checks everything.
                after = self._change_marker()
                self._verified_marker = (
                    after
                    if verified is not None
                    and after == (verified[0], verified[1], verified[2] + 1)
                    else None
                )
            except Exception:
                self._verified_marker = None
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
    PLAN_EVENT = "scientia_x.adaptive_policy_planned"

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
        registration_events = [
            event for event in events if event.event_type == self.REGISTRATION_EVENT
        ]
        archive_event_types = {
            self.OBSERVATION_EVENT,
            self.SELECTION_EVENT,
            self.PLAN_EVENT,
        }
        if not registration_events:
            if any(event.event_type in archive_event_types for event in events):
                raise LedgerIntegrityError(
                    "hypothesis-specific evidence exists without a registration event"
                )
            self.ledger.append(
                self.REGISTRATION_EVENT,
                expected,
                event_id="scientia-x:hypotheses:v1",
            )
            events = self.ledger.events
            registration_events = [
                event for event in events if event.event_type == self.REGISTRATION_EVENT
            ]
        if len(registration_events) != 1:
            raise LedgerConflictError("ledger contains multiple hypothesis registration events")
        registration = registration_events[0]
        if _canonical_json(_thaw(registration.payload)) != _canonical_json(expected):
            raise LedgerConflictError("ledger belongs to a different hypothesis set")
        if any(
            event.event_type in archive_event_types
            and event.sequence < registration.sequence
            for event in events
        ):
            raise LedgerIntegrityError(
                "hypothesis-specific evidence predates its registration event"
            )
        for event in events:
            if event.sequence <= registration.sequence:
                continue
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


    @_archive_synchronized
    def plan_adaptive_experiments(
        self,
        experiments: Iterable[Experiment],
        *,
        total_budget: float,
        max_search_nodes: int = 20_000,
        max_depth: int | None = None,
        entropy_tolerance_bits: float = 1e-12,
    ) -> dict[str, Any]:
        """Find an exact outcome-adaptive experiment policy under a hard cost budget.

        Dynamic programming minimizes expected terminal posterior entropy. Each
        experiment can be used at most once on each path. The planner accounts
        for outcome-dependent follow-up choices, unlike one-step EIG-per-cost
        ranking. Stopping is always allowed.

        The finite search is explicitly bounded. If max_search_nodes is
        exceeded, this method returns UNRESOLVED_SEARCH_BUDGET with no partial
        policy. The chosen policy is hash-committed to the evidence ledger;
        only its digest and inputs are stored, while the returned value contains
        the full outcome tree.
        """
        if not _finite_real(total_budget) or float(total_budget) < 0.0:
            raise ValueError("total_budget must be a finite non-negative number")
        if (isinstance(max_search_nodes, bool) or not isinstance(max_search_nodes, int)
                or max_search_nodes < 1):
            raise ValueError("max_search_nodes must be a positive integer")
        if (max_depth is not None
                and (isinstance(max_depth, bool) or not isinstance(max_depth, int)
                     or max_depth < 0)):
            raise ValueError("max_depth must be a non-negative integer or None")
        if (not _finite_real(entropy_tolerance_bits)
                or float(entropy_tolerance_bits) < 0.0):
            raise ValueError("entropy_tolerance_bits must be finite and non-negative")

        bank = tuple(sorted(tuple(experiments), key=lambda item: getattr(item, "experiment_id", "")))
        seen: set[str] = set()
        for experiment in bank:
            self._validated_experiment(experiment)
            if experiment.experiment_id in seen:
                raise ValueError(f"duplicate experiment_id {experiment.experiment_id!r}")
            seen.add(experiment.experiment_id)

        budget = float(total_budget)
        tolerance = float(entropy_tolerance_bits)
        depth_limit = len(bank) if max_depth is None else min(max_depth, len(bank))
        hypothesis_ids = tuple(sorted(self._posterior))
        initial_posterior = tuple(float(self._posterior[hid]) for hid in hypothesis_ids)
        full_mask = (1 << len(bank)) - 1
        cache: dict[tuple[tuple[float, ...], int], tuple[float, float, dict[str, Any] | None]] = {}
        states_evaluated = 0

        class _SearchLimitExceeded(Exception):
            pass

        def visit(
            posterior: tuple[float, ...],
            available_mask: int,
        ) -> tuple[float, float, dict[str, Any] | None]:
            nonlocal states_evaluated
            key = (posterior, available_mask)
            cached = cache.get(key)
            if cached is not None:
                return cached

            states_evaluated += 1
            if states_evaluated > max_search_nodes:
                raise _SearchLimitExceeded

            current_entropy = _entropy_bits(posterior)
            selected_depth = len(bank) - available_mask.bit_count()
            if available_mask == 0 or selected_depth >= depth_limit:
                result = (current_entropy, 0.0, None)
                cache[key] = result
                return result

            spent_cost = math.fsum(
                bank[index].cost
                for index in range(len(bank))
                if not (available_mask & (1 << index))
            )
            remaining_budget = max(0.0, budget - spent_cost)
            best_entropy = current_entropy
            best_expected_cost = 0.0
            best_experiment_id: str | None = None
            best_policy: dict[str, Any] | None = None

            for index, experiment in enumerate(bank):
                bit = 1 << index
                if not (available_mask & bit):
                    continue
                if experiment.cost > remaining_budget + 1e-12:
                    continue

                next_mask = available_mask & ~bit
                expected_entropy_terms: list[float] = []
                expected_cost_terms: list[float] = []
                branches: dict[str, Any] = {}

                for outcome in experiment.outcomes:
                    outcome_probability = math.fsum(
                        posterior[position]
                        * experiment.likelihoods[hypothesis_id][outcome]
                        for position, hypothesis_id in enumerate(hypothesis_ids)
                    )
                    if outcome_probability <= 0.0:
                        branches[outcome] = {
                            "probability": 0.0,
                            "posterior_after": None,
                            "next": None,
                        }
                        continue

                    posterior_after = tuple(
                        posterior[position]
                        * experiment.likelihoods[hypothesis_id][outcome]
                        / outcome_probability
                        for position, hypothesis_id in enumerate(hypothesis_ids)
                    )
                    child_entropy, child_cost, child_policy = visit(
                        posterior_after, next_mask
                    )
                    expected_entropy_terms.append(outcome_probability * child_entropy)
                    expected_cost_terms.append(outcome_probability * child_cost)
                    branches[outcome] = {
                        "probability": outcome_probability,
                        "posterior_after": {
                            hid: posterior_after[position]
                            for position, hid in enumerate(hypothesis_ids)
                        },
                        "next": child_policy,
                    }

                candidate_entropy = math.fsum(expected_entropy_terms)
                candidate_cost = experiment.cost + math.fsum(expected_cost_terms)
                if candidate_entropy >= current_entropy - tolerance:
                    continue

                better = best_experiment_id is None
                if best_experiment_id is not None:
                    if candidate_entropy < best_entropy - tolerance:
                        better = True
                    elif abs(candidate_entropy - best_entropy) <= tolerance:
                        if candidate_cost < best_expected_cost - 1e-12:
                            better = True
                        elif (abs(candidate_cost - best_expected_cost) <= 1e-12
                              and experiment.experiment_id < best_experiment_id):
                            better = True

                if better:
                    best_entropy = candidate_entropy
                    best_expected_cost = candidate_cost
                    best_experiment_id = experiment.experiment_id
                    best_policy = {
                        "experiment_id": experiment.experiment_id,
                        "experiment_cost": experiment.cost,
                        "posterior_before": {
                            hid: posterior[position]
                            for position, hid in enumerate(hypothesis_ids)
                        },
                        "remaining_budget_before": remaining_budget,
                        "expected_terminal_entropy_bits": candidate_entropy,
                        "expected_additional_cost": candidate_cost,
                        "expected_information_gain_bits": max(
                            0.0, current_entropy - candidate_entropy
                        ),
                        "branches": branches,
                    }

            result = (best_entropy, best_expected_cost, best_policy)
            cache[key] = result
            return result

        status: str
        expected_terminal_entropy: float | None
        expected_cost: float | None
        policy: dict[str, Any] | None
        try:
            expected_terminal_entropy, expected_cost, policy = visit(
                initial_posterior, full_mask
            )
            status = "PLANNED" if policy is not None else "NO_INFORMATIVE_PLAN"
        except _SearchLimitExceeded:
            status = "UNRESOLVED_SEARCH_BUDGET"
            expected_terminal_entropy = None
            expected_cost = None
            policy = None

        prior_entropy = _entropy_bits(initial_posterior)
        expected_information_gain = (
            None if expected_terminal_entropy is None
            else max(0.0, prior_entropy - expected_terminal_entropy)
        )
        policy_sha256 = (
            hashlib.sha256(_canonical_json(policy).encode("utf-8")).hexdigest()
            if policy is not None else None
        )
        first_experiment_id = policy["experiment_id"] if policy is not None else None
        result = {
            "status": status,
            "planner": "exact_adaptive_expected_entropy_dp_v1",
            "posterior_before": {
                hid: self._posterior[hid] for hid in hypothesis_ids
            },
            "total_budget": budget,
            "max_depth": depth_limit,
            "max_search_nodes": max_search_nodes,
            "states_evaluated": states_evaluated,
            "expected_terminal_entropy_bits": expected_terminal_entropy,
            "expected_information_gain_bits": expected_information_gain,
            "expected_cost": expected_cost,
            "first_experiment_id": first_experiment_id,
            "policy_sha256": policy_sha256,
            "policy": policy,
        }
        self.ledger.append(self.PLAN_EVENT, {
            "schema_version": SCHEMA_VERSION,
            "planner": result["planner"],
            "status": status,
            "posterior_before": dict(result["posterior_before"]),
            "experiment_bank": [experiment.to_dict() for experiment in bank],
            "total_budget": budget,
            "max_depth": depth_limit,
            "max_search_nodes": max_search_nodes,
            "states_evaluated": states_evaluated,
            "expected_terminal_entropy_bits": expected_terminal_entropy,
            "expected_information_gain_bits": expected_information_gain,
            "expected_cost": expected_cost,
            "first_experiment_id": first_experiment_id,
            "policy_sha256": policy_sha256,
        }, expected_latest=(self.OBSERVATION_EVENT, self._latest_observation_hash))
        return result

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
