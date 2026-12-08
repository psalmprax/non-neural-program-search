"""Preregistered correctness benchmark for resumable evolutionary search."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from .proposer_benchmark import TARGETS, _build_task
from .proposers import EvolutionaryProgramProposer, EvolutionarySearchCheckpoint

PROTOCOL_ID = "SCIENTIA-X-EVO-RESUME-001"
EVOLUTIONARY_CHECKPOINT_BENCHMARK_PROTOCOL_ID = PROTOCOL_ID
DEFAULT_SEED = 20261208
DEFAULT_REPLICATES = 3
EVALUATION_CHUNKS = (100, 150, 150, 200)
WORK_CHUNKS = (1, 10000, 9950, 10000)
TOTAL_EVALUATION_BUDGET = sum(EVALUATION_CHUNKS)
TOTAL_WORK_BUDGET = sum(WORK_CHUNKS)


def _stable_seed(*parts: Any) -> int:
    text = "|".join(str(part) for part in parts)
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def run_evolutionary_checkpoint_benchmark(
    *,
    seed: int = DEFAULT_SEED,
    replicates: int = DEFAULT_REPLICATES,
) -> dict[str, Any]:
    """Compare uninterrupted and four-tranche evolutionary runs on identical data.

    Holdout data is intentionally unused: this protocol tests state continuity,
    work accounting, and exact reproducibility, not discovery quality.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(replicates, bool) or not isinstance(replicates, int) or replicates < 1:
        raise ValueError("replicates must be a positive integer")

    proposer = EvolutionaryProgramProposer(max_nodes=5, population_size=16)
    rows: list[dict[str, Any]] = []
    for target_index, (family, target_program) in enumerate(TARGETS):
        for replicate in range(replicates):
            problem, _evaluator_x, _evaluator_y = _build_task(
                target_index, family, target_program,
                seed=seed, replicate=replicate,
            )
            run_seed = _stable_seed(seed, family, replicate, "evolutionary-resume-v1")
            uninterrupted = proposer.propose_resumable(
                problem,
                budget=TOTAL_EVALUATION_BUDGET,
                seed=run_seed,
                work_budget=TOTAL_WORK_BUDGET,
            )

            checkpoint = None
            resumed_candidates = []
            tranche_rows: list[dict[str, Any]] = []
            remaining_total_work = TOTAL_WORK_BUDGET
            carried_work = 0
            for tranche_index, (evaluation_budget, base_work_budget) in enumerate(
                zip(EVALUATION_CHUNKS, WORK_CHUNKS),
                start=1,
            ):
                effective_work_budget = min(
                    base_work_budget + carried_work,
                    remaining_total_work,
                )
                step = proposer.propose_resumable(
                    problem,
                    budget=evaluation_budget,
                    seed=run_seed,
                    work_budget=effective_work_budget,
                    checkpoint=checkpoint,
                )
                resumed_candidates.extend(step.batch.candidates)
                remaining_total_work -= step.batch.work_used
                carried_work = effective_work_budget - step.batch.work_used
                # Force a real JSON process-boundary round trip after every tranche.
                checkpoint = EvolutionarySearchCheckpoint.from_dict(
                    json.loads(json.dumps(step.checkpoint.to_dict(), sort_keys=True))
                )
                tranche_rows.append({
                    "tranche": tranche_index,
                    "evaluation_budget": evaluation_budget,
                    "evaluations": step.batch.evaluations,
                    "base_work_budget": base_work_budget,
                    "effective_work_budget": effective_work_budget,
                    "work_used": step.batch.work_used,
                    "work_carried_forward": carried_work,
                    "pending_expression": checkpoint.pending_expression is not None,
                    "checkpoint_digest": checkpoint.checkpoint_digest,
                })

            one_shot_candidates = {
                item.expression: (item.training_mse, item.expression_digest)
                for item in uninterrupted.batch.candidates
            }
            resumed_candidate_map = {
                item.expression: (item.training_mse, item.expression_digest)
                for item in resumed_candidates
            }
            candidate_parity = resumed_candidate_map == one_shot_candidates
            state_parity = (
                checkpoint.to_dict() == uninterrupted.checkpoint.to_dict()
            )
            work_parity = (
                checkpoint.total_work_units == uninterrupted.batch.work_used
                and sum(item["work_used"] for item in tranche_rows)
                    == uninterrupted.batch.work_used
            )
            evaluation_parity = (
                checkpoint.total_evaluations == uninterrupted.batch.evaluations
                and sum(item["evaluations"] for item in tranche_rows)
                    == uninterrupted.batch.evaluations
            )
            rows.append({
                "problem_id": problem.problem_id,
                "target_family": family,
                "replicate": replicate,
                "one_shot_evaluations": uninterrupted.batch.evaluations,
                "resumed_evaluations": checkpoint.total_evaluations,
                "one_shot_work_units": uninterrupted.batch.work_used,
                "resumed_work_units": checkpoint.total_work_units,
                "one_shot_candidate_count": len(one_shot_candidates),
                "resumed_candidate_count": len(resumed_candidate_map),
                "candidate_set_parity": candidate_parity,
                "checkpoint_state_parity": state_parity,
                "work_accounting_parity": work_parity,
                "evaluation_accounting_parity": evaluation_parity,
                "pending_boundary_count": sum(
                    bool(item["pending_expression"]) for item in tranche_rows[:-1]
                ),
                "tranches": tranche_rows,
            })

    total_tasks = len(rows)
    candidate_parity_count = sum(bool(row["candidate_set_parity"]) for row in rows)
    state_parity_count = sum(bool(row["checkpoint_state_parity"]) for row in rows)
    work_parity_count = sum(bool(row["work_accounting_parity"]) for row in rows)
    evaluation_parity_count = sum(
        bool(row["evaluation_accounting_parity"]) for row in rows
    )
    pending_boundary_count = sum(
        int(row["pending_boundary_count"]) for row in rows
    )
    acceptance = {
        "all_candidate_sets_match": candidate_parity_count == total_tasks,
        "all_checkpoint_states_match": state_parity_count == total_tasks,
        "all_work_accounting_matches": work_parity_count == total_tasks,
        "all_evaluation_accounting_matches": evaluation_parity_count == total_tasks,
        "pending_boundary_test_exercised": pending_boundary_count >= total_tasks,
        "tasks": total_tasks,
        "candidate_parity_tasks": candidate_parity_count,
        "checkpoint_parity_tasks": state_parity_count,
        "work_parity_tasks": work_parity_count,
        "evaluation_parity_tasks": evaluation_parity_count,
        "pending_boundary_count": pending_boundary_count,
        "acceptance_passed": (
            candidate_parity_count == total_tasks
            and state_parity_count == total_tasks
            and work_parity_count == total_tasks
            and evaluation_parity_count == total_tasks
            and pending_boundary_count >= total_tasks
        ),
    }
    return {
        "schema_version": 1,
        "protocol_id": PROTOCOL_ID,
        "question": (
            "Does a four-tranche, JSON-checkpointed evolutionary search produce "
            "the same evaluated candidates, cumulative work, and final search "
            "state as one uninterrupted run with the same aggregate budgets?"
        ),
        "scope": (
            "Search-state correctness and reproducibility only. This benchmark "
            "does not score scientific discovery quality and deliberately does "
            "not inspect forward-test data."
        ),
        "parameters": {
            "seed": seed,
            "replicates_per_equation_family": replicates,
            "equation_families": [family for family, _ in TARGETS],
            "evaluation_budgets_per_tranche": list(EVALUATION_CHUNKS),
            "base_work_budgets_per_tranche": list(WORK_CHUNKS),
            "total_evaluation_budget": TOTAL_EVALUATION_BUDGET,
            "total_static_work_budget": TOTAL_WORK_BUDGET,
            "unused_tranche_work_is_carried_forward": True,
            "work_unit_model": "static_ast_nodes_times_training_rows_v1",
            "checkpoint_schema_version": 1,
            "rng_algorithm": "python-random-mt19937-v3",
        },
        "acceptance": acceptance,
        "task_results": rows,
        "interpretation": (
            "A pass establishes exact continuation parity for this proposer "
            "implementation, grammar, and deterministic task set. It does not "
            "show that evolutionary search is better than a fresh run or that "
            "adaptive allocation improves discovery. Those require separate "
            "prospectively validated comparisons."
        ),
    }
