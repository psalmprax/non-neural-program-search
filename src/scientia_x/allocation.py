"""Validated-evidence Thompson allocation for bounded proposer compute.

The policy allocates one fixed-size work tranche at a time. It learns only from
append-only ProposalMemory validation receipts whose candidate has exactly one
proposer origin; ambiguous multi-proposer discoveries are not credited to
either arm. INCONCLUSIVE outcomes do not update a Beta posterior.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import random
from typing import Any, Iterable, Sequence

from .memory import CandidateOccurrence, ProposalMemory

ALLOCATION_POLICY_ID = "scientia-x-beta-thompson-v1"


class AllocationError(ValueError):
    """Invalid proposer set, compute budget, or validation evidence."""


@dataclass(frozen=True)
class ProposerPosterior:
    proposer_id: str
    successes: int
    failures: int
    inconclusive: int
    alpha: float
    beta: float
    posterior_mean: float
    allocated_work_units: int
    allocated_chunks: int


@dataclass(frozen=True)
class AllocationDecision:
    decision_index: int
    proposer_id: str
    context_id: str
    configuration_digest: str
    seed: int
    available_work_units: int
    work_units: int
    policy_id: str
    selection_mode: str
    observations_before: int
    posterior_alpha: float
    posterior_beta: float
    posterior_mean: float
    sampled_success_probability: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision_index": self.decision_index,
            "proposer_id": self.proposer_id,
            "context_id": self.context_id,
            "configuration_digest": self.configuration_digest,
            "seed": self.seed,
            "available_work_units": self.available_work_units,
            "work_units": self.work_units,
            "policy_id": self.policy_id,
            "selection_mode": self.selection_mode,
            "observations_before": self.observations_before,
            "posterior_alpha": self.posterior_alpha,
            "posterior_beta": self.posterior_beta,
            "posterior_mean": self.posterior_mean,
            "sampled_success_probability": self.sampled_success_probability,
        }


@dataclass(frozen=True)
class MemoryLearningReport:
    accepted: int
    skipped_wrong_protocol: int
    skipped_wrong_evaluator: int
    skipped_wrong_context: int
    skipped_missing_candidate: int
    skipped_ambiguous_origin: int
    skipped_unknown_proposer: int
    skipped_duplicate_receipt: int
    skipped_inconclusive: int


class AdaptiveComputeAllocator:
    """Sequential Thompson allocator updated only by independent validation receipts.

    A caller supplies the remaining work budget to next_chunk, runs the
    selected proposer with the returned tranche, records independent validation
    in ProposalMemory, and then calls learn_from_memory before selecting the
    next tranche. This makes feedback cadence explicit and keeps proposal
    scores themselves outside the reward channel.
    """

    def __init__(
        self,
        proposer_ids: Sequence[str],
        *,
        context_id: str,
        chunk_work_units: int = 100,
        min_exploration_chunks_per_proposer: int = 2,
        prior_alpha: float = 1.0,
        prior_beta: float = 1.0,
        seed: int = 20261208,
    ) -> None:
        arms = tuple(proposer_ids)
        if not arms or any(not isinstance(arm, str) or not arm.strip() for arm in arms):
            raise AllocationError("proposer_ids must be non-empty strings")
        if len(set(arms)) != len(arms):
            raise AllocationError("proposer_ids must be unique")
        if isinstance(chunk_work_units, bool) or not isinstance(chunk_work_units, int) or chunk_work_units < 1:
            raise AllocationError("chunk_work_units must be a positive integer")
        if (
            isinstance(min_exploration_chunks_per_proposer, bool)
            or not isinstance(min_exploration_chunks_per_proposer, int)
            or min_exploration_chunks_per_proposer < 0
        ):
            raise AllocationError("min_exploration_chunks_per_proposer must be non-negative")
        for value, label in ((prior_alpha, "prior_alpha"), (prior_beta, "prior_beta")):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise AllocationError(f"{label} must be a positive finite number")
            if not math.isfinite(float(value)) or float(value) <= 0.0:
                raise AllocationError(f"{label} must be a positive finite number")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise AllocationError("seed must be an integer")

        if not isinstance(context_id, str) or not context_id.strip():
            raise AllocationError("context_id must be a non-empty task-stratum identifier")
        self.proposer_ids = arms
        self.context_id = context_id.strip()
        self.chunk_work_units = chunk_work_units
        self.min_exploration_chunks_per_proposer = min_exploration_chunks_per_proposer
        self.prior_alpha = float(prior_alpha)
        self.prior_beta = float(prior_beta)
        self.seed = seed
        configuration = {
            "policy_id": ALLOCATION_POLICY_ID,
            "proposer_ids": list(arms),
            "context_id": self.context_id,
            "chunk_work_units": self.chunk_work_units,
            "min_exploration_chunks_per_proposer": self.min_exploration_chunks_per_proposer,
            "prior_alpha": self.prior_alpha,
            "prior_beta": self.prior_beta,
            "seed": self.seed,
        }
        self.configuration_digest = hashlib.sha256(
            json.dumps(
                configuration, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        self._successes = {arm: 0 for arm in arms}
        self._failures = {arm: 0 for arm in arms}
        self._inconclusive = {arm: 0 for arm in arms}
        self._allocated_work = {arm: 0 for arm in arms}
        self._allocated_chunks = {arm: 0 for arm in arms}
        self._seen_receipts: set[str] = set()
        self._decision_index = 0

    def _posterior_parameters(self, proposer_id: str) -> tuple[float, float]:
        return (
            self.prior_alpha + self._successes[proposer_id],
            self.prior_beta + self._failures[proposer_id],
        )

    def next_chunk(
        self,
        available_work_units: int,
        *,
        memory: ProposalMemory | None = None,
        run_id: str | None = None,
    ) -> AllocationDecision:
        """Choose one proposer and optionally persist the decision before execution."""
        if (memory is None) != (run_id is None):
            raise AllocationError("memory and run_id must be supplied together")
        if memory is not None:
            if not isinstance(memory, ProposalMemory):
                raise TypeError("memory must be a ProposalMemory")
            if not isinstance(run_id, str) or not run_id.strip():
                raise AllocationError("run_id must be a non-empty string when persisting")
        if (
            isinstance(available_work_units, bool)
            or not isinstance(available_work_units, int)
            or available_work_units < 0
        ):
            raise AllocationError("available_work_units must be a non-negative integer")
        if available_work_units == 0:
            raise AllocationError("no remaining work budget")
        work_units = min(self.chunk_work_units, available_work_units)

        next_decision_index = self._decision_index + 1
        under_explored = [
            arm for arm in self.proposer_ids
            if self._allocated_chunks[arm] < self.min_exploration_chunks_per_proposer
        ]
        if under_explored:
            proposer_id = min(
                under_explored,
                key=lambda arm: (self._allocated_chunks[arm], self.proposer_ids.index(arm)),
            )
            alpha, beta = self._posterior_parameters(proposer_id)
            sampled = None
            mode = "minimum_exploration"
        else:
            samples: dict[str, float] = {}
            decision_seed_material = (
                f"{self.seed}:{self.context_id}:{next_decision_index}:{ALLOCATION_POLICY_ID}"
            ).encode("utf-8")
            decision_seed = int.from_bytes(
                hashlib.sha256(decision_seed_material).digest()[:8], "big"
            )
            decision_rng = random.Random(decision_seed)
            for arm in self.proposer_ids:
                alpha, beta = self._posterior_parameters(arm)
                samples[arm] = decision_rng.betavariate(alpha, beta)
            proposer_id = max(
                self.proposer_ids,
                key=lambda arm: (samples[arm], -self.proposer_ids.index(arm)),
            )
            alpha, beta = self._posterior_parameters(proposer_id)
            sampled = samples[proposer_id]
            mode = "beta_thompson_sampling"

        observations = self._successes[proposer_id] + self._failures[proposer_id]
        posterior_mean = alpha / (alpha + beta)
        decision = AllocationDecision(
            decision_index=next_decision_index,
            proposer_id=proposer_id,
            context_id=self.context_id,
            configuration_digest=self.configuration_digest,
            seed=self.seed,
            available_work_units=available_work_units,
            work_units=work_units,
            policy_id=ALLOCATION_POLICY_ID,
            selection_mode=mode,
            observations_before=observations,
            posterior_alpha=alpha,
            posterior_beta=beta,
            posterior_mean=posterior_mean,
            sampled_success_probability=sampled,
        )
        if memory is not None:
            memory.record_allocation_decision(run_id, decision.to_dict())
        self._decision_index = next_decision_index
        self._allocated_chunks[proposer_id] += 1
        self._allocated_work[proposer_id] += work_units
        return decision

    def restore_allocation_history(
        self,
        memory: ProposalMemory,
        *,
        run_id: str,
    ) -> int:
        """Restore reserved work and exploration state from the append-only decision log.

        Call this on a fresh allocator after learn_from_memory has reconstructed
        the Beta posteriors. Per-decision random seeds make the next Thompson
        choice reproducible after this restoration.
        """
        if not isinstance(memory, ProposalMemory):
            raise TypeError("memory must be a ProposalMemory")
        if not isinstance(run_id, str) or not run_id.strip():
            raise AllocationError("run_id must be a non-empty string")
        if self._decision_index or any(self._allocated_chunks.values()):
            raise AllocationError("allocation history can only be restored into a fresh allocator")
        records = memory.allocation_decisions(
            run_id=run_id,
            context_id=self.context_id,
        )
        for expected_index, record in enumerate(records, start=1):
            if record.decision_index != expected_index:
                raise AllocationError("allocation decision history is not contiguous")
            if record.policy_id != ALLOCATION_POLICY_ID:
                raise AllocationError("allocation history uses a different policy")
            if record.seed != self.seed:
                raise AllocationError("allocation history seed does not match this allocator")
            if record.configuration_digest != self.configuration_digest:
                raise AllocationError(
                    "allocation history configuration does not match this allocator"
                )
            if record.proposer_id not in self._allocated_chunks:
                raise AllocationError("allocation history references an unknown proposer")
            self._allocated_chunks[record.proposer_id] += 1
            self._allocated_work[record.proposer_id] += record.work_units
        self._decision_index = len(records)
        return len(records)

    def learn_from_memory(
        self,
        memory: ProposalMemory,
        *,
        protocol_id: str,
        evaluator_ids: Iterable[str] | None = None,
    ) -> MemoryLearningReport:
        """Ingest unseen PASS/FAIL receipts from explicitly approved validators."""
        if not isinstance(memory, ProposalMemory):
            raise TypeError("memory must be a ProposalMemory")
        if not isinstance(protocol_id, str) or not protocol_id.strip():
            raise AllocationError("protocol_id must be a non-empty string")
        if isinstance(evaluator_ids, (str, bytes)):
            raise AllocationError("evaluator_ids must be a collection of evaluator identifiers")
        allowed_evaluators = None if evaluator_ids is None else frozenset(evaluator_ids)
        if allowed_evaluators is not None and (
            not allowed_evaluators
            or any(not isinstance(item, str) or not item.strip() for item in allowed_evaluators)
        ):
            raise AllocationError("evaluator_ids must contain non-empty strings")

        occurrences = memory.candidate_occurrences()
        by_candidate: dict[tuple[str, str], list[CandidateOccurrence]] = {}
        for occurrence in occurrences:
            by_candidate.setdefault(
                (occurrence.problem_id, occurrence.candidate_id), []
            ).append(occurrence)

        counts = {
            "accepted": 0,
            "skipped_wrong_protocol": 0,
            "skipped_wrong_evaluator": 0,
            "skipped_wrong_context": 0,
            "skipped_missing_candidate": 0,
            "skipped_ambiguous_origin": 0,
            "skipped_unknown_proposer": 0,
            "skipped_duplicate_receipt": 0,
            "skipped_inconclusive": 0,
        }
        for validation in memory.validations():
            if validation.protocol_id != protocol_id:
                counts["skipped_wrong_protocol"] += 1
                continue
            if allowed_evaluators is not None and validation.evaluator_id not in allowed_evaluators:
                counts["skipped_wrong_evaluator"] += 1
                continue
            if validation.details.get("allocation_context_id") != self.context_id:
                counts["skipped_wrong_context"] += 1
                continue
            key = (validation.problem_id, validation.candidate_id)
            candidate_occurrences = by_candidate.get(key, [])
            if not candidate_occurrences:
                counts["skipped_missing_candidate"] += 1
                continue
            proposer_origins = {item.proposer_id for item in candidate_occurrences}
            if len(proposer_origins) != 1:
                counts["skipped_ambiguous_origin"] += 1
                continue
            proposer_id = next(iter(proposer_origins))
            if proposer_id not in self._successes:
                counts["skipped_unknown_proposer"] += 1
                continue
            receipt_digest = validation.receipt_digest
            if receipt_digest in self._seen_receipts:
                counts["skipped_duplicate_receipt"] += 1
                continue
            if validation.outcome == "INCONCLUSIVE":
                self._seen_receipts.add(receipt_digest)
                self._inconclusive[proposer_id] += 1
                counts["skipped_inconclusive"] += 1
                continue
            if validation.outcome not in {"PASS", "FAIL"}:
                raise AllocationError(f"unsupported validation outcome {validation.outcome!r}")
            self._seen_receipts.add(receipt_digest)
            if validation.outcome == "PASS":
                self._successes[proposer_id] += 1
            else:
                self._failures[proposer_id] += 1
            counts["accepted"] += 1
        return MemoryLearningReport(**counts)

    def posterior(self, proposer_id: str) -> ProposerPosterior:
        if proposer_id not in self._successes:
            raise AllocationError(f"unknown proposer {proposer_id!r}")
        alpha, beta = self._posterior_parameters(proposer_id)
        return ProposerPosterior(
            proposer_id=proposer_id,
            successes=self._successes[proposer_id],
            failures=self._failures[proposer_id],
            inconclusive=self._inconclusive[proposer_id],
            alpha=alpha,
            beta=beta,
            posterior_mean=alpha / (alpha + beta),
            allocated_work_units=self._allocated_work[proposer_id],
            allocated_chunks=self._allocated_chunks[proposer_id],
        )

    def summary(self) -> dict[str, Any]:
        return {
            "policy_id": ALLOCATION_POLICY_ID,
            "seed": self.seed,
            "context_id": self.context_id,
            "chunk_work_units": self.chunk_work_units,
            "min_exploration_chunks_per_proposer": self.min_exploration_chunks_per_proposer,
            "proposers": [self.posterior(arm).__dict__ for arm in self.proposer_ids],
            "total_allocated_work_units": sum(self._allocated_work.values()),
            "total_allocated_chunks": sum(self._allocated_chunks.values()),
            "unique_validation_receipts": len(self._seen_receipts),
        }

    def _record_simulated_result(
        self, proposer_id: str, *, passed: bool, receipt_digest: str
    ) -> None:
        """Benchmark-only injection of a synthetic independent validation outcome."""
        if proposer_id not in self._successes:
            raise AllocationError(f"unknown proposer {proposer_id!r}")
        if not isinstance(passed, bool):
            raise AllocationError("simulated validation result must be boolean")
        if not isinstance(receipt_digest, str) or not receipt_digest:
            raise AllocationError("receipt_digest must be a non-empty string")
        if receipt_digest in self._seen_receipts:
            raise AllocationError("duplicate synthetic validation receipt")
        self._seen_receipts.add(receipt_digest)
        if passed:
            self._successes[proposer_id] += 1
        else:
            self._failures[proposer_id] += 1
