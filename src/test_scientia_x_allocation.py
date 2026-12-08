"""Tests for validation-driven adaptive proposer compute allocation."""
from dataclasses import replace
import hashlib

import pytest

from scientia_x import (
    AdaptiveComputeAllocator,
    AllocationError,
    DiscoveryProblem,
    EvidenceLedger,
    ExhaustiveExpressionProposer,
    ProposalMemory,
    RandomProgramProposer,
)
from scientia_x.allocation_benchmark import run_compute_allocation_benchmark


PROPOSERS = (
    "symbolic-exhaustive-v1",
    "program-random-v1",
    "program-evolutionary-v1",
)


def _problem(problem_id="allocation-task"):
    rows = (
        {"x": -2.0, "y": 1.0},
        {"x": -1.0, "y": 3.0},
        {"x": 0.5, "y": -0.5},
        {"x": 2.0, "y": 4.0},
    )
    return DiscoveryProblem(
        problem_id,
        ("x", "y"),
        rows,
        tuple(row["x"] + row["y"] for row in rows),
        target_name="response",
        metadata={"family": "linear-addition"},
    )


def _archive_exhaustive(memory, problem_id="allocation-task", seed=3):
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(_problem(problem_id), budget=40, seed=seed)
    memory.archive_batch(batch)
    candidate = next(item for item in batch.candidates if item.expression == "(x + y)")
    return batch, candidate


def _record(memory, batch, candidate, *, outcome, protocol="external-check-v1",
            evaluator="trusted-evaluator", replicate="r1",
            context_id="linear-addition-v1"):
    return memory.record_validation(
        candidate.candidate_id,
        problem_id=batch.problem_id,
        protocol_id=protocol,
        evaluator_id=evaluator,
        dataset_digest=hashlib.sha256(
            f"{batch.problem_id}:{replicate}".encode()
        ).hexdigest(),
        replicate_id=replicate,
        outcome=outcome,
        metrics={"independent_pass": 1.0 if outcome == "PASS" else 0.0},
        details={
            "preregistered": True,
            "allocation_context_id": context_id,
        },
    )


def test_allocator_enforces_minimum_exploration_then_uses_seeded_thompson_sampling():
    first = AdaptiveComputeAllocator(
        PROPOSERS, context_id="linear-addition-v1", seed=41,
        min_exploration_chunks_per_proposer=1
    )
    second = AdaptiveComputeAllocator(
        PROPOSERS, context_id="linear-addition-v1", seed=41,
        min_exploration_chunks_per_proposer=1
    )
    first_decisions = [first.next_chunk(100) for _ in range(12)]
    second_decisions = [second.next_chunk(100) for _ in range(12)]
    assert first_decisions == second_decisions
    assert [item.proposer_id for item in first_decisions[:3]] == list(PROPOSERS)
    assert all(item.selection_mode == "minimum_exploration" for item in first_decisions[:3])
    assert all(item.selection_mode == "beta_thompson_sampling" for item in first_decisions[3:])
    assert all(item.work_units == 100 for item in first_decisions)
    assert first.summary()["total_allocated_work_units"] == 1200
    assert first.summary()["total_allocated_chunks"] == 12


def test_allocator_reserves_only_the_remaining_work_budget_and_rejects_empty_budget():
    allocator = AdaptiveComputeAllocator(
        PROPOSERS, context_id="linear-addition-v1", chunk_work_units=100
    )
    decision = allocator.next_chunk(37)
    assert decision.work_units == 37
    with pytest.raises(AllocationError, match="no remaining"):
        allocator.next_chunk(0)
    with pytest.raises(AllocationError, match="non-negative"):
        allocator.next_chunk(-1)


def test_allocator_learns_only_from_approved_validated_memory_and_deduplicates_receipts(tmp_path):
    ledger = EvidenceLedger(tmp_path / "allocator-evidence.sqlite3")
    memory = ProposalMemory(ledger)
    batch, candidate = _archive_exhaustive(memory)
    _record(memory, batch, candidate, outcome="PASS", replicate="r1")
    _record(memory, batch, candidate, outcome="FAIL", replicate="r2")
    _record(memory, batch, candidate, outcome="INCONCLUSIVE", replicate="r3")
    _record(memory, batch, candidate, outcome="PASS", protocol="unapproved-protocol", replicate="r4")
    _record(memory, batch, candidate, outcome="PASS", evaluator="unapproved-evaluator", replicate="r5")
    _record(memory, batch, candidate, outcome="PASS", context_id="quadratic-equations-v1", replicate="r6")

    allocator = AdaptiveComputeAllocator(
        PROPOSERS, context_id="linear-addition-v1", seed=7
    )
    report = allocator.learn_from_memory(
        memory,
        protocol_id="external-check-v1",
        evaluator_ids={"trusted-evaluator"},
    )
    posterior = allocator.posterior("symbolic-exhaustive-v1")
    assert report.accepted == 2
    assert report.skipped_inconclusive == 1
    assert report.skipped_wrong_protocol == 1
    assert report.skipped_wrong_evaluator == 1
    assert report.skipped_wrong_context == 1
    assert posterior.successes == 1
    assert posterior.failures == 1
    assert posterior.inconclusive == 1
    assert posterior.alpha == 2.0
    assert posterior.beta == 2.0
    assert posterior.posterior_mean == pytest.approx(0.5)

    replay_report = allocator.learn_from_memory(
        memory,
        protocol_id="external-check-v1",
        evaluator_ids={"trusted-evaluator"},
    )
    assert replay_report.accepted == 0
    assert replay_report.skipped_duplicate_receipt == 3
    assert replay_report.skipped_wrong_context == 1
    assert allocator.posterior("symbolic-exhaustive-v1") == posterior
    with pytest.raises(AllocationError, match="collection"):
        allocator.learn_from_memory(
            memory, protocol_id="external-check-v1", evaluator_ids="trusted-evaluator"
        )
    ledger.close()


