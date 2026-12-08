"""Persistent proposal memory and independent validation ledger tests."""
import hashlib

import pytest

from scientia_x import (
    DiscoveryProblem,
    EvidenceLedger,
    ExhaustiveExpressionProposer,
    Hypothesis,
    HypothesisArchive,
    LedgerIntegrityError,
    ProposalMemory,
    ProposalMemoryError,
    RandomProgramProposer,
)


def _problem():
    rows = (
        {"x": 1.0, "y": 2.0},
        {"x": 2.0, "y": 3.0},
        {"x": -1.0, "y": 4.0},
    )
    return DiscoveryProblem(
        "memory-sum",
        ("x", "y"),
        rows,
        tuple(row["x"] + row["y"] for row in rows),
        target_name="response",
        metadata={"fixture": "proposal-memory"},
    )


def test_proposal_memory_archives_batches_and_preserves_duplicate_candidate_origins(tmp_path):
    path = tmp_path / "proposal-memory.sqlite3"
    ledger = EvidenceLedger(path)
    memory = ProposalMemory(ledger)
    problem = _problem()

    exhaustive = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(problem, budget=50, seed=2)
    random = RandomProgramProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(problem, budget=100, seed=3)

    assert any(item.expression == "(x + y)" for item in exhaustive.candidates)
    assert any(item.expression == "(x + y)" for item in random.candidates)
    first_event = memory.archive_batch(exhaustive)
    memory.archive_batch(random)
    repeated_event = memory.archive_batch(exhaustive)
    assert first_event.event_hash == repeated_event.event_hash

    batches = memory.batches(problem_id=problem.problem_id)
    assert len(batches) == 2
    assert {item.proposer_id for item in batches} == {
        "symbolic-exhaustive-v1",
        "program-random-v1",
    }
    occurrences = [
        item for item in memory.candidate_occurrences(problem_id=problem.problem_id)
        if item.expression == "(x + y)"
    ]
    assert len(occurrences) == 2
    assert {item.proposer_id for item in occurrences} == {
        "symbolic-exhaustive-v1",
        "program-random-v1",
    }

    shared = next(
        item for item in memory.unique_candidates(problem_id=problem.problem_id)
        if item["expression"] == "(x + y)"
    )
    assert len(shared["observed_from"]) == 2
    assert shared["expression_digest"] == hashlib.sha256(
        "(x + y)".encode("utf-8")
    ).hexdigest()
    assert len(memory.batches()) == 2
    ledger.close()


def test_proposal_memory_retains_empty_and_budget_stopped_searches(tmp_path):
    ledger = EvidenceLedger(tmp_path / "empty-proposal.sqlite3")
    memory = ProposalMemory(ledger)
    problem = _problem()
    empty = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(problem, budget=10, seed=10, work_budget=1)
    assert empty.candidates == ()
    assert empty.stop_reason == "work_budget_exhausted"
    event = memory.archive_batch(empty)
    archived = memory.batches(problem_id=problem.problem_id)
    assert len(archived) == 1
    assert archived[0].candidates == ()
    assert archived[0].stop_reason == "work_budget_exhausted"
    assert event.event_hash == archived[0].event_hash
    ledger.close()


def test_candidate_validation_is_a_separate_persistent_event_not_a_proposal_update(tmp_path):
    path = tmp_path / "proposal-validation.sqlite3"
    ledger = EvidenceLedger(path)
    memory = ProposalMemory(ledger)
    problem = _problem()
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(problem, budget=50, seed=9)
    memory.archive_batch(batch)
    candidate = next(item for item in batch.candidates if item.expression == "(x + y)")
    dataset_digest = hashlib.sha256(b"frozen-independent-validation-set").hexdigest()
    event = memory.record_validation(
        candidate.candidate_id,
        problem_id=problem.problem_id,
        protocol_id="holdout-forward-v1",
        evaluator_id="independent-test-evaluator",
        dataset_digest=dataset_digest,
        replicate_id="replicate-01",
        outcome="PASS",
        metrics={"normalized_mse": 0.0, "max_absolute_error": 0.0},
        details={"data_visibility": "evaluator-only", "raw_data_archived": False},
    )
    records = memory.validations(candidate_id=candidate.candidate_id)
    assert len(records) == 1
    assert records[0].event_hash == event.event_hash
    assert records[0].outcome == "PASS"
    assert records[0].metrics["normalized_mse"] == 0.0
    assert records[0].dataset_digest == dataset_digest
    assert len(memory.batches(problem_id=problem.problem_id)) == 1
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = ProposalMemory(reopened)
    replayed = restored.validations(candidate_id=candidate.candidate_id)
    assert len(replayed) == 1
    assert replayed[0].receipt_digest == records[0].receipt_digest
    assert len(restored.candidate_occurrences(problem_id=problem.problem_id)) == len(batch.candidates)
    reopened.close()


