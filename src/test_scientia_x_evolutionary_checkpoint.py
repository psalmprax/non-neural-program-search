"""Restart-safe evolutionary proposer checkpoint tests."""
from dataclasses import replace
import json

import pytest

from scientia_x import (
    DiscoveryProblem,
    EvidenceLedger,
    EvolutionaryProgramProposer,
    EvolutionarySearchCheckpoint,
    ProposalMemory,
    ProposerContractError,
    expression_text,
)


def make_problem(problem_id="resume-problem", offset=0.0):
    rows = (
        {"x": -2.0, "y": 1.0},
        {"x": -1.0, "y": 3.0},
        {"x": 0.5, "y": -0.5},
        {"x": 2.0, "y": 4.0},
    )
    targets = tuple(row["x"] + row["y"] + offset for row in rows)
    return DiscoveryProblem(
        problem_id,
        ("x", "y"),
        rows,
        targets,
        target_name="response",
        metadata={"domain": "checkpoint-test", "offset": offset},
    )


def test_split_evolutionary_search_matches_one_shot_search_exactly():
    problem = make_problem()
    proposer = EvolutionaryProgramProposer(max_nodes=5, population_size=12)

    uninterrupted = proposer.propose_resumable(
        problem, budget=60, seed=914, work_budget=2000
    )
    first = proposer.propose_resumable(
        problem, budget=25, seed=914, work_budget=1000
    )
    second = proposer.propose_resumable(
        problem,
        budget=35,
        seed=914,
        work_budget=1000,
        checkpoint=first.checkpoint,
    )

    combined = first.batch.candidates + second.batch.candidates
    uninterrupted_by_expression = {
        item.expression: (item.training_mse, item.expression_digest)
        for item in uninterrupted.batch.candidates
    }
    resumed_by_expression = {
        item.expression: (item.training_mse, item.expression_digest)
        for item in combined
    }
    assert resumed_by_expression == uninterrupted_by_expression
    assert second.checkpoint.to_dict() == uninterrupted.checkpoint.to_dict()
    assert first.checkpoint.total_evaluations == first.batch.evaluations
    assert second.checkpoint.total_evaluations == 60
    assert second.checkpoint.total_work_units == (
        first.batch.work_used + second.batch.work_used
    )


def test_candidate_that_does_not_fit_a_tranche_is_pending_and_evaluated_first_after_resume():
    problem = make_problem()
    proposer = EvolutionaryProgramProposer(max_nodes=5, population_size=8)
    first = proposer.propose_resumable(
        problem, budget=10, seed=77, work_budget=1
    )
    assert first.batch.evaluations == 0
    assert first.batch.work_used == 0
    assert first.checkpoint.pending_expression is not None
    pending_text = expression_text(first.checkpoint.pending_expression)
    assert pending_text not in {
        expression_text(item) for item in first.checkpoint.seen_expressions
    }

    second = proposer.propose_resumable(
        problem,
        budget=1,
        seed=77,
        work_budget=100,
        checkpoint=first.checkpoint,
    )
    assert second.batch.evaluations == 1
    assert second.checkpoint.pending_expression is None
    assert pending_text in {
        expression_text(item) for item in second.checkpoint.seen_expressions
    }


def test_checkpoint_survives_json_roundtrip_and_rejects_tampering():
    problem = make_problem()
    proposer = EvolutionaryProgramProposer(max_nodes=5, population_size=8)
    step = proposer.propose_resumable(
        problem, budget=12, seed=9, work_budget=500
    )
    encoded = json.loads(json.dumps(step.checkpoint.to_dict(), sort_keys=True))
    restored = EvolutionarySearchCheckpoint.from_dict(encoded)
    assert restored == step.checkpoint

    corrupted = dict(encoded)
    corrupted["total_work_units"] += 1
    with pytest.raises(ProposerContractError, match="digest mismatch"):
        EvolutionarySearchCheckpoint.from_dict(corrupted)

    corrupted_object = replace(
        step.checkpoint,
        total_work_units=step.checkpoint.total_work_units + 1,
    )
    with pytest.raises(ProposerContractError, match="digest mismatch"):
        proposer.propose_resumable(
            problem, budget=1, seed=9, work_budget=500,
            checkpoint=corrupted_object,
        )


