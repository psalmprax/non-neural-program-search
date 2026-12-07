"""Domain-agnostic, evidence-first orchestration contracts for scientific search.

This module supplies a shared lifecycle for scientific discovery adapters. It
does not encode the physics, biology, chemistry, or other domain's truth model:
each adapter must supply domain-specific proposal, adjudication, stability,
forward-test, and replication methods. Promotion is abstention-first.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import time
from typing import Any, Iterable, Mapping, Protocol


PIPELINE_STAGES = ("adjudication", "stability", "forward_test", "replication")
ADJUDICATION_VERDICTS = frozenset({"VALID", "INVALID", "UNRESOLVED"})
STAGE_STATUSES = frozenset({"passed", "failed", "unresolved"})


@dataclass(frozen=True)
class ScientificBudget:
    """Generic compute and resource limits; domain limits use named quantities."""

    time_limit_seconds: float = 60.0
    max_candidates: int = 10_000
    max_memory_bytes: int | None = None
    resource_limits: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self):
        if self.time_limit_seconds <= 0:
            raise ValueError("time_limit_seconds must be positive")
        if self.max_candidates < 1:
            raise ValueError("max_candidates must be at least one")
        if self.max_memory_bytes is not None and self.max_memory_bytes < 1:
            raise ValueError("max_memory_bytes must be positive")
        for key, value in self.resource_limits.items():
            if not key or value < 0:
                raise ValueError("resource limits need non-empty names and non-negative values")

    def violations(self, usage: Mapping[str, float]) -> list[str]:
        failures = []
        for name, limit in self.resource_limits.items():
            if name not in usage:
                failures.append(f"{name} missing from reported resource_usage")
            elif usage[name] > limit:
                failures.append(f"{name}={usage[name]} exceeds limit {limit}")
        if self.max_memory_bytes is not None:
            if "memory_bytes" not in usage:
                failures.append("memory_bytes missing from reported resource_usage")
            elif usage["memory_bytes"] > self.max_memory_bytes:
                failures.append(
                    f"memory_bytes={usage['memory_bytes']} exceeds limit {self.max_memory_bytes}"
                )
        return failures


@dataclass(frozen=True)
class ScientificCandidate:
    candidate_id: str
    payload: Any
    proposer: str
    resource_usage: Mapping[str, float] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.candidate_id.strip() or not self.proposer.strip():
            raise ValueError("candidate_id and proposer must be non-empty")


@dataclass(frozen=True)
class Adjudication:
    verdict: str
    method: str
    evidence: str
    details: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.verdict not in ADJUDICATION_VERDICTS:
            raise ValueError(f"verdict must be one of {sorted(ADJUDICATION_VERDICTS)}")
        if self.verdict == "VALID" and (not self.method.strip() or not self.evidence.strip()):
            raise ValueError("VALID adjudication requires a method and evidence")


@dataclass(frozen=True)
class StageEvidence:
    stage: str
    status: str
    method: str
    evidence: str
    details: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.stage not in PIPELINE_STAGES[1:]:
            raise ValueError(f"stage must be one of {PIPELINE_STAGES[1:]}")
        if self.status not in STAGE_STATUSES:
            raise ValueError(f"status must be one of {sorted(STAGE_STATUSES)}")
        if self.status == "passed" and (not self.method.strip() or not self.evidence.strip()):
            raise ValueError("passed evidence requires a method and evidence")


def normalised_rmse(actual, predicted):
    """Root-mean-square error divided by the spread of the observed values.

    The spread is the pooled standard deviation of every observed variable
    about its own mean (for a matrix each column is centred separately). A
    model that explains none of the variation therefore scores about one,
    wherever the observations sit. Dividing by the mean magnitude instead, as
    the adapters did before 7 December 2026, makes any model look exact when
    the observations are far from zero (docs/check_6bbdc0d.md, section 7).
    A floor of one millionth of the root-mean-square magnitude avoids dividing
    by zero for observations that are exactly constant.

    Returns ``(rmse, rmse / spread)``.
    """
    import numpy as np
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    rmse = float(np.sqrt(np.mean(np.square(actual - predicted))))
    centred = actual - np.mean(actual, axis=0, keepdims=True)
    spread = float(np.sqrt(np.mean(np.square(centred))))
    floor = 1e-6 * float(np.sqrt(np.mean(np.square(actual))))
    return rmse, rmse / max(spread, floor, 1e-12)


class ScientificDomainAdapter(Protocol):
    """Domain contract. The adapter owns the scientific semantics and data splits."""

    domain_id: str

    def propose(self, problem: Any, budget: ScientificBudget) -> Iterable[ScientificCandidate]:
        ...

    def adjudicate(self, problem: Any, candidate: ScientificCandidate,
                   budget: ScientificBudget) -> Adjudication:
        ...

    def stability(self, problem: Any, candidate: ScientificCandidate,
                  budget: ScientificBudget) -> StageEvidence:
        ...

    def forward_test(self, problem: Any, candidate: ScientificCandidate,
                     budget: ScientificBudget) -> StageEvidence:
        ...

    def replicate(self, problem: Any, candidate: ScientificCandidate,
                  budget: ScientificBudget) -> StageEvidence:
        ...


def run_scientific_search(adapter: ScientificDomainAdapter, problem: Any, *,
                          budget: ScientificBudget | None = None,
                          proposal_space_complete: bool = False) -> dict[str, Any]:
    """Run the common discovery/validation lifecycle for one domain adapter.

    A candidate is promoted only after independent adjudication, stability,
    frozen forward testing, and replication all pass. One successful candidate
    is not called unique unless the adapter's proposal space is declared
    complete. That flag is a domain-level assertion and must be justified by
    the adapter; this runner cannot establish scientific search completeness.
    """
    budget = budget or ScientificBudget()
    if not isinstance(proposal_space_complete, bool):
        raise TypeError("proposal_space_complete must be a bool")
    started = time.monotonic()
    deadline = started + budget.time_limit_seconds
    assessments = []
    promoted = []
    saw_unresolved = False
    budget_exhausted = False
    proposed = 0
    seen_ids = set()

    try:
        candidates = adapter.propose(problem, budget)
        for candidate in candidates:
            if time.monotonic() >= deadline or proposed >= budget.max_candidates:
                budget_exhausted = True
                break
            if not isinstance(candidate, ScientificCandidate):
                raise TypeError("domain adapters must yield ScientificCandidate values")
            if candidate.candidate_id in seen_ids:
                assessments.append({
                    "candidate_id": candidate.candidate_id, "status": "rejected-duplicate-id",
                    "stages": [],
                })
                continue
            seen_ids.add(candidate.candidate_id)
            proposed += 1
            violations = budget.violations(candidate.resource_usage)
            if violations:
                assessments.append({
                    "candidate_id": candidate.candidate_id, "status": "rejected-resource-budget",
                    "resource_violations": violations, "stages": [],
                })
                continue

            row = {
                "candidate_id": candidate.candidate_id,
                "proposer": candidate.proposer,
                "resource_usage": dict(candidate.resource_usage),
                "stages": [],
            }
            try:
                adjudication = adapter.adjudicate(problem, candidate, budget)
                if time.monotonic() >= deadline:
                    budget_exhausted = True
                    row["status"] = "unresolved-budget-exhausted"
                    saw_unresolved = True
                    assessments.append(row)
                    continue
                if not isinstance(adjudication, Adjudication):
                    raise TypeError("adjudicate() must return Adjudication")
                row["stages"].append({
                    "stage": "adjudication", "verdict": adjudication.verdict,
                    "method": adjudication.method, "evidence": adjudication.evidence,
                    "details": dict(adjudication.details),
                })
                if adjudication.verdict != "VALID":
                    row["status"] = "rejected" if adjudication.verdict == "INVALID" else "unresolved"
                    saw_unresolved |= adjudication.verdict == "UNRESOLVED"
                    assessments.append(row)
                    continue

                stage_methods = (
                    ("stability", adapter.stability),
                    ("forward_test", adapter.forward_test),
                    ("replication", adapter.replicate),
                )
                failed = False
                unresolved = False
                for stage_name, method in stage_methods:
                    if time.monotonic() >= deadline:
                        unresolved = True
                        budget_exhausted = True
                        break
                    evidence = method(problem, candidate, budget)
                    if time.monotonic() >= deadline:
                        budget_exhausted = True
                        unresolved = True
                        row["stages"].append({
                            "stage": stage_name, "status": "unresolved",
                            "method": "budget-guard", "evidence": "stage exceeded the run time budget",
                        })
                        break
                    if not isinstance(evidence, StageEvidence) or evidence.stage != stage_name:
                        raise TypeError(f"{stage_name}() must return matching StageEvidence")
                    row["stages"].append(asdict(evidence))
                    if evidence.status == "failed":
                        failed = True
                        break
                    if evidence.status == "unresolved":
                        unresolved = True
                        break
                if failed:
                    row["status"] = "rejected-validation"
                elif unresolved:
                    row["status"] = "unresolved"
                    saw_unresolved = True
                else:
                    row["status"] = "validated"
                    promoted.append(candidate)
            except Exception as exc:
                row["status"] = "adapter-error"
                row["error"] = f"{type(exc).__name__}: {exc}"
                saw_unresolved = True
            assessments.append(row)
    except Exception as exc:
        return {
            "schema_version": 1, "domain": getattr(adapter, "domain_id", "unknown"),
            "decision": "INSUFFICIENT_EVIDENCE", "reason": "proposal-stage-error",
            "error": f"{type(exc).__name__}: {exc}", "proposed": proposed,
            "validated_candidate_ids": [], "assessments": assessments,
            "elapsed_seconds": time.monotonic() - started,
        }

    adapter_summary = getattr(adapter, "last_search_summary", None)
    if not isinstance(adapter_summary, Mapping):
        adapter_summary = None
    adapter_supports_unique = bool(getattr(adapter, "uniqueness_supported", True))
    adapter_search_complete = (
        None if adapter_summary is None else adapter_summary.get("complete")
    )
    complete_enough_for_uniqueness = (
        proposal_space_complete and adapter_supports_unique
        and adapter_search_complete is not False and not budget_exhausted
    )

    if len(promoted) > 1:
        decision, reason = "MULTI_HYPOTHESIS", "multiple candidates passed every required validation stage"
    elif len(promoted) == 1 and complete_enough_for_uniqueness:
        decision, reason = "UNIQUE_SUPPORT", "one candidate passed and both caller and adapter support complete search"
    elif promoted or saw_unresolved or budget_exhausted or not complete_enough_for_uniqueness:
        decision, reason = "INSUFFICIENT_EVIDENCE", "available evidence does not establish a unique supported candidate"
    else:
        decision, reason = "NO_VALID_CANDIDATE", "all proposed candidates were rejected or failed validation"

    return {
        "schema_version": 1,
        "domain": getattr(adapter, "domain_id", "unknown"),
        "decision": decision,
        "reason": reason,
        "proposal_space_complete": bool(proposal_space_complete),
        "adapter_supports_unique": adapter_supports_unique,
        "adapter_search_summary": None if adapter_summary is None else dict(adapter_summary),
        "unique_decision_allowed": complete_enough_for_uniqueness,
        "proposed": proposed,
        "validated_candidate_ids": [candidate.candidate_id for candidate in promoted],
        "validated_candidates": [
            {
                "candidate_id": candidate.candidate_id,
                "payload": candidate.payload,
                "proposer": candidate.proposer,
                "resource_usage": dict(candidate.resource_usage),
                "metadata": dict(candidate.metadata),
            }
            for candidate in promoted
        ],
        "assessments": assessments,
        "budget": {
            "time_limit_seconds": budget.time_limit_seconds,
            "max_candidates": budget.max_candidates,
            "max_memory_bytes": budget.max_memory_bytes,
            "resource_limits": dict(budget.resource_limits),
            "exhausted": budget_exhausted,
        },
        "elapsed_seconds": time.monotonic() - started,
    }
