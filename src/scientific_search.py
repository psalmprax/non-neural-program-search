"""Domain-agnostic, evidence-first orchestration contracts for scientific search.

This module supplies a shared lifecycle for scientific discovery adapters. It
does not encode the physics, biology, chemistry, or other domain's truth model:
each adapter must supply domain-specific proposal, adjudication, stability,
forward-test, and replication methods. Promotion is abstention-first.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
import numbers
import time
from typing import Any, Iterable, Mapping, Protocol


PIPELINE_STAGES = ("adjudication", "stability", "forward_test", "replication")
ADJUDICATION_VERDICTS = frozenset({"VALID", "INVALID", "UNRESOLVED"})
STAGE_STATUSES = frozenset({"passed", "failed", "unresolved"})


def _finite_number(value) -> bool:
    """A real number that is neither NaN nor infinite. Booleans do not count."""
    return (isinstance(value, numbers.Real) and not isinstance(value, bool)
            and math.isfinite(value))


def _short(value) -> str:
    text = repr(value)
    return text if len(text) <= 40 else text[:37] + "..."


@dataclass(frozen=True)
class ScientificBudget:
    """Generic compute and resource limits; domain limits use named quantities.

    Every limit must be a finite number. A comparison with NaN is always
    false, so a limit of NaN would never be exceeded and a time limit of NaN
    would never expire; before 7 December 2026 both were accepted
    (docs/check_6bbdc0d.md, section 7). To have no limit, leave it out.
    """

    time_limit_seconds: float = 60.0
    max_candidates: int = 10_000
    max_memory_bytes: int | None = None
    resource_limits: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self):
        if not _finite_number(self.time_limit_seconds) or self.time_limit_seconds <= 0:
            raise ValueError("time_limit_seconds must be a finite positive number")
        if (isinstance(self.max_candidates, bool) or not isinstance(self.max_candidates, numbers.Integral)
                or self.max_candidates < 1):
            raise ValueError("max_candidates must be a whole number of at least one")
        if self.max_memory_bytes is not None and (
                not _finite_number(self.max_memory_bytes) or self.max_memory_bytes < 1):
            raise ValueError("max_memory_bytes must be a finite positive number")
        if not isinstance(self.resource_limits, Mapping):
            raise ValueError("resource_limits must be a mapping of names to limits")
        for key, value in self.resource_limits.items():
            if not isinstance(key, str) or not key or not _finite_number(value) or value < 0:
                raise ValueError("resource limits need non-empty names and finite non-negative values")

    def violations(self, usage: Mapping[str, float]) -> list[str]:
        """Reasons a candidate's reported resource usage does not fit the budget.

        A reported value that is missing, not a number, NaN, infinite or
        negative is a violation: it says nothing the limit can be checked
        against.
        """
        limits = dict(self.resource_limits)
        if self.max_memory_bytes is not None:
            limits["memory_bytes"] = min(self.max_memory_bytes, limits.get("memory_bytes", math.inf))
        if not limits:
            return []
        if not isinstance(usage, Mapping):
            return ["reported resource_usage is not a mapping"]
        failures = []
        for name, limit in limits.items():
            if name not in usage:
                failures.append(f"{name} missing from reported resource_usage")
            elif not _finite_number(usage[name]) or usage[name] < 0:
                failures.append(f"{name}={_short(usage[name])} is not a finite non-negative number")
            elif usage[name] > limit:
                failures.append(f"{name}={usage[name]} exceeds limit {limit}")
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


def pooled_spread(actual):
    """The spread that errors are measured against; see :func:`normalised_rmse`."""
    import numpy as np
    actual = np.asarray(actual, dtype=float)
    centred = actual - np.mean(actual, axis=0, keepdims=True)
    spread = float(np.sqrt(np.mean(np.square(centred))))
    floor = 1e-6 * float(np.sqrt(np.mean(np.square(actual))))
    return max(spread, floor, 1e-12)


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
    return rmse, rmse / pooled_spread(actual)


def term_support(actual, predicted, reduced_predictions, *, gain):
    """Which terms of a fitted model can be left out without losing held-out accuracy.

    ``predicted`` is the model's prediction of the held-out observations
    ``actual``. ``reduced_predictions`` holds one ``(name, prediction)`` pair
    per term: the prediction of the same model refitted on the training data
    without that term, or ``None`` when it could not be refitted (that term is
    then not judged).

    A term helps when leaving it out

    * makes at least one observed variable (one column of ``actual``) worse by
      more than ``gain``, relative to the error with the term, and
    * does not make the error over all variables together smaller.

    The first test is per variable so that a term which matters only for a
    variable of small spread is not lost in the pooled error. The second is
    there because leaving a term out changes the refitted coefficients of the
    others, and that side effect alone can make a variable the term does not
    touch look worse, while the model as a whole predicts better without it.

    A term that only fits noise changes the held-out error by a fraction of a
    percent, so it does not help; neither does a term whose coefficient is
    zero on exact data, where the comparison allows for round-off of 1e-9 of
    the variable's size.

    Returns ``(names of the terms that do not help, one record per judged
    term)``. Raises ValueError when ``gain`` is not a finite non-negative
    number, so that a mistyped setting cannot switch the rule off.
    """
    import numpy as np
    if not _finite_number(gain) or gain < 0:
        raise ValueError("min_term_rmse_gain must be a finite non-negative number")
    actual = np.asarray(actual, dtype=float)
    columns = actual.reshape(len(actual), -1)

    def column_rmse(values):
        values = np.asarray(values, dtype=float).reshape(columns.shape)
        return np.sqrt(np.mean(np.square(columns - values), axis=0))

    def pooled(rmse_by_column):
        return float(np.sqrt(np.mean(np.square(rmse_by_column))))

    def reported(values):
        return float(values[0]) if len(values) == 1 else [float(value) for value in values]

    with_term = column_rmse(predicted)
    size = np.maximum(np.std(columns, axis=0), np.sqrt(np.mean(np.square(columns), axis=0)))
    allowance = 1e-9 * np.maximum(size, 1e-300)
    redundant, records = [], []
    for name, reduced in reduced_predictions:
        if reduced is None:
            continue
        without = column_rmse(reduced)
        # NaN on either side compares false, so a term whose check cannot be computed does not help.
        a_variable_is_worse = bool(np.any(without > with_term * (1.0 + gain) + allowance))
        overall_not_better = pooled(without) > pooled(with_term)
        helps = a_variable_is_worse and overall_not_better
        record = {"term": name, "rmse_with": reported(with_term), "rmse_without": reported(without), "helps": helps}
        if len(with_term) > 1:
            record["pooled_rmse_with"], record["pooled_rmse_without"] = pooled(with_term), pooled(without)
        records.append(record)
        if not helps:
            redundant.append(name)
    return redundant, records


def term_support_on_splits(predict, model, reduced_models, splits, *, gain):
    """:func:`term_support` on each of several held-out splits.

    ``predict(inputs, model)`` returns a fitted model's predictions. ``model``
    is the candidate's; ``reduced_models`` holds one ``(name, model)`` pair per
    term, the model refitted on the training data without that term, or
    ``None`` when it could not be refitted. ``splits`` holds ``(inputs,
    observed)`` pairs.

    One held-out split of 30 samples lets a term that does nothing through in
    about one case in a hundred, because its fitted coefficient and the noise
    of the split can agree by chance; with three independent splits that
    happened once in 200,000 simulated cases
    (results/check_6bbdc0d/noise/term_rule_simulation.json). The adapters
    therefore apply the rule to the adjudication split and again to every
    stability split.

    Returns ``(terms that do not help on at least one split, one list of
    records per split)``. With more than one split each name says which split
    it failed on.
    """
    splits = list(splits)
    unsupported, records = [], []
    for number, (inputs, observed) in enumerate(splits, start=1):
        reduced = [(name, None if reduced_model is None else predict(inputs, reduced_model))
                   for name, reduced_model in reduced_models]
        redundant, rows = term_support(observed, predict(inputs, model), reduced, gain=gain)
        records.append(rows)
        unsupported.extend(name if len(splits) == 1 else f"{name} (split {number})" for name in redundant)
    return unsupported, records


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
    # Only the value True counts. Before 7 December 2026 uniqueness_supported
    # was read by its truth value, so NaN or the text "no" allowed the unique
    # decision, and "complete" withheld it only when it was exactly False, so
    # None, 0 or NaN allowed it.
    adapter_supports_unique = getattr(adapter, "uniqueness_supported", True) is True
    summary_reports_completeness = adapter_summary is not None and "complete" in adapter_summary
    adapter_search_complete = adapter_summary["complete"] if summary_reports_completeness else None
    complete_enough_for_uniqueness = (
        proposal_space_complete and adapter_supports_unique
        and (not summary_reports_completeness or adapter_search_complete is True)
        and not budget_exhausted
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
