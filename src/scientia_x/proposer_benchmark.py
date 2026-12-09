"""Protocol-defined matched-static-work comparison of SCIENTIA-X proposers."""
from __future__ import annotations

import hashlib
import math
import random
from typing import Any, Mapping, Sequence

from .proposers import (
    WORK_UNIT_MODEL,
    DiscoveryProblem,
    EvolutionaryProgramProposer,
    ExhaustiveExpressionProposer,
    ExpressionCandidate,
    RandomProgramProposer,
    evaluate_expression,
    expression_text,
)

PROTOCOL_ID = "SCIENTIA-X-PROP-BENCH-001"
DEFAULT_SEED = 20261208
DEFAULT_REPLICATES = 3
DEFAULT_EVALUATION_BUDGET = 1000
DEFAULT_WORK_BUDGET = 4000
HOLDOUT_RELATIVE_MSE_THRESHOLD = 1e-10
TRAIN_EXAMPLES = 10
HOLDOUT_EXAMPLES = 24
MAX_NODES = 5
MAX_CANDIDATE_WORK_UNITS = MAX_NODES * TRAIN_EXAMPLES

X = ("var", "x")
Y = ("var", "y")
ONE = ("const", 1)
TARGETS: tuple[tuple[str, tuple[Any, ...]], ...] = (
    ("sum", ("add", X, Y)),
    ("difference", ("sub", X, Y)),
    ("product", ("mul", X, Y)),
    ("square", ("mul", X, X)),
    ("square_plus_y", ("add", ("mul", X, X), Y)),
    ("product_plus_one", ("add", ("mul", X, Y), ONE)),
)


def _mean_square(values: Sequence[float]) -> float:
    return math.fsum(value * value for value in values) / len(values)


def _mse(
    candidate: ExpressionCandidate,
    rows: Sequence[Mapping[str, float]],
    targets: Sequence[float],
) -> float | None:
    errors: list[float] = []
    try:
        for row, expected in zip(rows, targets):
            predicted = evaluate_expression(candidate.program, row)
            error = predicted - expected
            errors.append(error * error)
    except (ArithmeticError, KeyError, OverflowError, ValueError):
        return None
    result = math.fsum(errors) / len(errors)
    return result if math.isfinite(result) else None


def _sample_rows(rng: random.Random, count: int):
    return tuple(
        {"x": rng.uniform(-1.8, 1.8), "y": rng.uniform(-1.8, 1.8)}
        for _ in range(count)
    )


def _build_task(
    target_index: int,
    target_name: str,
    target_program: tuple[Any, ...],
    *,
    seed: int,
    replicate: int,
):
    task_seed = seed + 1009 * (target_index + 1) + 65537 * replicate
    train_rng = random.Random(task_seed)
    test_rng = random.Random(task_seed ^ 0x5A17C9E3)
    train_rows = _sample_rows(train_rng, TRAIN_EXAMPLES)
    test_rows = _sample_rows(test_rng, HOLDOUT_EXAMPLES)
    train_y = tuple(evaluate_expression(target_program, row) for row in train_rows)
    test_y = tuple(evaluate_expression(target_program, row) for row in test_rows)

    # Do not expose the human-readable target-family label through the proposer API.
    opaque_id = hashlib.sha256(
        f"{seed}:{target_index}:{replicate}:scientia-x-proposer-001".encode("utf-8")
    ).hexdigest()[:16]
    problem = DiscoveryProblem(
        problem_id=f"task-{opaque_id}",
        variable_names=("x", "y"),
        train_x=train_rows,
        train_y=train_y,
        target_name="response",
        metadata={
            "protocol_id": PROTOCOL_ID,
            "split": "training-only",
            "replicate": replicate,
        },
    )
    return problem, test_rows, test_y


