from __future__ import annotations

import pytest

from scientia_x.adaptive_benchmark import run_adaptive_planning_benchmark
from scientia_x.core import (
    EvidenceLedger,
    Experiment,
    Hypothesis,
    HypothesisArchive,
    LedgerConflictError,
)


def _branching_fixture():
    hypotheses = (
        Hypothesis("H1", "state 1", 0.25),
        Hypothesis("H2", "state 2", 0.25),
        Hypothesis("H3", "state 3", 0.25),
        Hypothesis("H4", "state 4", 0.25),
    )
    experiments = (
        Experiment("A_partition", "separate two pairs", 0.70, {
            "H1": {"left": 1.0, "right": 0.0},
            "H2": {"left": 1.0, "right": 0.0},
            "H3": {"left": 0.0, "right": 1.0},
            "H4": {"left": 0.0, "right": 1.0},
        }),
        Experiment("B_isolate_H1", "isolate H1", 0.30, {
            "H1": {"yes": 1.0, "no": 0.0},
            "H2": {"yes": 0.0, "no": 1.0},
            "H3": {"yes": 0.0, "no": 1.0},
            "H4": {"yes": 0.0, "no": 1.0},
        }),
        Experiment("C_isolate_H3", "isolate H3", 0.30, {
            "H1": {"yes": 0.0, "no": 1.0},
            "H2": {"yes": 0.0, "no": 1.0},
            "H3": {"yes": 1.0, "no": 0.0},
            "H4": {"yes": 0.0, "no": 1.0},
        }),
    )
    return hypotheses, experiments


def test_exact_adaptive_plan_uses_outcome_conditioned_followups_and_beats_greedy():
    report = run_adaptive_planning_benchmark()
    adaptive = report["adaptive_exact"]
    greedy = report["greedy_receding_eig_per_cost"]

    assert report["acceptance_passed"] is True
    assert adaptive["status"] == "PLANNED"
    assert adaptive["first_experiment_id"] == "A_partition"
    assert adaptive["expected_terminal_entropy_bits"] == pytest.approx(0.0)
    assert adaptive["expected_cost"] == pytest.approx(1.0)
    assert greedy["first_experiment_id"] in ("B_isolate_H1", "C_isolate_H3")
    assert greedy["expected_terminal_entropy_bits"] == pytest.approx(0.5)
    assert report["paired_differences"]["greedy_minus_adaptive_terminal_entropy_bits"] == pytest.approx(0.5)

    branches = adaptive["policy"]["branches"]
    assert branches["left"]["next"]["experiment_id"] == "B_isolate_H1"
    assert branches["right"]["next"]["experiment_id"] == "C_isolate_H3"


def test_adaptive_planner_abstains_when_search_node_budget_is_exceeded():
    hypotheses, experiments = _branching_fixture()
    archive = HypothesisArchive(hypotheses)

    result = archive.plan_adaptive_experiments(
        experiments, total_budget=1.0, max_search_nodes=1
    )

    assert result["status"] == "UNRESOLVED_SEARCH_BUDGET"
    assert result["policy"] is None
    assert result["first_experiment_id"] is None
    assert result["states_evaluated"] > result["max_search_nodes"]


def test_adaptive_plans_are_persisted_without_changing_posterior(tmp_path):
    hypotheses, experiments = _branching_fixture()
    ledger_path = tmp_path / "adaptive-plan.sqlite"
    archive = HypothesisArchive(hypotheses, ledger=EvidenceLedger(ledger_path))
    before = archive.posterior

    result = archive.plan_adaptive_experiments(experiments, total_budget=1.0)

    assert result["status"] == "PLANNED"
    assert archive.posterior == before
    assert result["policy_sha256"]
    restored = HypothesisArchive(
        hypotheses, ledger=EvidenceLedger(ledger_path)
    )
    assert restored.posterior == before


def test_stale_archive_cannot_commit_an_adaptive_plan(tmp_path):
    hypotheses, experiments = _branching_fixture()
    ledger_path = tmp_path / "shared-adaptive.sqlite"
    stale = HypothesisArchive(hypotheses, ledger=EvidenceLedger(ledger_path))
    current = HypothesisArchive(hypotheses, ledger=EvidenceLedger(ledger_path))

    current.observe(experiments[0], "left", observation_id="current-observation")
    with pytest.raises(LedgerConflictError, match="stale"):
        stale.plan_adaptive_experiments(experiments, total_budget=1.0)


def test_adaptive_planner_handles_zero_budget_without_forcing_an_experiment():
    hypotheses, experiments = _branching_fixture()
    archive = HypothesisArchive(hypotheses)

    result = archive.plan_adaptive_experiments(experiments, total_budget=0.0)

    assert result["status"] == "NO_INFORMATIVE_PLAN"
    assert result["first_experiment_id"] is None
    assert result["expected_information_gain_bits"] == pytest.approx(0.0)
    assert result["expected_cost"] == pytest.approx(0.0)
