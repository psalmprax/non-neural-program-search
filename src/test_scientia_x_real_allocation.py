"""Actual-proposer adaptive allocation benchmark tests."""
import pytest

from scientia_x.real_allocation_benchmark import (
    EVALUATOR_ID,
    PROTOCOL_ID,
    _task,
    run_real_proposer_allocation_benchmark,
)
from scientia_x.proposer_benchmark import TARGETS


def test_real_allocation_tasks_keep_holdout_data_and_target_family_out_of_proposer_input():
    target_index, (family, target_program) = 0, TARGETS[0]
    problem_a, holdout_x_a, holdout_y_a = _task(
        target_index, family, target_program, seed=202, replicate=4
    )
    problem_b, holdout_x_b, holdout_y_b = _task(
        target_index, family, target_program, seed=202, replicate=4
    )
    assert problem_a == problem_b
    assert holdout_x_a == holdout_x_b
    assert holdout_y_a == holdout_y_b
    assert not hasattr(problem_a, "test_x")
    assert not hasattr(problem_a, "holdout")
    assert problem_a.metadata.get("target_family") is None
    assert problem_a.metadata.get("target_program") is None
    assert problem_a.metadata["data_visibility"] == "training-only"
    assert PROTOCOL_ID == "SCIENTIA-X-ALLOC-REAL-001"
    assert EVALUATOR_ID == "scientia-x-independent-forward-evaluator-v1"


def test_actual_proposer_allocation_benchmark_is_reproducible_and_budget_matched():
    parameters = {
        "seed": 202,
        "replicates_per_family": 6,
        "chunk_work_units": 500,
        "evaluation_budget": 1000,
        "min_exploration_chunks": 1,
        "bootstrap_samples": 200,
    }
    first = run_real_proposer_allocation_benchmark(**parameters)
    second = run_real_proposer_allocation_benchmark(**parameters)
    assert first == second
    assert first["protocol_id"] == PROTOCOL_ID
    assert first["acceptance"]["acceptance_passed"]
    assert first["acceptance"]["task_pairs_checked"] == len(TARGETS) * 6
    assert len(first["task_results"]) == len(TARGETS) * 6 * 2
    assert all(
        row["proposer_id"] in {
            "symbolic-exhaustive-v1",
            "program-random-v1",
            "program-evolutionary-v1",
        }
        for row in first["task_results"]
    )
    assert all(
        row["actual_work_units"] <= row["reserved_work_units"]
        and row["reserved_work_units"] == 500
        and row["work_budget"] == 500
        and row["evaluations"] <= 1000
        and len(row["validation_receipt_digest"]) == 64
        for row in first["task_results"]
    )
    adaptive = [
        row for row in first["task_results"]
        if row["policy"] == "adaptive_thompson"
    ]
    fixed = [
        row for row in first["task_results"]
        if row["policy"] == "fixed_equal"
    ]
    assert {row["task_id"] for row in adaptive} == {
        row["task_id"] for row in fixed
    }
    assert {
        row["task_id"]: row["holdout_dataset_digest"] for row in adaptive
    } == {
        row["task_id"]: row["holdout_dataset_digest"] for row in fixed
    }
    assert all(
        row["selected_equivalence_status"] in {
            "VERIFIED_EQUIVALENT", "NOT_EQUIVALENT", "UNRESOLVED"
        }
        for row in first["task_results"]
    )
    assert all(
        summary["reserved_work_units"] == len(TARGETS) * 6 * 500
        for summary in first["summaries"]
    )
    assert all(summary["inconclusive_rate"] == 0.0 for summary in first["summaries"])


def test_actual_allocation_benchmark_rejects_replicate_counts_that_break_equal_baseline():
    with pytest.raises(ValueError, match="divisible"):
        run_real_proposer_allocation_benchmark(
            seed=1,
            replicates_per_family=7,
            chunk_work_units=100,
            evaluation_budget=100,
            min_exploration_chunks=1,
            bootstrap_samples=100,
        )


def test_actual_allocation_benchmark_requires_exploration_coverage():
    with pytest.raises(ValueError, match="cover the exploration floor"):
        run_real_proposer_allocation_benchmark(
            seed=1,
            replicates_per_family=3,
            chunk_work_units=100,
            evaluation_budget=100,
            min_exploration_chunks=2,
            bootstrap_samples=100,
        )