def test_proposal_memory_rejects_validation_for_unknown_candidate(tmp_path):
    ledger = EvidenceLedger(tmp_path / "unknown-validation.sqlite3")
    memory = ProposalMemory(ledger)
    with pytest.raises(ProposalMemoryError, match="unarchived candidate"):
        memory.record_validation(
            "hyp-missing",
            problem_id="missing-problem",
            protocol_id="holdout-v1",
            evaluator_id="independent-evaluator",
            dataset_digest="a" * 64,
            replicate_id="r1",
            outcome="PASS",
            metrics={"mse": 0.0},
        )
    ledger.close()


def test_proposal_memory_rejects_invalid_validation_metrics_and_dataset_digest(tmp_path):
    ledger = EvidenceLedger(tmp_path / "bad-validation.sqlite3")
    memory = ProposalMemory(ledger)
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(_problem(), budget=40, seed=2)
    memory.archive_batch(batch)
    candidate = batch.candidates[0]
    with pytest.raises(ProposalMemoryError, match="dataset_digest"):
        memory.record_validation(
            candidate.candidate_id,
            problem_id=batch.problem_id,
            protocol_id="holdout-v1",
            evaluator_id="independent-evaluator",
            dataset_digest="not-a-digest",
            replicate_id="r1",
            outcome="PASS",
            metrics={"mse": 0.0},
        )
    with pytest.raises(ProposalMemoryError, match="finite"):
        memory.record_validation(
            candidate.candidate_id,
            problem_id=batch.problem_id,
            protocol_id="holdout-v1",
            evaluator_id="independent-evaluator",
            dataset_digest="b" * 64,
            replicate_id="r1",
            outcome="PASS",
            metrics={"mse": float("nan")},
        )
    assert memory.validations() == ()
    ledger.close()


def test_proposal_memory_and_hypothesis_archive_can_share_one_ordered_ledger(tmp_path):
    path = tmp_path / "shared-scientific-memory.sqlite3"
    ledger = EvidenceLedger(path)
    memory = ProposalMemory(ledger)
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(_problem(), budget=40, seed=4)
    memory.archive_batch(batch)

    hypotheses = tuple(candidate.to_hypothesis(prior=1.0) for candidate in batch.candidates[:2])
    archive = HypothesisArchive(hypotheses, ledger=ledger)
    assert sum(archive.posterior.values()) == pytest.approx(1.0)
    assert ledger.events[0].event_type == "scientia_x.proposal_batch_archived"
    assert ledger.events[1].event_type == HypothesisArchive.REGISTRATION_EVENT
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = HypothesisArchive(hypotheses, ledger=reopened)
    restored_memory = ProposalMemory(reopened)
    assert restored.entropy_bits == pytest.approx(1.0)
    assert len(restored_memory.batches(problem_id=_problem().problem_id)) == 1
    reopened.close()


def test_hypothesis_archive_rejects_observations_before_registration(tmp_path):
    ledger = EvidenceLedger(tmp_path / "bad-registration-order.sqlite3")
    ledger.append(HypothesisArchive.OBSERVATION_EVENT, {"invalid": True}, event_id="orphan-observation")
    with pytest.raises(LedgerIntegrityError, match="without a registration"):
        HypothesisArchive([
            Hypothesis("A", "A", 0.5),
            Hypothesis("B", "B", 0.5),
        ], ledger=ledger)
    ledger.close()


def test_proposal_memory_rejects_validation_receipt_that_predates_candidate_archive(tmp_path):
    import json
    from scientia_x.memory import CANDIDATE_VALIDATION_EVENT, MEMORY_SCHEMA_VERSION
    from scientia_x import LedgerIntegrityError

    ledger = EvidenceLedger(tmp_path / "validation-before-candidate.sqlite3")
    memory = ProposalMemory(ledger)
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(_problem(), budget=40, seed=3)
    candidate = batch.candidates[0]
    payload = {
        "schema_version": MEMORY_SCHEMA_VERSION,
        "candidate_id": candidate.candidate_id,
        "problem_id": batch.problem_id,
        "protocol_id": "forward-test-v1",
        "evaluator_id": "independent-evaluator",
        "dataset_digest": "a" * 64,
        "replicate_id": "replicate-1",
        "outcome": "PASS",
        "metrics": {"normalized_mse": 0.0},
        "details": {},
    }
    receipt_digest = hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    ledger.append(
        CANDIDATE_VALIDATION_EVENT,
        {**payload, "receipt_digest": receipt_digest},
        event_id="validation-before-proposal",
    )
    memory.archive_batch(batch)
    with pytest.raises(LedgerIntegrityError, match="predates"):
        memory.validations()
    ledger.close()
