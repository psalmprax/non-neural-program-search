"""Contract and deterministic regression tests for independent SCIENTIA-X proposers."""
import math

import pytest

from scientia_x import (
    DiscoveryProblem,
    EvolutionaryProgramProposer,
    ExhaustiveExpressionProposer,
    ProposerContractError,
    RandomProgramProposer,
    evaluate_expression,
    expression_text,
)
from scientia_x.proposer_benchmark import run_proposer_benchmark


def make_problem(problem_id="sum"):
    rows = (
        {"x": -2.0, "y": 1.0},
        {"x": -1.0, "y": 3.0},
        {"x": 0.5, "y": -0.5},
        {"x": 2.0, "y": 4.0},
    )
    targets = tuple(row["x"] + row["y"] for row in rows)
    return DiscoveryProblem(
        problem_id, ("x", "y"), rows, targets, target_name="response",
        metadata={"fixture": {"kind": "linear", "split": "training"}},
    )


def test_discovery_problem_is_training_only_and_immutable():
    problem = make_problem()
    assert not hasattr(problem, "test_x")
    assert not hasattr(problem, "holdout")
    assert problem.train_x[0]["x"] == -2.0
    with pytest.raises(TypeError):
        problem.train_x[0]["x"] = 100.0
    with pytest.raises(TypeError):
        problem.metadata["fixture"]["kind"] = "changed"


def test_discovery_problem_rejects_malformed_and_non_finite_data():
    with pytest.raises(ProposerContractError, match="equal non-zero"):
        DiscoveryProblem("bad", ("x",), ({"x": 1.0},), ())
    with pytest.raises(ProposerContractError, match="finite"):
        DiscoveryProblem("bad", ("x",), ({"x": float("nan")},), (1.0,))
    with pytest.raises(ProposerContractError, match="exactly"):
        DiscoveryProblem("bad", ("x",), ({"x": 1.0, "y": 2.0},), (3.0,))
    with pytest.raises(ProposerContractError, match="unique"):
        DiscoveryProblem("bad", ("x", "x"), ({"x": 1.0},), (1.0,))


def test_exhaustive_symbolic_proposer_finds_a_simple_equation_within_budget():
    problem = make_problem()
    proposer = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    )
    batch = proposer.propose(problem, budget=20, seed=7)
    assert batch.evaluations <= 20
    assert batch.stop_reason == "search_space_exhausted"
    assert any(candidate.expression == "(x + y)" for candidate in batch.candidates)
    assert batch.api_version == "scientia-x-proposer-v1"
    assert batch.work_unit_model == "static_ast_nodes_times_training_rows_v1"
    assert batch.work_used > 0


@pytest.mark.parametrize(
    "factory",
    [
        lambda: RandomProgramProposer(max_nodes=5),
        lambda: EvolutionaryProgramProposer(max_nodes=5, population_size=8),
    ],
)
def test_stochastic_proposers_are_seed_reproducible_and_budget_bounded(factory):
    problem = make_problem()
    proposer = factory()
    first = proposer.propose(problem, budget=48, seed=12345)
    second = proposer.propose(problem, budget=48, seed=12345)
    assert first.evaluations <= 48
    assert first.stop_reason in {
        "evaluation_budget_exhausted", "search_space_exhausted",
        "search_attempt_limit_reached", "work_budget_exhausted",
    }
    assert [item.to_dict() for item in first.candidates] == [
        item.to_dict() for item in second.candidates
    ]


def test_candidate_converts_to_hypothesis_without_self_adjudication():
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(make_problem(), budget=20, seed=1)
    candidate = next(item for item in batch.candidates if item.expression == "(x + y)")
    hypothesis = candidate.to_hypothesis()
    assert hypothesis.hypothesis_id == candidate.candidate_id
    assert hypothesis.prior == 1.0
    assert hypothesis.provenance["proposer_id"] == "symbolic-exhaustive-v1"
    assert hypothesis.provenance["expression_digest"] == candidate.expression_digest
    assert batch.hypotheses


def test_expression_evaluation_rejects_undefined_division():
    with pytest.raises(ArithmeticError, match="division by zero"):
        evaluate_expression(("div", ("var", "x"), ("var", "y")), {"x": 2.0, "y": 0.0})