def _evaluate_batch(
    batch,
    target_name: str,
    target_program: tuple[Any, ...],
    test_rows: Sequence[Mapping[str, float]],
    test_y: Sequence[float],
    train_y: Sequence[float],
) -> dict[str, Any]:
    scale = max(_mean_square(test_y), 1e-15)
    train_scale = max(_mean_square(train_y), 1e-15)
    ranked = batch.candidates
    selected = ranked[0] if ranked else None
    selected_holdout = None if selected is None else _mse(selected, test_rows, test_y)
    selected_normalized = None if selected_holdout is None else selected_holdout / scale
    selected_train_normalized = (
        None if selected is None else selected.training_mse / train_scale
    )
    exact = [
        candidate for candidate in ranked
        if expression_text(candidate.program) == expression_text(target_program)
    ]
    success = (
        selected_normalized is not None
        and selected_normalized <= HOLDOUT_RELATIVE_MSE_THRESHOLD
    )
    false_fit = (
        selected_train_normalized is not None
        and selected_train_normalized <= HOLDOUT_RELATIVE_MSE_THRESHOLD
        and not success
    )
    return {
        "task_id": batch.problem_id,
        "target_family": target_name,
        "proposer_id": batch.proposer_id,
        "evaluation_budget": batch.evaluation_budget,
        "evaluations": batch.evaluations,
        "work_budget": batch.work_budget,
        "work_used": batch.work_used,
        "work_unit_model": batch.work_unit_model,
        "work_remaining": (
            None if batch.work_budget is None else batch.work_budget - batch.work_used
        ),
        "valid_candidate_count": len(ranked),
        "stop_reason": batch.stop_reason,
        "selected_expression": None if selected is None else selected.expression,
        "selected_training_mse": None if selected is None else selected.training_mse,
        "selected_training_normalized_mse": selected_train_normalized,
        "selected_holdout_mse": selected_holdout,
        "selected_holdout_normalized_mse": selected_normalized,
        "selected_forward_test_pass": bool(success),
        "selected_false_fit": bool(false_fit),
        "exact_target_emitted": bool(exact),
        "first_exact_target_evaluation": (
            None if not exact else min(candidate.evaluation_index for candidate in exact)
        ),
    }


def _mean(values: Sequence[float]) -> float | None:
    return None if not values else math.fsum(values) / len(values)


