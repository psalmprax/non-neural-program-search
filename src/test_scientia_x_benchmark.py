"""Controlled benchmark tests for SCIENTIA-X experiment selection."""
import math

import pytest

from scientia_x.benchmark import (
    CONDITIONS,
    DEFAULT_COST_BUDGET,
    PROTOCOL_ID,
    STRATEGIES,
    experiment_bank,
    predictive_mean_variance,
    run_benchmark,
    _pick_experiment,
)
from scientia_x import Hypothesis, HypothesisArchive


def test_equal_mean_shape_experiment_has_information_but_zero_mean_residual_signal():
    hypotheses = [
        Hypothesis("H0", "H0", 1.0),
        Hypothesis("H1", "H1", 1.0),
        Hypothesis("H2", "H2", 1.0),
        Hypothesis("H3", "H3", 1.0),
    ]
    archive = HypothesisArchive(hypotheses)
    shape = next(item for item in experiment_bank("distributional")
                 if item.experiment_id == "07_equal_mean_shape")
    assert predictive_mean_variance(shape, archive.posterior) == pytest.approx(0.0)
    score = archive.score_experiments([shape])[0]
    assert score.expected_information_gain_bits > 0.0


def test_binary_only_bank_has_shared_hypothesis_universe_and_valid_costs():
    bank = experiment_bank("binary_only")
    assert len(bank) == 6
    assert len({item.experiment_id for item in bank}) == len(bank)
    assert all(set(item.likelihoods) == {"H0", "H1", "H2", "H3"} for item in bank)
    assert all(item.cost > 0 for item in bank)


def test_benchmark_is_reproducible_under_fixed_seed():
    first = run_benchmark(trials=12, seed=12345, cost_budget=DEFAULT_COST_BUDGET)
    second = run_benchmark(trials=12, seed=12345, cost_budget=DEFAULT_COST_BUDGET)
    assert first == second
    assert first["protocol_id"] == PROTOCOL_ID


def test_benchmark_compares_all_strategies_in_both_conditions():
    result = run_benchmark(trials=20, seed=7)
    assert set(result["conditions"]) == set(CONDITIONS)
    for condition in CONDITIONS:
        summary = result["conditions"][condition]["strategies"]
        assert set(summary) == set(STRATEGIES)
        for strategy in STRATEGIES:
            row = summary[strategy]
            assert row["trials"] == 20
            assert 0.0 <= row["top1_accuracy"] <= 1.0
            assert 0.0 <= row["identification_rate_at_0_90"] <= 1.0
            assert 0.0 <= row["false_confidence_rate_at_0_90"] <= 1.0
            assert 0.0 <= row["spent_cost_mean"] <= result["cost_budget"] + 1e-12
            for key in ("top1_accuracy", "true_hypothesis_posterior_mean",
                        "posterior_entropy_bits_mean", "brier_score_mean",
                        "log_loss_nats_mean", "spent_cost_mean"):
                assert math.isfinite(row[key])
            assert len(row["true_hypothesis_posterior_mean_normal_approx_95"]) == 2
            assert len(row["posterior_entropy_bits_mean_normal_approx_95"]) == 2
        paired = result["conditions"][condition]["paired_eig_minus_baseline"]
        assert set(paired) == {"random", "fixed", "mean_residual"}
        for baseline in paired.values():
            assert "true_hypothesis_posterior" in baseline
            assert "posterior_entropy_bits" in baseline
            assert len(baseline["true_hypothesis_posterior"]["normal_approx_95"]) == 2


def test_run_benchmark_rejects_bad_protocol_parameters():
    with pytest.raises(ValueError):
        run_benchmark(trials=0)
    with pytest.raises(ValueError):
        run_benchmark(cost_budget=float("nan"))
    with pytest.raises(ValueError):
        run_benchmark(conditions=("unknown",))
    with pytest.raises(ValueError):
        run_benchmark(conditions=("binary_only", "binary_only"))


def test_eig_benchmark_policy_abstains_when_no_information_is_available():
    from random import Random

    hypotheses = [
        Hypothesis("H0", "H0", 1.0),
        Hypothesis("H1", "H1", 1.0),
    ]
    archive = HypothesisArchive(hypotheses)
    no_signal = __import__("scientia_x").Experiment(
        "no-signal", "Same distribution under every hypothesis", 1.0,
        {"H0": {"yes": 0.5, "no": 0.5},
         "H1": {"yes": 0.5, "no": 0.5}},
        {"outcome_scores": {"no": 0.0, "yes": 1.0}},
    )
    assert _pick_experiment("eig", archive, [no_signal], Random(1)) is None