def test_checkpoint_is_bound_to_training_data_and_proposer_configuration():
    problem = make_problem()
    proposer = EvolutionaryProgramProposer(max_nodes=5, population_size=8)
    checkpoint = proposer.propose_resumable(
        problem, budget=8, seed=19, work_budget=400
    ).checkpoint

    changed_problem = make_problem(offset=0.25)
    with pytest.raises(ProposerContractError, match="training problem"):
        proposer.propose_resumable(
            changed_problem, budget=5, seed=19, work_budget=400,
            checkpoint=checkpoint,
        )

    changed_configuration = EvolutionaryProgramProposer(max_nodes=3, population_size=8)
    with pytest.raises(ProposerContractError, match="configuration"):
        changed_configuration.propose_resumable(
            problem, budget=5, seed=19, work_budget=400,
            checkpoint=checkpoint,
        )

    with pytest.raises(ProposerContractError, match="seed"):
        proposer.propose_resumable(
            problem, budget=5, seed=20, work_budget=400,
            checkpoint=checkpoint,
        )


def test_checkpoint_is_persisted_and_restored_from_proposal_memory(tmp_path):
    path = tmp_path / "evolutionary-checkpoint.sqlite3"
    ledger = EvidenceLedger(path)
    memory = ProposalMemory(ledger)
    problem = make_problem()
    proposer = EvolutionaryProgramProposer(max_nodes=5, population_size=8)

    first = proposer.propose_resumable(
        problem, budget=10, seed=31, work_budget=1
    )
    memory.archive_batch(first.batch)
    memory.save_evolutionary_checkpoint("run-31", first.checkpoint)
    loaded = memory.load_latest_evolutionary_checkpoint(
        "run-31",
        problem_id=problem.problem_id,
        proposer_id=proposer.proposer_id,
    )
    assert loaded == first.checkpoint

    second = proposer.propose_resumable(
        problem, budget=10, seed=31, work_budget=300,
        checkpoint=loaded,
    )
    memory.archive_batch(second.batch)
    memory.save_evolutionary_checkpoint("run-31", second.checkpoint)
    latest = memory.load_latest_evolutionary_checkpoint(
        "run-31",
        problem_id=problem.problem_id,
        proposer_id=proposer.proposer_id,
    )
    assert latest == second.checkpoint
    assert memory.load_latest_evolutionary_checkpoint(
        "other-run",
        problem_id=problem.problem_id,
        proposer_id=proposer.proposer_id,
    ) is None
    ledger.close()

    reopened = EvidenceLedger(path)
    restored_memory = ProposalMemory(reopened)
    restored = restored_memory.load_latest_evolutionary_checkpoint(
        "run-31",
        problem_id=problem.problem_id,
        proposer_id=proposer.proposer_id,
    )
    assert restored == second.checkpoint
    reopened.close()


def test_propose_without_work_budget_remains_backward_compatible():
    batch = EvolutionaryProgramProposer(max_nodes=5, population_size=8).propose(
        make_problem(), budget=12, seed=5
    )
    assert batch.work_budget is None
    assert batch.evaluations <= 12
    assert batch.work_used >= 0


def test_evolutionary_checkpoint_parity_benchmark_passes_all_registered_tasks():
    from scientia_x.evolutionary_checkpoint_benchmark import (
        run_evolutionary_checkpoint_benchmark,
    )

    report = run_evolutionary_checkpoint_benchmark(seed=314159, replicates=1)
    assert report["protocol_id"] == "SCIENTIA-X-EVO-RESUME-001"
    assert report["acceptance"]["acceptance_passed"]
    assert report["acceptance"]["tasks"] == 6
    assert report["acceptance"]["pending_boundary_count"] >= 6