def _summary(rows: Sequence[Mapping[str, Any]], proposer_id: str) -> dict[str, Any]:
    group = [row for row in rows if row["proposer_id"] == proposer_id]
    norm_errors = [
        float(row["selected_holdout_normalized_mse"])
        for row in group if row["selected_holdout_normalized_mse"] is not None
    ]
    first_exact = [
        float(row["first_exact_target_evaluation"])
        for row in group if row["first_exact_target_evaluation"] is not None
    ]
    return {
        "proposer_id": proposer_id,
        "tasks": len(group),
        "selected_forward_test_success_rate": (
            _mean([float(row["selected_forward_test_pass"]) for row in group]) or 0.0
        ),
        "exact_target_emission_rate": (
            _mean([float(row["exact_target_emitted"]) for row in group]) or 0.0
        ),
        "selected_false_fit_rate": (
            _mean([float(row["selected_false_fit"]) for row in group]) or 0.0
        ),
        "mean_selected_holdout_normalized_mse": _mean(norm_errors),
        "median_first_exact_target_evaluation": (
            None if not first_exact else sorted(first_exact)[len(first_exact) // 2]
        ),
        "mean_candidate_evaluations": _mean([float(row["evaluations"]) for row in group]),
        "mean_static_work_units": _mean([float(row["work_used"]) for row in group]),
    }


def run_proposer_benchmark(
    *,
    seed: int = DEFAULT_SEED,
    replicates: int = DEFAULT_REPLICATES,
    evaluation_budget: int = DEFAULT_EVALUATION_BUDGET,
    work_budget: int = DEFAULT_WORK_BUDGET,
) -> dict[str, Any]:
    """Run proposers on identical splits under one static interpreter-work cap."""
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(replicates, bool) or not isinstance(replicates, int) or replicates < 1:
        raise ValueError("replicates must be a positive integer")
    if (
        isinstance(evaluation_budget, bool)
        or not isinstance(evaluation_budget, int)
        or evaluation_budget < 1
    ):
        raise ValueError("evaluation_budget must be a positive integer")
    if isinstance(work_budget, bool) or not isinstance(work_budget, int) or work_budget < 1:
        raise ValueError("work_budget must be a positive integer")

    proposers = (
        ExhaustiveExpressionProposer(max_nodes=MAX_NODES),
        RandomProgramProposer(max_nodes=MAX_NODES),
        EvolutionaryProgramProposer(max_nodes=MAX_NODES, population_size=16),
    )
    task_results: list[dict[str, Any]] = []
    evaluation_caps_respected = True
    work_budgets_respected = True
    for target_index, (target_name, target_program) in enumerate(TARGETS):
        for replicate in range(replicates):
            problem, test_rows, test_y = _build_task(
                target_index, target_name, target_program,
                seed=seed, replicate=replicate,
            )
            for proposer in proposers:
                batch_seed = seed + 7919 * (replicate + 1) + 104729 * (target_index + 1)
                batch = proposer.propose(
                    problem,
                    budget=evaluation_budget,
                    work_budget=work_budget,
                    seed=batch_seed,
                )
                evaluation_caps_respected = (
                    evaluation_caps_respected and batch.evaluations <= evaluation_budget
                )
                work_budgets_respected = (
                    work_budgets_respected and batch.work_used <= work_budget
                )
                task_results.append(_evaluate_batch(
                    batch, target_name, target_program, test_rows, test_y, problem.train_y
                ))

    proposer_ids = [proposer.proposer_id for proposer in proposers]
    summaries = [_summary(task_results, proposer_id) for proposer_id in proposer_ids]
    grouped: dict[str, dict[str, dict[str, Any]]] = {}
    for row in task_results:
        grouped.setdefault(row["task_id"], {})[row["proposer_id"]] = row

    matched_work_task_count = 0
    for task in grouped.values():
        rows = [task[proposer_id] for proposer_id in proposer_ids]
        saturated = all(
            row["stop_reason"] == "work_budget_exhausted"
            and 0 <= work_budget - row["work_used"] < MAX_CANDIDATE_WORK_UNITS
            for row in rows
        )
        if saturated:
            matched_work_task_count += 1

    return {
        "schema_version": 1,
        "protocol_id": PROTOCOL_ID,
        "question": (
            "How do a size-ordered symbolic enumerator, seeded random program "
            "sampling, and evolutionary tree search compare under a common "
            "static interpreter-work budget on unseen synthetic equations?"
        ),
        "scope": (
            "Synthetic symbolic regression benchmark only. It tests the "
            "proposer API, deterministic static-work accounting and forward "
            "generalisation on six known equation families; it is not evidence "
            "of scientific novelty or superiority on real scientific data."
        ),
        "budget_model": {
            "id": WORK_UNIT_MODEL,
            "definition": (
                "One work unit is one AST node charged for one training row. "
                "Each candidate is charged expression_node_count multiplied "
                "by training_row_count. Invalid arithmetic is charged the full "
                "static expression cost."
            ),
            "limitation": (
                "This is a deterministic static interpreter-work proxy, not "
                "measured CPU cycles, wall-clock time, energy, or hardware cost."
            ),
            "max_work_units_per_candidate": MAX_CANDIDATE_WORK_UNITS,
        },
        "parameters": {
            "seed": seed,
            "replicates_per_target": replicates,
            "target_families": [name for name, _ in TARGETS],
            "train_examples": TRAIN_EXAMPLES,
            "holdout_examples": HOLDOUT_EXAMPLES,
            "evaluation_safety_cap_per_proposer_per_task": evaluation_budget,
            "static_work_budget_per_proposer_per_task": work_budget,
            "holdout_relative_mse_threshold": HOLDOUT_RELATIVE_MSE_THRESHOLD,
            "proposer_api_version": "scientia-x-proposer-v1",
        },
        "proposers": proposer_ids,
        "summaries": summaries,
        "task_results": task_results,
        "acceptance": {
            "all_proposers_respect_evaluation_cap": evaluation_caps_respected,
            "all_proposers_respect_static_work_budget": work_budgets_respected,
            "matched_static_work_budget_tasks": matched_work_task_count,
            "total_tasks": len(grouped),
            "acceptance_passed": (
                evaluation_caps_respected
                and work_budgets_respected
                and matched_work_task_count == len(grouped)
            ),
        },
        "interpretation": (
            "Promotion is not automatic. A strategy may be retained as a "
            "complementary proposer when it contributes candidates missed by "
            "others, even when its top-ranked candidate is not the best. "
            "Any claimed advantage requires follow-up preregistered studies "
            "with broader grammars, more task families, and independent data."
        ),
    }