def test_allocator_refuses_to_credit_a_candidate_with_multiple_proposer_origins(tmp_path):
    ledger = EvidenceLedger(tmp_path / "ambiguous-origin.sqlite3")
    memory = ProposalMemory(ledger)
    batch, candidate = _archive_exhaustive(memory, problem_id="ambiguous", seed=5)
    alternative_candidate = replace(candidate, proposer_id="program-random-v1")
    alternative_batch = replace(
        batch,
        proposer_id="program-random-v1",
        seed=batch.seed + 1,
        candidates=(replace(alternative_candidate, seed=batch.seed + 1),),
    )
    memory.archive_batch(alternative_batch)
    _record(memory, batch, candidate, outcome="PASS")

    allocator = AdaptiveComputeAllocator(
        PROPOSERS, context_id="linear-addition-v1"
    )
    report = allocator.learn_from_memory(memory, protocol_id="external-check-v1")
    assert report.accepted == 0
    assert report.skipped_ambiguous_origin == 1
    assert allocator.posterior("symbolic-exhaustive-v1").successes == 0
    assert allocator.posterior("program-random-v1").successes == 0
    ledger.close()


def test_allocator_posterior_changes_only_after_independent_validation(tmp_path):
    ledger = EvidenceLedger(tmp_path / "posterior-evidence.sqlite3")
    memory = ProposalMemory(ledger)
    allocator = AdaptiveComputeAllocator(
        PROPOSERS, context_id="linear-addition-v1", seed=9
    )
    before = allocator.posterior("symbolic-exhaustive-v1")
    decision = allocator.next_chunk(100)
    assert decision.proposer_id == "symbolic-exhaustive-v1"
    assert allocator.posterior("symbolic-exhaustive-v1").posterior_mean == before.posterior_mean

    batch, candidate = _archive_exhaustive(memory, seed=11)
    _record(memory, batch, candidate, outcome="PASS")
    allocator.learn_from_memory(memory, protocol_id="external-check-v1")
    after = allocator.posterior("symbolic-exhaustive-v1")
    assert after.successes == 1
    assert after.posterior_mean > before.posterior_mean
    ledger.close()


def test_allocator_rejects_invalid_configuration():
    with pytest.raises(AllocationError, match="unique"):
        AdaptiveComputeAllocator(("arm", "arm"), context_id="linear-addition-v1")
    with pytest.raises(AllocationError, match="positive"):
        AdaptiveComputeAllocator(PROPOSERS, context_id="linear-addition-v1", chunk_work_units=0)
    with pytest.raises(AllocationError, match="non-negative"):
        AdaptiveComputeAllocator(
            PROPOSERS, context_id="linear-addition-v1",
            min_exploration_chunks_per_proposer=-1
        )
    with pytest.raises(AllocationError, match="positive finite"):
        AdaptiveComputeAllocator(
            PROPOSERS, context_id="linear-addition-v1", prior_alpha=float("nan")
        )


def test_compute_allocation_benchmark_is_reproducible_budget_matched_and_non_promotional():
    first = run_compute_allocation_benchmark(
        seed=123, replicates=2, total_work_units=900,
        chunk_work_units=100, min_exploration_chunks=1,
        bootstrap_samples=200,
    )
    second = run_compute_allocation_benchmark(
        seed=123, replicates=2, total_work_units=900,
        chunk_work_units=100, min_exploration_chunks=1,
        bootstrap_samples=200,
    )
    assert first == second
    assert first["protocol_id"] == "SCIENTIA-X-ALLOC-001"
    assert first["acceptance"]["acceptance_passed"]
    assert first["acceptance"]["runs_checked"] == 3 * 2 * 3
    assert len(first["run_results"]) == 3 * 2 * 3
    for result in first["run_results"]:
        assert result["total_work_units"] == 900
        assert sum(result["work_by_proposer"].values()) == 900
        assert sum(result["chunks_by_proposer"].values()) == 9
        if result["policy"] == "adaptive_thompson":
            assert all(value >= 1 for value in result["chunks_by_proposer"].values())
    assert all(
        "winner" not in summary
        for scenario in first["scenario_summaries"].values()
        for summary in scenario["summaries"]
    )