def test_matched_work_benchmark_is_reproducible_and_does_not_promote_a_winner():
    first = run_proposer_benchmark(
        seed=99, replicates=1, evaluation_budget=1000, work_budget=800
    )
    second = run_proposer_benchmark(
        seed=99, replicates=1, evaluation_budget=1000, work_budget=800
    )
    assert first == second
    assert first["protocol_id"] == "SCIENTIA-X-PROP-BENCH-001"
    assert first["acceptance"]["acceptance_passed"]
    assert first["acceptance"]["matched_static_work_budget_tasks"] == 6
    assert len(first["task_results"]) == 6 * 3
    assert all(
        row["evaluations"] <= 1000
        and row["evaluation_budget"] == 1000
        and row["work_budget"] == 800
        and row["work_used"] <= 800
        and row["work_remaining"] < 50
        and row["stop_reason"] == "work_budget_exhausted"
        for row in first["task_results"]
    )
    assert all("winner" not in summary for summary in first["summaries"])
    assert all(
        summary["proposer_id"] in {
            "symbolic-exhaustive-v1",
            "program-random-v1",
            "program-evolutionary-v1",
        }
        for summary in first["summaries"]
    )


def test_all_proposers_obey_protocol_and_return_valid_candidates():
    problem = make_problem()
    for proposer in (
        ExhaustiveExpressionProposer(max_nodes=5),
        RandomProgramProposer(max_nodes=5),
        EvolutionaryProgramProposer(max_nodes=5),
    ):
        batch = proposer.propose(problem, budget=24, seed=4)
        assert batch.problem_id == problem.problem_id
        assert batch.proposer_id == proposer.proposer_id
        assert 0 <= batch.evaluations <= batch.evaluation_budget
        assert batch.work_used > 0
        assert all(candidate.complexity <= 5 for candidate in batch.candidates)
        assert all(math.isfinite(candidate.training_mse) for candidate in batch.candidates)
        assert all(candidate.expression == expression_text(candidate.program)
                   for candidate in batch.candidates)


def test_proposer_constructors_reject_invalid_grammars_and_budgets():
    with pytest.raises(ProposerContractError):
        ExhaustiveExpressionProposer(max_nodes=4)
    with pytest.raises(ProposerContractError):
        RandomProgramProposer(constants=(1, 1))
    with pytest.raises(ProposerContractError):
        EvolutionaryProgramProposer(operators=("pow",))
    with pytest.raises(ProposerContractError):
        ExhaustiveExpressionProposer().propose(make_problem(), budget=0, seed=0)


def test_candidate_identity_is_stable_within_a_problem_and_scoped_across_problems():
    first = make_problem("sum-a")
    second = make_problem("sum-b")
    proposer = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    )
    candidate_a = next(
        item for item in proposer.propose(first, budget=20, seed=4).candidates
        if item.expression == "(x + y)"
    )
    candidate_b = next(
        item for item in proposer.propose(second, budget=20, seed=4).candidates
        if item.expression == "(x + y)"
    )
    assert candidate_a.expression_digest == candidate_b.expression_digest
    assert candidate_a.candidate_id != candidate_b.candidate_id
    assert candidate_a.to_hypothesis().statement != candidate_b.to_hypothesis().statement


def test_proposer_stops_before_exceeding_static_work_budget():
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(0,), operators=("add",)
    ).propose(make_problem(), budget=100, seed=5, work_budget=10)
    assert batch.work_budget == 10
    assert batch.work_used == 8
    assert batch.evaluations == 2
    assert batch.stop_reason == "work_budget_exhausted"


def test_candidate_identity_uses_a_nul_delimited_problem_expression_tuple():
    import hashlib

    problem = make_problem("identity-boundary")
    candidate = next(
        item for item in ExhaustiveExpressionProposer(
            max_nodes=3, constants=(0,), operators=("add",)
        ).propose(problem, budget=30, seed=2).candidates
        if item.expression == "(x + y)"
    )
    expected = "hyp-" + hashlib.sha256(
        (problem.problem_id + chr(0) + candidate.expression).encode("utf-8")
    ).hexdigest()[:20]
    assert candidate.candidate_id == expected
