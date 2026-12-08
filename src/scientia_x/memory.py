"""Persistent proposal and validation memory for SCIENTIA-X.

This store is deliberately separate from HypothesisArchive: it can retain
candidate proposals from many runs without silently changing the hypothesis
universe or reinterpreting a posterior. Independent validation receipts are
stored as separate events and are not fed back into a proposer automatically.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import numbers
import re
from types import MappingProxyType
from typing import Any, Mapping

from .core import EvidenceLedger, LedgerIntegrityError
from .proposers import (
    PROPOSER_API_VERSION,
    WORK_UNIT_MODEL,
    EvolutionarySearchCheckpoint,
    ProposalBatch,
    expression_complexity,
    expression_text,
)

MEMORY_SCHEMA_VERSION = 1
PROPOSAL_BATCH_EVENT = "scientia_x.proposal_batch_archived"
CANDIDATE_VALIDATION_EVENT = "scientia_x.candidate_validation_recorded"
EVOLUTIONARY_CHECKPOINT_EVENT = "scientia_x.evolutionary_checkpoint_saved"
ALLOCATION_DECISION_EVENT = "scientia_x.compute_allocation_decided"
ALLOCATION_DECISION_SCHEMA_VERSION = 1
_VALIDATION_OUTCOMES = frozenset({"PASS", "FAIL", "INCONCLUSIVE"})
_STOP_REASONS = frozenset({
    "evaluation_budget_exhausted",
    "work_budget_exhausted",
    "search_space_exhausted",
    "search_attempt_limit_reached",
    "search_stopped",
})


class ProposalMemoryError(ValueError):
    """Invalid proposal or independent validation record."""


@dataclass(frozen=True)
class ArchivedProposalBatch:
    problem_id: str
    proposer_id: str
    seed: int
    evaluation_budget: int
    evaluations: int
    work_budget: int | None
    work_used: int
    work_unit_model: str
    stop_reason: str
    candidates: tuple[Mapping[str, Any], ...]
    batch_digest: str
    event_hash: str
    recorded_at: str


@dataclass(frozen=True)
class CandidateOccurrence:
    candidate_id: str
    problem_id: str
    proposer_id: str
    seed: int
    evaluation_index: int
    training_mse: float
    expression: str
    expression_digest: str
    representation: Any
    variables: tuple[str, ...]
    batch_digest: str
    event_hash: str


@dataclass(frozen=True)
class CandidateValidation:
    candidate_id: str
    problem_id: str
    protocol_id: str
    evaluator_id: str
    dataset_digest: str
    replicate_id: str
    outcome: str
    metrics: Mapping[str, float]
    details: Mapping[str, Any]
    receipt_digest: str
    event_hash: str
    recorded_at: str


@dataclass(frozen=True)
class AllocationDecisionRecord:
    run_id: str
    context_id: str
    configuration_digest: str
    decision_index: int
    policy_id: str
    proposer_id: str
    seed: int
    available_work_units: int
    work_units: int
    selection_mode: str
    observations_before: int
    posterior_alpha: float
    posterior_beta: float
    posterior_mean: float
    sampled_success_probability: float | None
    decision_digest: str
    event_hash: str
    recorded_at: str


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _canonical(value: Any) -> str:
    try:
        return json.dumps(
            _plain(value), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ProposalMemoryError(f"value is not finite JSON data: {exc}") from exc


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _nonempty(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ProposalMemoryError(f"{label} must be a non-empty string")
    return value.strip()


def _finite_real(value: Any, label: str) -> float:
    if not isinstance(value, numbers.Real) or isinstance(value, bool):
        raise ProposalMemoryError(f"{label} must be a finite real number")
    number = float(value)
    if not math.isfinite(number):
        raise ProposalMemoryError(f"{label} must be a finite real number")
    return number


def _validate_allocation_decision_record(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ProposalMemoryError("allocation decision must be a mapping")
    decision = _plain(value)
    context_id = _nonempty(decision.get("context_id"), "context_id")
    policy_id = _nonempty(decision.get("policy_id"), "policy_id")
    configuration_digest = decision.get("configuration_digest")
    if not isinstance(configuration_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", configuration_digest):
        raise ProposalMemoryError("configuration_digest must be a lowercase SHA-256 digest")
    proposer_id = _nonempty(decision.get("proposer_id"), "proposer_id")
    decision_index = decision.get("decision_index")
    seed = decision.get("seed")
    available = decision.get("available_work_units")
    work_units = decision.get("work_units")
    observations = decision.get("observations_before")
    if isinstance(decision_index, bool) or not isinstance(decision_index, int) or decision_index < 1:
        raise ProposalMemoryError("decision_index must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ProposalMemoryError("allocation seed must be an integer")
    if isinstance(available, bool) or not isinstance(available, int) or available < 1:
        raise ProposalMemoryError("available_work_units must be a positive integer")
    if isinstance(work_units, bool) or not isinstance(work_units, int) or not 1 <= work_units <= available:
        raise ProposalMemoryError("allocated work must be positive and within available work")
    if isinstance(observations, bool) or not isinstance(observations, int) or observations < 0:
        raise ProposalMemoryError("observations_before must be a non-negative integer")
    mode = decision.get("selection_mode")
    if not isinstance(mode, str) or mode not in {"minimum_exploration", "beta_thompson_sampling"}:
        raise ProposalMemoryError("unknown allocation selection mode")
    alpha = _finite_real(decision.get("posterior_alpha"), "posterior_alpha")
    beta = _finite_real(decision.get("posterior_beta"), "posterior_beta")
    mean = _finite_real(decision.get("posterior_mean"), "posterior_mean")
    if alpha <= 0.0 or beta <= 0.0 or not 0.0 <= mean <= 1.0:
        raise ProposalMemoryError("invalid Beta posterior parameters")
    if not math.isclose(mean, alpha / (alpha + beta), rel_tol=0.0, abs_tol=1e-12):
        raise ProposalMemoryError("posterior_mean does not match Beta parameters")
    sampled = decision.get("sampled_success_probability")
    if sampled is not None:
        sampled = _finite_real(sampled, "sampled_success_probability")
        if not 0.0 <= sampled <= 1.0:
            raise ProposalMemoryError("sampled_success_probability must be in [0, 1]")
    if mode == "minimum_exploration" and sampled is not None:
        raise ProposalMemoryError("exploration decisions cannot carry a Thompson sample")
    if mode == "beta_thompson_sampling" and sampled is None:
        raise ProposalMemoryError("Thompson decisions must record their sampled probability")
    return {
        "decision_index": decision_index,
        "context_id": context_id,
        "configuration_digest": configuration_digest,
        "policy_id": policy_id,
        "proposer_id": proposer_id,
        "seed": seed,
        "available_work_units": available,
        "work_units": work_units,
        "selection_mode": mode,
        "observations_before": observations,
        "posterior_alpha": alpha,
        "posterior_beta": beta,
        "posterior_mean": mean,
        "sampled_success_probability": sampled,
    }


def _validate_batch_record(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ProposalMemoryError("proposal batch must be a mapping")
    batch = _plain(value)
    if batch.get("api_version") != PROPOSER_API_VERSION:
        raise ProposalMemoryError("unsupported proposer API version")
    problem_id = _nonempty(batch.get("problem_id"), "problem_id")
    proposer_id = _nonempty(batch.get("proposer_id"), "proposer_id")
    seed = batch.get("seed")
    evaluation_budget = batch.get("evaluation_budget")
    evaluations = batch.get("evaluations")
    work_budget = batch.get("work_budget")
    work_used = batch.get("work_used")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ProposalMemoryError("seed must be an integer")
    if (
        isinstance(evaluation_budget, bool) or not isinstance(evaluation_budget, int)
        or evaluation_budget < 1
    ):
        raise ProposalMemoryError("evaluation_budget must be a positive integer")
    if isinstance(evaluations, bool) or not isinstance(evaluations, int) or not 0 <= evaluations <= evaluation_budget:
        raise ProposalMemoryError("evaluations must be within the candidate safety budget")
    if work_budget is not None and (
        isinstance(work_budget, bool) or not isinstance(work_budget, int) or work_budget < 1
    ):
        raise ProposalMemoryError("work_budget must be null or a positive integer")
    if isinstance(work_used, bool) or not isinstance(work_used, int) or work_used < 0:
        raise ProposalMemoryError("work_used must be a non-negative integer")
    if work_budget is not None and work_used > work_budget:
        raise ProposalMemoryError("work_used exceeds work_budget")
    if batch.get("work_unit_model") != WORK_UNIT_MODEL:
        raise ProposalMemoryError("unsupported static-work model")
    if not isinstance(batch.get("stop_reason"), str) or batch["stop_reason"] not in _STOP_REASONS:
        raise ProposalMemoryError("unknown proposal stop reason")
    candidates = batch.get("candidates")
    if not isinstance(candidates, list) or len(candidates) > evaluations:
        raise ProposalMemoryError("candidate list is malformed or exceeds evaluations")

    seen_ids: set[str] = set()
    seen_indices: set[int] = set()
    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            raise ProposalMemoryError("candidate records must be mappings")
        candidate_id = _nonempty(candidate.get("candidate_id"), "candidate_id")
        if candidate_id in seen_ids:
            raise ProposalMemoryError("candidate IDs must be unique within a batch")
        seen_ids.add(candidate_id)
        if candidate.get("problem_id") != problem_id or candidate.get("proposer_id") != proposer_id:
            raise ProposalMemoryError("candidate provenance does not match its proposal batch")
        if candidate.get("seed") != seed:
            raise ProposalMemoryError("candidate seed does not match its proposal batch")
        index = candidate.get("evaluation_index")
        if isinstance(index, bool) or not isinstance(index, int) or not 1 <= index <= evaluations:
            raise ProposalMemoryError("candidate evaluation_index is outside the evaluation ledger")
        if index in seen_indices:
            raise ProposalMemoryError("candidate evaluation indexes must be unique")
        seen_indices.add(index)
        expression = _nonempty(candidate.get("expression"), "expression")
        expression_digest = candidate.get("expression_digest")
        expected_expression_digest = hashlib.sha256(expression.encode("utf-8")).hexdigest()
        if expression_digest != expected_expression_digest:
            raise ProposalMemoryError("candidate expression digest mismatch")
        representation = candidate.get("representation")
        if representation is None or expression_text(representation) != expression:
            raise ProposalMemoryError("candidate representation does not match expression text")
        variables = candidate.get("variables")
        if (
            not isinstance(variables, list)
            or not variables
            or any(not isinstance(item, str) or not item for item in variables)
            or len(set(variables)) != len(variables)
        ):
            raise ProposalMemoryError("candidate variables must be a non-empty unique list")
        expected_candidate_id = "hyp-" + hashlib.sha256(
            (problem_id + "\0" + expression).encode("utf-8")
        ).hexdigest()[:20]
        if candidate_id != expected_candidate_id:
            raise ProposalMemoryError("candidate ID is not bound to problem and expression")
        complexity = candidate.get("complexity")
        if isinstance(complexity, bool) or not isinstance(complexity, int) or complexity < 1:
            raise ProposalMemoryError("candidate complexity must be a positive integer")
        if complexity != expression_complexity(representation):
            raise ProposalMemoryError("candidate complexity does not match its representation")
        training_mse = _finite_real(candidate.get("training_mse"), "training_mse")
        if training_mse < 0.0:
            raise ProposalMemoryError("training_mse cannot be negative")
        metadata = candidate.get("metadata")
        if not isinstance(metadata, Mapping):
            raise ProposalMemoryError("candidate metadata must be a mapping")

    return batch


class ProposalMemory:
    """Append-only memory of proposal batches and independent validation events."""

    def __init__(self, ledger: EvidenceLedger) -> None:
        if not isinstance(ledger, EvidenceLedger):
            raise TypeError("ledger must be an EvidenceLedger")
        self.ledger = ledger

    def archive_batch(self, batch: ProposalBatch):
        """Persist a complete proposal batch, including empty/failed searches."""
        if not isinstance(batch, ProposalBatch):
            raise TypeError("batch must be a ProposalBatch")
        serialised = _validate_batch_record(batch.to_dict())
        batch_digest = _digest(serialised)
        payload = {
            "schema_version": MEMORY_SCHEMA_VERSION,
            "batch": serialised,
            "batch_digest": batch_digest,
        }
        return self.ledger.append(
            PROPOSAL_BATCH_EVENT,
            payload,
            event_id=f"scientia-x:proposal-batch:{batch_digest}",
        )

    def batches(self, *, problem_id: str | None = None) -> tuple[ArchivedProposalBatch, ...]:
        """Replay archived batches in original ledger order and verify each digest."""
        result: list[ArchivedProposalBatch] = []
        for event in self.ledger.events:
            if event.event_type != PROPOSAL_BATCH_EVENT:
                continue
            payload = _plain(event.payload)
            if payload.get("schema_version") != MEMORY_SCHEMA_VERSION:
                raise LedgerIntegrityError("unsupported proposal-memory schema")
            batch = _validate_batch_record(payload.get("batch"))
            batch_digest = _digest(batch)
            if payload.get("batch_digest") != batch_digest:
                raise LedgerIntegrityError(
                    f"proposal batch digest mismatch at ledger event {event.sequence}"
                )
            if problem_id is not None and batch["problem_id"] != problem_id:
                continue
            result.append(ArchivedProposalBatch(
                problem_id=batch["problem_id"],
                proposer_id=batch["proposer_id"],
                seed=batch["seed"],
                evaluation_budget=batch["evaluation_budget"],
                evaluations=batch["evaluations"],
                work_budget=batch["work_budget"],
                work_used=batch["work_used"],
                work_unit_model=batch["work_unit_model"],
                stop_reason=batch["stop_reason"],
                candidates=tuple(_freeze(candidate) for candidate in batch["candidates"]),
                batch_digest=batch_digest,
                event_hash=event.event_hash,
                recorded_at=event.recorded_at,
            ))
        return tuple(result)

    def candidate_occurrences(
        self, *, problem_id: str | None = None
    ) -> tuple[CandidateOccurrence, ...]:
        """Return every proposer occurrence; do not erase independent derivations."""
        result: list[CandidateOccurrence] = []
        for batch in self.batches(problem_id=problem_id):
            for candidate in batch.candidates:
                result.append(CandidateOccurrence(
                    candidate_id=candidate["candidate_id"],
                    problem_id=batch.problem_id,
                    proposer_id=batch.proposer_id,
                    seed=batch.seed,
                    evaluation_index=candidate["evaluation_index"],
                    training_mse=float(candidate["training_mse"]),
                    expression=candidate["expression"],
                    expression_digest=candidate["expression_digest"],
                    representation=_freeze(_plain(candidate["representation"])),
                    variables=tuple(candidate["variables"]),
                    batch_digest=batch.batch_digest,
                    event_hash=batch.event_hash,
                ))
        return tuple(result)

    def unique_candidates(
        self, *, problem_id: str | None = None
    ) -> tuple[Mapping[str, Any], ...]:
        """Deduplicate by problem-scoped identity while preserving all proposer lineage."""
        grouped: dict[str, dict[str, Any]] = {}
        for occurrence in self.candidate_occurrences(problem_id=problem_id):
            existing = grouped.get(occurrence.candidate_id)
            representation = _plain(occurrence.representation)
            if existing is None:
                grouped[occurrence.candidate_id] = {
                    "candidate_id": occurrence.candidate_id,
                    "problem_id": occurrence.problem_id,
                    "expression": occurrence.expression,
                    "expression_digest": occurrence.expression_digest,
                    "representation": representation,
                    "variables": list(occurrence.variables),
                    "observed_from": [],
                }
                existing = grouped[occurrence.candidate_id]
            elif (
                existing["expression"] != occurrence.expression
                or existing["expression_digest"] != occurrence.expression_digest
                or existing["representation"] != representation
                or existing["variables"] != list(occurrence.variables)
            ):
                raise LedgerIntegrityError(
                    f"conflicting representations for candidate {occurrence.candidate_id!r}"
                )
            existing["observed_from"].append({
                "proposer_id": occurrence.proposer_id,
                "seed": occurrence.seed,
                "evaluation_index": occurrence.evaluation_index,
                "training_mse": occurrence.training_mse,
                "batch_digest": occurrence.batch_digest,
                "event_hash": occurrence.event_hash,
            })
        return tuple(_freeze(grouped[key]) for key in sorted(grouped))

    def record_allocation_decision(
        self,
        run_id: str,
        decision: Mapping[str, Any],
    ):
        """Append one auditable proposer-compute decision before execution."""
        run_id = _nonempty(run_id, "run_id")
        clean_decision = _validate_allocation_decision_record(decision)
        decision_digest = _digest({
            "run_id": run_id,
            "decision": clean_decision,
        })
        payload = {
            "schema_version": ALLOCATION_DECISION_SCHEMA_VERSION,
            "run_id": run_id,
            "decision": clean_decision,
            "decision_digest": decision_digest,
        }
        event_id = (
            f"scientia-x:allocation:{run_id}:"
            f"{clean_decision['context_id']}:{clean_decision['decision_index']}"
        )
        existing = self.allocation_decisions(
            run_id=run_id,
            context_id=clean_decision["context_id"],
        )
        expected_index = len(existing) + 1
        if clean_decision["decision_index"] < expected_index:
            prior = existing[clean_decision["decision_index"] - 1]
            if prior.decision_digest != decision_digest:
                raise ProposalMemoryError(
                    "allocation decision index is already bound to different content"
                )
        elif clean_decision["decision_index"] > expected_index:
            raise ProposalMemoryError("allocation decisions must be appended contiguously")
        return self.ledger.append(
            ALLOCATION_DECISION_EVENT,
            payload,
            event_id=event_id,
        )

    def allocation_decisions(
        self,
        *,
        run_id: str | None = None,
        context_id: str | None = None,
    ) -> tuple[AllocationDecisionRecord, ...]:
        """Replay allocation choices, verifying digest and per-run sequence."""
        if run_id is not None:
            run_id = _nonempty(run_id, "run_id")
        if context_id is not None:
            context_id = _nonempty(context_id, "context_id")
        last_indices: dict[tuple[str, str], int] = {}
        results: list[AllocationDecisionRecord] = []
        for event in self.ledger.events:
            if event.event_type != ALLOCATION_DECISION_EVENT:
                continue
            payload = _plain(event.payload)
            if payload.get("schema_version") != ALLOCATION_DECISION_SCHEMA_VERSION:
                raise LedgerIntegrityError("unsupported allocation-decision schema")
            event_run_id = payload.get("run_id")
            try:
                event_run_id = _nonempty(event_run_id, "run_id")
                decision = _validate_allocation_decision_record(payload.get("decision"))
            except ProposalMemoryError as exc:
                raise LedgerIntegrityError(f"invalid allocation decision: {exc}") from exc
            decision_digest = payload.get("decision_digest")
            expected_digest = _digest({
                "run_id": event_run_id,
                "decision": decision,
            })
            if decision_digest != expected_digest:
                raise LedgerIntegrityError(
                    f"allocation decision digest mismatch at event {event.sequence}"
                )
            expected_event_id = (
                f"scientia-x:allocation:{event_run_id}:"
                f"{decision['context_id']}:{decision['decision_index']}"
            )
            if event.event_id != expected_event_id:
                raise LedgerIntegrityError(
                    f"allocation event identity mismatch at event {event.sequence}"
                )
            key = (event_run_id, decision["context_id"])
            expected_index = last_indices.get(key, 0) + 1
            if decision["decision_index"] != expected_index:
                raise LedgerIntegrityError(
                    f"non-contiguous allocation decision sequence for run {event_run_id!r}"
                )
            last_indices[key] = expected_index
            if run_id is not None and event_run_id != run_id:
                continue
            if context_id is not None and decision["context_id"] != context_id:
                continue
            results.append(AllocationDecisionRecord(
                run_id=event_run_id,
                context_id=decision["context_id"],
                configuration_digest=decision["configuration_digest"],
                decision_index=decision["decision_index"],
                policy_id=decision["policy_id"],
                proposer_id=decision["proposer_id"],
                seed=decision["seed"],
                available_work_units=decision["available_work_units"],
                work_units=decision["work_units"],
                selection_mode=decision["selection_mode"],
                observations_before=decision["observations_before"],
                posterior_alpha=decision["posterior_alpha"],
                posterior_beta=decision["posterior_beta"],
                posterior_mean=decision["posterior_mean"],
                sampled_success_probability=decision["sampled_success_probability"],
                decision_digest=decision_digest,
                event_hash=event.event_hash,
                recorded_at=event.recorded_at,
            ))
        return tuple(results)

    def save_evolutionary_checkpoint(
        self,
        run_id: str,
        checkpoint: EvolutionarySearchCheckpoint,
    ):
        """Append a validated evolutionary checkpoint for process-restart recovery."""
        run_id = _nonempty(run_id, "run_id")
        if not isinstance(checkpoint, EvolutionarySearchCheckpoint):
            raise TypeError("checkpoint must be an EvolutionarySearchCheckpoint")
        snapshot = checkpoint.to_dict()
        validated = EvolutionarySearchCheckpoint.from_dict(snapshot)
        payload = {
            "schema_version": MEMORY_SCHEMA_VERSION,
            "run_id": run_id,
            "problem_id": validated.problem_id,
            "proposer_id": validated.proposer_id,
            "checkpoint": snapshot,
        }
        record_digest = _digest(payload)
        return self.ledger.append(
            EVOLUTIONARY_CHECKPOINT_EVENT,
            {**payload, "record_digest": record_digest},
            event_id=(
                f"scientia-x:evolutionary-checkpoint:{run_id}:"
                f"{validated.proposer_id}:{record_digest}"
            ),
        )

    def load_latest_evolutionary_checkpoint(
        self,
        run_id: str,
        *,
        problem_id: str,
        proposer_id: str,
    ) -> EvolutionarySearchCheckpoint | None:
        """Load the newest verified checkpoint for one run/problem/proposer tuple."""
        run_id = _nonempty(run_id, "run_id")
        problem_id = _nonempty(problem_id, "problem_id")
        proposer_id = _nonempty(proposer_id, "proposer_id")
        latest: EvolutionarySearchCheckpoint | None = None
        for event in self.ledger.events:
            if event.event_type != EVOLUTIONARY_CHECKPOINT_EVENT:
                continue
            payload = _plain(event.payload)
            record_digest = payload.pop("record_digest", None)
            if not isinstance(record_digest, str) or record_digest != _digest(payload):
                raise LedgerIntegrityError(
                    f"evolutionary checkpoint event digest mismatch at event {event.sequence}"
                )
            if payload.get("schema_version") != MEMORY_SCHEMA_VERSION:
                raise LedgerIntegrityError("unsupported evolutionary checkpoint event schema")
            try:
                checkpoint = EvolutionarySearchCheckpoint.from_dict(
                    payload.get("checkpoint")
                )
            except (TypeError, ValueError) as exc:
                raise LedgerIntegrityError(
                    f"invalid evolutionary checkpoint at event {event.sequence}: {exc}"
                ) from exc
            if (
                payload.get("problem_id") != checkpoint.problem_id
                or payload.get("proposer_id") != checkpoint.proposer_id
                or not isinstance(payload.get("run_id"), str)
                or not payload["run_id"].strip()
            ):
                raise LedgerIntegrityError("evolutionary checkpoint event binding mismatch")
            if (
                payload["run_id"] == run_id
                and checkpoint.problem_id == problem_id
                and checkpoint.proposer_id == proposer_id
            ):
                latest = checkpoint
        return latest

    def record_validation(
        self,
        candidate_id: str,
        *,
        problem_id: str,
        protocol_id: str,
        evaluator_id: str,
        dataset_digest: str,
        replicate_id: str,
        outcome: str,
        metrics: Mapping[str, Any],
        details: Mapping[str, Any] | None = None,
    ):
        """Record a separate external validation result without altering proposal state."""
        candidate_id = _nonempty(candidate_id, "candidate_id")
        problem_id = _nonempty(problem_id, "problem_id")
        protocol_id = _nonempty(protocol_id, "protocol_id")
        evaluator_id = _nonempty(evaluator_id, "evaluator_id")
        replicate_id = _nonempty(replicate_id, "replicate_id")
        if not isinstance(outcome, str) or outcome not in _VALIDATION_OUTCOMES:
            raise ProposalMemoryError("outcome must be PASS, FAIL, or INCONCLUSIVE")
        if not isinstance(dataset_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", dataset_digest):
            raise ProposalMemoryError("dataset_digest must be a lowercase SHA-256 hex digest")
        known = any(
            item["candidate_id"] == candidate_id and item["problem_id"] == problem_id
            for item in self.unique_candidates(problem_id=problem_id)
        )
        if not known:
            raise ProposalMemoryError("validation references an unarchived candidate")
        if not isinstance(metrics, Mapping) or not metrics:
            raise ProposalMemoryError("metrics must be a non-empty mapping")
        clean_metrics = {
            _nonempty(name, "metric name"): _finite_real(value, f"metric {name!r}")
            for name, value in metrics.items()
        }
        if details is not None and not isinstance(details, Mapping):
            raise ProposalMemoryError("details must be a mapping")
        clean_details = _plain(dict(details or {}))
        _canonical(clean_details)
        receipt_payload = {
            "schema_version": MEMORY_SCHEMA_VERSION,
            "candidate_id": candidate_id,
            "problem_id": problem_id,
            "protocol_id": protocol_id,
            "evaluator_id": evaluator_id,
            "dataset_digest": dataset_digest,
            "replicate_id": replicate_id,
            "outcome": outcome,
            "metrics": clean_metrics,
            "details": clean_details,
        }
        receipt_digest = _digest(receipt_payload)
        return self.ledger.append(
            CANDIDATE_VALIDATION_EVENT,
            {**receipt_payload, "receipt_digest": receipt_digest},
            event_id=f"scientia-x:candidate-validation:{receipt_digest}",
        )

    def validations(
        self, *, candidate_id: str | None = None
    ) -> tuple[CandidateValidation, ...]:
        """Replay independent validation receipts and validate their candidate linkage."""
        known_candidates: set[tuple[str, str]] = set()
        results: list[CandidateValidation] = []
        for event in self.ledger.events:
            if event.event_type == PROPOSAL_BATCH_EVENT:
                batch_event = _plain(event.payload)
                if batch_event.get("schema_version") != MEMORY_SCHEMA_VERSION:
                    raise LedgerIntegrityError("unsupported proposal-memory schema")
                batch = _validate_batch_record(batch_event.get("batch"))
                if batch_event.get("batch_digest") != _digest(batch):
                    raise LedgerIntegrityError(
                        f"proposal batch digest mismatch at event {event.sequence}"
                    )
                known_candidates.update(
                    (batch["problem_id"], candidate["candidate_id"])
                    for candidate in batch["candidates"]
                )
                continue
            if event.event_type != CANDIDATE_VALIDATION_EVENT:
                continue
            payload = _plain(event.payload)
            receipt_digest = payload.pop("receipt_digest", None)
            if not isinstance(receipt_digest, str) or receipt_digest != _digest(payload):
                raise LedgerIntegrityError(
                    f"candidate validation receipt digest mismatch at event {event.sequence}"
                )
            if payload.get("schema_version") != MEMORY_SCHEMA_VERSION:
                raise LedgerIntegrityError("unsupported candidate validation schema")
            if (payload.get("problem_id"), payload.get("candidate_id")) not in known_candidates:
                raise LedgerIntegrityError(
                    "candidate validation predates or references an unknown candidate"
                )
            if not isinstance(payload.get("outcome"), str) or payload.get("outcome") not in _VALIDATION_OUTCOMES:
                raise LedgerIntegrityError("invalid candidate validation outcome")
            dataset_digest = payload.get("dataset_digest")
            if not isinstance(dataset_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", dataset_digest):
                raise LedgerIntegrityError("invalid validation dataset digest")
            metrics = payload.get("metrics")
            if not isinstance(metrics, Mapping) or not metrics:
                raise LedgerIntegrityError("invalid validation metrics")
            try:
                for name, value in metrics.items():
                    _nonempty(name, "metric name")
                    _finite_real(value, f"metric {name!r}")
            except ProposalMemoryError as exc:
                raise LedgerIntegrityError(f"invalid validation metrics: {exc}") from exc
            for field in ("protocol_id", "evaluator_id", "replicate_id"):
                if not isinstance(payload.get(field), str) or not payload[field].strip():
                    raise LedgerIntegrityError(f"missing validation field {field}")
            if not isinstance(payload.get("details"), Mapping):
                raise LedgerIntegrityError("invalid validation details")
            if candidate_id is not None and payload["candidate_id"] != candidate_id:
                continue
            results.append(CandidateValidation(
                candidate_id=payload["candidate_id"],
                problem_id=payload["problem_id"],
                protocol_id=payload["protocol_id"],
                evaluator_id=payload["evaluator_id"],
                dataset_digest=dataset_digest,
                replicate_id=payload["replicate_id"],
                outcome=payload["outcome"],
                metrics=_freeze(payload["metrics"]),
                details=_freeze(payload["details"]),
                receipt_digest=receipt_digest,
                event_hash=event.event_hash,
                recorded_at=event.recorded_at,
            ))
        return tuple(results)
