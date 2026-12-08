"""Matched-budget allocation benchmark using the actual SCIENTIA-X proposers.

Unlike ALLOC-001's Bernoulli simulator, this benchmark invokes the symbolic,
random, and evolutionary expression engines on the same preregistered task
instances. Proposers receive only training observations. The selected
training-ranked candidate is scored by an evaluator on fresh held-out
observations; only the resulting PASS/FAIL receipt is fed to the allocator.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any, Mapping, Sequence

from .allocation import AdaptiveComputeAllocator
from .core import EvidenceLedger
from .memory import ProposalMemory
from .proposer_benchmark import (
    HOLDOUT_RELATIVE_MSE_THRESHOLD,
    TARGETS,
    _build_task,
    _mean_square,
    _mse,
)
from .proposers import (
    DiscoveryProblem,
    EvolutionaryProgramProposer,
    ExhaustiveExpressionProposer,
    RandomProgramProposer,
    expression_text,
)
from .verification import verify_polynomial_equivalence

PROTOCOL_ID = "SCIENTIA-X-ALLOC-REAL-001"
REAL_ALLOCATION_BENCHMARK_PROTOCOL_ID = PROTOCOL_ID
DEFAULT_SEED = 20261208
DEFAULT_REPLICATES_PER_FAMILY = 24
DEFAULT_CHUNK_WORK_UNITS = 500
DEFAULT_EVALUATION_BUDGET = 1000
DEFAULT_MIN_EXPLORATION_CHUNKS = 2
DEFAULT_BOOTSTRAP_SAMPLES = 2000
DEFAULT_TRAIN_EXAMPLES = 10
DEFAULT_HOLDOUT_EXAMPLES = 24
EVALUATOR_ID = "scientia-x-independent-forward-evaluator-v1"
CONTEXT_PREFIX = "synthetic-polynomial-family:"

PROPOSER_IDS = (
    "symbolic-exhaustive-v1",
    "program-random-v1",
    "program-evolutionary-v1",
)


def _stable_seed(*parts: Any) -> int:
    text = "|".join(str(part) for part in parts)
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def _dataset_digest(
    rows: Sequence[Mapping[str, float]],
    targets: Sequence[float],
) -> str:
    payload = {
        "rows": [dict(row) for row in rows],
        "targets": [float(value) for value in targets],
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _make_proposers():
    return {
        "symbolic-exhaustive-v1": ExhaustiveExpressionProposer(max_nodes=5),
        "program-random-v1": RandomProgramProposer(max_nodes=5),
        "program-evolutionary-v1": EvolutionaryProgramProposer(
            max_nodes=5, population_size=16
        ),
    }


def _task(
    target_index: int,
    target_name: str,
    target_program: tuple[Any, ...],
    *,
    seed: int,
    replicate: int,
):
    problem, holdout_x, holdout_y = _build_task(
        target_index, target_name, target_program,
        seed=seed, replicate=replicate,
    )
    # The family label and generating expression remain evaluator-only.
    problem = DiscoveryProblem(
        problem.problem_id,
        problem.variable_names,
        problem.train_x,
        problem.train_y,
        target_name=problem.target_name,
        metadata={
            "protocol_id": PROTOCOL_ID,
            "data_visibility": "training-only",
            "replicate": replicate,
        },
    )
    return problem, holdout_x, holdout_y


def _evaluate_selected(
    batch,
    target_name: str,
    target_program: tuple[Any, ...],
    holdout_x: Sequence[Mapping[str, float]],
    holdout_y: Sequence[float],
) -> dict[str, Any]:
    selected = batch.candidates[0] if batch.candidates else None
    scale = max(_mean_square(holdout_y), 1e-15)
    holdout_mse = None if selected is None else _mse(selected, holdout_x, holdout_y)
    normalized = None if holdout_mse is None else holdout_mse / scale
    passed = normalized is not None and normalized <= HOLDOUT_RELATIVE_MSE_THRESHOLD
    exact_target_emitted = any(
        item.expression == expression_text(target_program)
        for item in batch.candidates
    )
    selected_equivalence = (
        "UNRESOLVED"
        if selected is None
        else verify_polynomial_equivalence(
            selected.program,
            target_program,
            variables=("x", "y"),
        ).status
    )
    return {
        "selected_expression": None if selected is None else selected.expression,
        "selected_training_mse": None if selected is None else selected.training_mse,
        "selected_holdout_mse": holdout_mse,
        "selected_holdout_normalized_mse": normalized,
        "selected_forward_test_pass": bool(passed),
        "selected_equivalence_status": selected_equivalence,
        "exact_target_emitted": bool(exact_target_emitted),
        "valid_candidate_count": len(batch.candidates),
        "evaluations": batch.evaluations,
        "work_used": batch.work_used,
        "work_budget": batch.work_budget,
        "work_unused": (
            None if batch.work_budget is None else batch.work_budget - batch.work_used
        ),
        "stop_reason": batch.stop_reason,
        "inconclusive": selected is None,
    }


def _mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values) if values else 0.0


def _bootstrap_mean_interval(
    values: Sequence[float], *, seed: int, samples: int
) -> list[float]:
    if not values:
        return [0.0, 0.0]
    rng = random.Random(seed)
    n = len(values)
    estimates = [
        _mean([values[rng.randrange(n)] for _ in range(n)])
        for _ in range(samples)
    ]
    estimates.sort()
    return [
        estimates[max(0, int(0.025 * samples))],
        estimates[min(samples - 1, int(0.975 * samples))],
    ]


def _run_policy(
    policy: str,
    *,
    seed: int,
    replicates_per_family: int,
    chunk_work_units: int,
    evaluation_budget: int,
    min_exploration_chunks: int,
) -> list[dict[str, Any]]:
    proposers = _make_proposers()
    results: list[dict[str, Any]] = []
    for target_index, (family, target_program) in enumerate(TARGETS):
        context_id = CONTEXT_PREFIX + family
        ledger = EvidenceLedger()
        memory = ProposalMemory(ledger)
        allocator = None
        run_id = f"{policy}:{family}:{seed}"
        if policy == "adaptive_thompson":
            allocator = AdaptiveComputeAllocator(
                PROPOSER_IDS,
                context_id=context_id,
                chunk_work_units=chunk_work_units,
                min_exploration_chunks_per_proposer=min_exploration_chunks,
                seed=_stable_seed(seed, family, "allocator-seed"),
            )
        elif policy != "fixed_equal":
            raise ValueError(f"unknown policy {policy!r}")

        work_by_proposer = {arm: 0 for arm in PROPOSER_IDS}
        actual_work_by_proposer = {arm: 0 for arm in PROPOSER_IDS}
        total_family_work = replicates_per_family * chunk_work_units
        for replicate in range(replicates_per_family):
            problem, holdout_x, holdout_y = _task(
                target_index, family, target_program,
                seed=seed, replicate=replicate,
            )
            if allocator is not None:
                remaining_work = (
                    total_family_work
                    - allocator.summary()["total_allocated_work_units"]
                )
                decision = allocator.next_chunk(
                    remaining_work,
                    memory=memory,
                    run_id=run_id,
                )
                proposer_id = decision.proposer_id
                selection_mode = decision.selection_mode
                reserved_work = decision.work_units
            else:
                proposer_id = PROPOSER_IDS[replicate % len(PROPOSER_IDS)]
                selection_mode = "fixed_round_robin"
                reserved_work = chunk_work_units

            proposer_seed = _stable_seed(
                seed, family, replicate, proposer_id, "real-proposer-seed"
            )
            batch = proposers[proposer_id].propose(
                problem,
                budget=evaluation_budget,
                seed=proposer_seed,
                work_budget=reserved_work,
            )
            holdout_dataset_digest = _dataset_digest(holdout_x, holdout_y)
            memory.archive_batch(batch)
            evaluation = _evaluate_selected(
                batch, family, target_program, holdout_x, holdout_y
            )
            work_by_proposer[proposer_id] += reserved_work
            actual_work_by_proposer[proposer_id] += batch.work_used

            validation_receipt_digest = None
            selected_candidate_id = None
            if batch.candidates:
                outcome = "PASS" if evaluation["selected_forward_test_pass"] else "FAIL"
                selected_candidate_id = batch.candidates[0].candidate_id
                validation_receipt = memory.record_validation(
                    batch.candidates[0].candidate_id,
                    problem_id=problem.problem_id,
                    protocol_id=PROTOCOL_ID,
                    evaluator_id=EVALUATOR_ID,
                    dataset_digest=holdout_dataset_digest,
                    replicate_id=f"{family}-replicate-{replicate}",
                    outcome=outcome,
                    metrics={
                        "normalized_holdout_mse": (
                            1e12
                            if evaluation["selected_holdout_normalized_mse"] is None
                            else float(evaluation["selected_holdout_normalized_mse"])
                        ),
                        "holdout_undefined": float(
                            evaluation["selected_holdout_normalized_mse"] is None
                        ),
                        "exact_target_emitted": float(evaluation["exact_target_emitted"]),
                    },
                    details={
                        "allocation_context_id": context_id,
                        "selection_rule": "training_mse_then_complexity_then_expression",
                        "holdout_visibility": "evaluator-only",
                    },
                )
                validation_receipt_digest = validation_receipt.payload["receipt_digest"]
                if allocator is not None:
                    allocator.learn_from_memory(
                        memory,
                        protocol_id=PROTOCOL_ID,
                        evaluator_ids={EVALUATOR_ID},
                    )

            results.append({
                "policy": policy,
                "task_id": problem.problem_id,
                "holdout_dataset_digest": holdout_dataset_digest,
                "target_family": family,
                "replicate": replicate,
                "context_id": context_id,
                "proposer_id": proposer_id,
                "selection_mode": selection_mode,
                "reserved_work_units": reserved_work,
                "actual_work_units": batch.work_used,
                "actual_work_unused": reserved_work - batch.work_used,
                "allocation_decision_index": (
                    None if allocator is None else decision.decision_index
                ),
                "selected_candidate_id": selected_candidate_id,
                "validation_receipt_digest": validation_receipt_digest,
                **evaluation,
            })

        expected_work = total_family_work
        if sum(work_by_proposer.values()) != expected_work:
            raise AssertionError("policy failed to reserve the exact per-family work budget")
        if allocator is not None:
            summary = allocator.summary()
            if summary["total_allocated_work_units"] != expected_work:
                raise AssertionError("allocator work accounting does not match the reserved budget")
            if any(
                allocator.posterior(arm).allocated_chunks < min_exploration_chunks
                for arm in PROPOSER_IDS
            ):
                raise AssertionError("adaptive policy violated the exploration floor")
        if any(value > work_by_proposer[arm] for arm, value in actual_work_by_proposer.items()):
            raise AssertionError("actual proposer work exceeded its reserved work")

        ledger.close()
    return results


def _summary(rows: Sequence[Mapping[str, Any]], policy: str) -> dict[str, Any]:
    group = [row for row in rows if row["policy"] == policy]
    mseloss = [
        float(row["selected_holdout_normalized_mse"])
        for row in group if row["selected_holdout_normalized_mse"] is not None
    ]
    return {
        "policy": policy,
        "tasks": len(group),
        "forward_test_successes": sum(bool(row["selected_forward_test_pass"]) for row in group),
        "forward_test_success_rate": _mean([
            float(row["selected_forward_test_pass"]) for row in group
        ]),
        "exact_target_emission_rate": _mean([
            float(row["exact_target_emitted"]) for row in group
        ]),
        "selected_polynomial_equivalence_rate": _mean([
            float(row["selected_equivalence_status"] == "VERIFIED_EQUIVALENT")
            for row in group
        ]),
        "inconclusive_rate": _mean([
            float(row["inconclusive"]) for row in group
        ]),
        "holdout_undefined_rate": _mean([
            float(row["selected_holdout_mse"] is None and not row["inconclusive"])
            for row in group
        ]),
        "mean_selected_holdout_normalized_mse": _mean(mseloss),
        "reserved_work_units": sum(int(row["reserved_work_units"]) for row in group),
        "actual_work_units": sum(int(row["actual_work_units"]) for row in group),
        "unused_reserved_work_units": sum(int(row["actual_work_unused"]) for row in group),
        "work_by_proposer": {
            arm: sum(int(row["reserved_work_units"]) for row in group if row["proposer_id"] == arm)
            for arm in PROPOSER_IDS
        },
        "actual_work_by_proposer": {
            arm: sum(int(row["actual_work_units"]) for row in group if row["proposer_id"] == arm)
            for arm in PROPOSER_IDS
        },
    }


def run_real_proposer_allocation_benchmark(
    *,
    seed: int = DEFAULT_SEED,
    replicates_per_family: int = DEFAULT_REPLICATES_PER_FAMILY,
    chunk_work_units: int = DEFAULT_CHUNK_WORK_UNITS,
    evaluation_budget: int = DEFAULT_EVALUATION_BUDGET,
    min_exploration_chunks: int = DEFAULT_MIN_EXPLORATION_CHUNKS,
    bootstrap_samples: int = DEFAULT_BOOTSTRAP_SAMPLES,
) -> dict[str, Any]:
    """Compare adaptive allocation with fixed equal allocation using actual proposers."""
    for value, label in (
        (seed, "seed"),
        (replicates_per_family, "replicates_per_family"),
        (chunk_work_units, "chunk_work_units"),
        (evaluation_budget, "evaluation_budget"),
        (min_exploration_chunks, "min_exploration_chunks"),
        (bootstrap_samples, "bootstrap_samples"),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{label} must be an integer")
    if replicates_per_family < 3 * min_exploration_chunks:
        raise ValueError("replicates_per_family must cover the exploration floor for every proposer")
    if replicates_per_family % len(PROPOSER_IDS):
        raise ValueError("replicates_per_family must be divisible by the number of proposers")
    if chunk_work_units < 1 or evaluation_budget < 1:
        raise ValueError("chunk_work_units and evaluation_budget must be positive")
    if min_exploration_chunks < 1 or bootstrap_samples < 100:
        raise ValueError("min_exploration_chunks must be positive and bootstrap_samples at least 100")

    adaptive = _run_policy(
        "adaptive_thompson",
        seed=seed,
        replicates_per_family=replicates_per_family,
        chunk_work_units=chunk_work_units,
        evaluation_budget=evaluation_budget,
        min_exploration_chunks=min_exploration_chunks,
    )
    fixed = _run_policy(
        "fixed_equal",
        seed=seed,
        replicates_per_family=replicates_per_family,
        chunk_work_units=chunk_work_units,
        evaluation_budget=evaluation_budget,
        min_exploration_chunks=min_exploration_chunks,
    )
    rows = adaptive + fixed
    adaptive_by_task = {row["task_id"]: row for row in adaptive}
    fixed_by_task = {row["task_id"]: row for row in fixed}
    paired_differences = [
        float(adaptive_by_task[task_id]["selected_forward_test_pass"])
        - float(fixed_by_task[task_id]["selected_forward_test_pass"])
        for task_id in sorted(adaptive_by_task)
    ]
    total_tasks_per_policy = len(TARGETS) * replicates_per_family
    expected_work = total_tasks_per_policy * chunk_work_units
    summaries = [
        _summary(rows, policy)
        for policy in ("adaptive_thompson", "fixed_equal")
    ]
    all_budget_caps_respected = all(
        int(row["actual_work_units"]) <= int(row["reserved_work_units"])
        and int(row["work_budget"]) == int(row["reserved_work_units"])
        and int(row["evaluations"]) <= evaluation_budget
        for row in rows
    )
    no_inconclusive_searches = all(not row["inconclusive"] for row in rows)
    task_pairs_complete = set(adaptive_by_task) == set(fixed_by_task)
    exact_budget_reserved = all(
        summary["reserved_work_units"] == expected_work for summary in summaries
    )
    exploration_floor = all(
        sum(1 for row in adaptive if row["target_family"] == family
            and row["proposer_id"] == arm) >= min_exploration_chunks
        for family, _ in TARGETS for arm in PROPOSER_IDS
    )
    acceptance = {
        "all_proposer_batches_respect_evaluation_and_work_caps": all_budget_caps_respected,
        "no_inconclusive_searches": no_inconclusive_searches,
        "task_pairs_complete": task_pairs_complete,
        "exact_reserved_budget_per_policy": exact_budget_reserved,
        "adaptive_exploration_floor_per_family": exploration_floor,
        "task_pairs_checked": len(paired_differences),
        "acceptance_passed": (
            all_budget_caps_respected and no_inconclusive_searches
            and task_pairs_complete and exact_budget_reserved and exploration_floor
        ),
    }
    return {
        "schema_version": 1,
        "protocol_id": PROTOCOL_ID,
        "question": (
            "Does adaptive validation-driven allocation improve actual proposer "
            "forward-test success over fixed equal allocation when both execute "
            "on the same independently generated synthetic equation tasks?"
        ),
        "scope": (
            "This is an actual-proposer execution benchmark on six synthetic "
            "equation families. It tests adaptive allocation on these proposers "
            "and this bounded grammar, not general scientific discovery or "
            "real-world scientific superiority."
        ),
        "resource_model": {
            "work_unit_model": "static_ast_nodes_times_training_rows_v1",
            "work_cap_per_proposer_call": chunk_work_units,
            "total_reserved_work_per_policy": expected_work,
            "evaluation_safety_budget_per_call": evaluation_budget,
            "actual_work_is_reported_separately": True,
            "note": (
                "Each proposer call receives a fixed work cap. Actual work may "
                "be below the cap; unused reserved work is reported and not "
                "silently reallocated during this initial study."
            ),
        },
        "task_protocol": {
            "target_families": [name for name, _ in TARGETS],
            "replicates_per_family": replicates_per_family,
            "train_examples": DEFAULT_TRAIN_EXAMPLES,
            "holdout_examples": DEFAULT_HOLDOUT_EXAMPLES,
            "holdout_threshold": HOLDOUT_RELATIVE_MSE_THRESHOLD,
            "proposer_data_boundary": "proposers receive training data only",
            "candidate_selection": "lowest training MSE, then complexity, then expression text",
            "evaluator_id": EVALUATOR_ID,
            "validation_protocol": PROTOCOL_ID,
        },
        "parameters": {
            "seed": seed,
            "chunk_work_units": chunk_work_units,
            "evaluation_budget": evaluation_budget,
            "min_exploration_chunks_per_proposer_per_family": min_exploration_chunks,
            "bootstrap_samples": bootstrap_samples,
        },
        "proposers": list(PROPOSER_IDS),
        "summaries": summaries,
        "paired_adaptive_minus_fixed_success_rate": {
            "mean": _mean(paired_differences),
            "bootstrap_95_ci": _bootstrap_mean_interval(
                paired_differences,
                seed=_stable_seed(seed, "real-allocator-paired-bootstrap"),
                samples=bootstrap_samples,
            ),
        },
        "per_family": {
            family: {
                policy: _summary(
                    [row for row in rows if row["target_family"] == family],
                    policy,
                )
                for policy in ("adaptive_thompson", "fixed_equal")
            }
            for family, _ in TARGETS
        },
        "task_results": rows,
        "acceptance": acceptance,
        "interpretation": (
            "Adaptive allocation is not automatically preferred. These results "
            "must be interpreted against actual work consumed as well as work "
            "reserved. A repeatable gain over fixed equal allocation is needed "
            "before promoting this policy beyond a task-specific option."
        ),
    }
