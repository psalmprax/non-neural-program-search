from __future__ import annotations

import pytest

from scientia_x.uncertainty import (
    DirichletCategoricalLikelihood,
    UncertainCategoricalExperiment,
    run_likelihood_uncertainty_benchmark,
    score_uncertain_experiments,
)


def test_dirichlet_predictive_mean_variance_and_conjugate_update():
    belief = DirichletCategoricalLikelihood.from_counts(
        {"positive": 9, "negative": 1},
        prior_alpha=1.0,
    )
    assert belief.mean_probabilities["positive"] == pytest.approx(10 / 12)
    assert belief.mean_probabilities["negative"] == pytest.approx(2 / 12)
    assert 0.0 < belief.variance_probabilities["positive"] < 0.1

    updated = belief.observe("negative", count=3)
    assert updated.concentrations["negative"] == pytest.approx(5.0)
    assert updated.concentrations["positive"] == pytest.approx(10.0)
    assert belief.concentrations["negative"] == pytest.approx(2.0)


def test_dirichlet_uncertainty_contract_validation():
    with pytest.raises(ValueError):
        DirichletCategoricalLikelihood({"yes": 1.0})
    with pytest.raises(ValueError):
        DirichletCategoricalLikelihood({"yes": 0.0, "no": 1.0})
    with pytest.raises(ValueError):
        DirichletCategoricalLikelihood.from_counts({"yes": -1, "no": 2})
    with pytest.raises(ValueError):
        DirichletCategoricalLikelihood.from_counts({"yes": 2, "no": 1}, prior_alpha=0.0)


def test_uncertain_experiment_updates_each_hypothesis_conditional_likelihood():
    experiment = UncertainCategoricalExperiment(
        "test",
        "test model",
        1.0,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 8.0, "no": 2.0}),
            "H2": DirichletCategoricalLikelihood({"yes": 2.0, "no": 8.0}),
        },
    )
    updated = experiment.observe("yes")
    assert updated.likelihood_beliefs["H1"].concentrations["yes"] == pytest.approx(9.0)
    assert updated.likelihood_beliefs["H2"].concentrations["yes"] == pytest.approx(3.0)
    assert experiment.likelihood_beliefs["H2"].concentrations["yes"] == pytest.approx(2.0)


def test_uncertain_experiment_exports_posterior_predictive_mean():
    experiment = UncertainCategoricalExperiment(
        "test",
        "test model",
        0.5,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 9.0, "no": 1.0}),
            "H2": DirichletCategoricalLikelihood({"yes": 1.0, "no": 9.0}),
        },
    )
    fixed = experiment.predictive_experiment()
    assert fixed.likelihoods["H1"]["yes"] == pytest.approx(0.9)
    assert fixed.likelihoods["H2"]["yes"] == pytest.approx(0.1)


def test_likelihood_uncertainty_score_is_reproducible_and_reports_quantiles():
    posterior = {"H1": 0.5, "H2": 0.5}
    experiment = UncertainCategoricalExperiment(
        "stable",
        "stable but imperfect classifier",
        0.5,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 90.0, "no": 10.0}),
            "H2": DirichletCategoricalLikelihood({"yes": 10.0, "no": 90.0}),
        },
    )
    first = score_uncertain_experiments(
        posterior, [experiment], draws=256, seed=123, lower_quantile=0.10
    )
    second = score_uncertain_experiments(
        posterior, [experiment], draws=256, seed=123, lower_quantile=0.10
    )
    assert first == second
    item = first[0]
    assert item["lower_quantile_eig_bits"] <= item["mean_eig_bits"]
    assert item["mean_eig_bits"] <= item["upper_90_quantile_eig_bits"]
    assert item["std_eig_bits"] >= 0.0
    assert item["robust_rank"] == 1


def test_lower_quantile_selection_prefers_calibrated_likelihood_over_fragile_plugin_model():
    posterior = {"H1": 0.5, "H2": 0.5}
    fragile = UncertainCategoricalExperiment(
        "fragile",
        "high-variance uncalibrated classifier",
        0.5,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 0.5, "no": 0.5}),
            "H2": DirichletCategoricalLikelihood({"yes": 0.5, "no": 0.5}),
        },
    )
    calibrated = UncertainCategoricalExperiment(
        "calibrated",
        "strongly calibrated classifier",
        0.5,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 90.0, "no": 10.0}),
            "H2": DirichletCategoricalLikelihood({"yes": 10.0, "no": 90.0}),
        },
    )
    ranked = score_uncertain_experiments(
        posterior, [fragile, calibrated], draws=2048, seed=20261208,
        lower_quantile=0.10,
    )
    by_id = {item["experiment_id"]: item for item in ranked}
    assert by_id["fragile"]["plug_in_mean_likelihood_eig_bits"] == pytest.approx(0.0)
    assert by_id["fragile"]["mean_eig_bits"] > 0.05
    assert ranked[0]["experiment_id"] == "calibrated"
    assert by_id["calibrated"]["lower_quantile_eig_per_cost"] > (
        by_id["fragile"]["lower_quantile_eig_per_cost"]
    )


def test_uncertain_experiment_scoring_is_invariant_to_input_order():
    posterior = {"H1": 0.5, "H2": 0.5}
    fragile = UncertainCategoricalExperiment(
        "fragile", "fragile model", 0.4,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 0.5, "no": 0.5}),
            "H2": DirichletCategoricalLikelihood({"yes": 0.5, "no": 0.5}),
        },
    )
    calibrated = UncertainCategoricalExperiment(
        "calibrated", "calibrated model", 0.4,
        {
            "H1": DirichletCategoricalLikelihood({"yes": 50.0, "no": 10.0}),
            "H2": DirichletCategoricalLikelihood({"yes": 10.0, "no": 50.0}),
        },
    )
    forward = score_uncertain_experiments(
        posterior, [fragile, calibrated], draws=128, seed=7
    )
    reverse = score_uncertain_experiments(
        posterior, [calibrated, fragile], draws=128, seed=7
    )
    assert forward == reverse


def test_preregistered_likelihood_uncertainty_benchmark_passes():
    report = run_likelihood_uncertainty_benchmark()
    assert report["protocol_id"] == "SCIENTIA-X-BENCH-003"
    assert report["acceptance_passed"] is True
