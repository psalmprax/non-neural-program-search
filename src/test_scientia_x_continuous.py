"""Continuous, interval-censored and correlated likelihood inference tests."""
import json
import math

import pytest

from scientia_x import (
    ContinuousExperiment,
    ContinuousInferenceArchive,
    ContinuousInferenceError,
    CorrelatedGaussianParameterBelief,
    DuplicateContinuousObservationError,
    EvidenceLedger,
    ExactContinuousMeasurement,
    IntervalCensoredMeasurement,
    score_continuous_experiments,
    run_continuous_censored_benchmark,
)


def make_beliefs(particle_count=512):
    low = CorrelatedGaussianParameterBelief.from_correlated_normal(
        (-0.8, math.log(0.65)),
        ((0.09, 0.028), (0.028, 0.12)),
        particle_count=particle_count,
        seed=101,
    )
    high = CorrelatedGaussianParameterBelief.from_correlated_normal(
        (0.8, math.log(0.65)),
        ((0.09, -0.024), (-0.024, 0.12)),
        particle_count=particle_count,
        seed=202,
    )
    return low, high


def make_experiments(particle_count=512):
    low, high = make_beliefs(particle_count)
    wide = ContinuousExperiment(
        "wide",
        "Uncensored scalar Gaussian observation",
        1.0,
        {"H_LOW": low, "H_HIGH": high},
    )
    limited = ContinuousExperiment(
        "limited",
        "Exact only inside the instrument's detection range",
        0.7,
        {"H_LOW": low, "H_HIGH": high},
        lower_reporting_limit=-0.4,
        upper_reporting_limit=0.4,
    )
    return wide, limited


def test_correlated_gaussian_sampler_preserves_parameter_dependence():
    low, high = make_beliefs(2048)
    assert low.particle_count == 2048
    assert low.effective_sample_size == pytest.approx(2048.0)
    assert low.parameter_correlation > 0.15
    assert high.parameter_correlation < -0.10
    assert low.covariance[0][1] > 0.0
    assert high.covariance[0][1] < 0.0


def test_exact_measurement_updates_correlated_parameter_particles():
    low, _ = make_beliefs()
    updated = low.condition(ExactContinuousMeasurement(0.9))
    assert updated.effective_sample_size < low.particle_count
    assert updated.mean_vector[0] > low.mean_vector[0]
    assert math.isfinite(updated.parameter_correlation)
    assert updated.particle_count == low.particle_count


@pytest.mark.parametrize(
    "measurement",
    [
        IntervalCensoredMeasurement(-math.inf, -0.5),
        IntervalCensoredMeasurement(0.5, math.inf),
        IntervalCensoredMeasurement(-0.2, 0.3),
    ],
)
def test_interval_censoring_updates_parameter_particles_by_interval_mass(measurement):
    low, _ = make_beliefs()
    predictive_mass = low.predictive_likelihood(measurement)
    updated = low.condition(measurement)
    assert 0.0 < predictive_mass <= 1.0
    assert updated.effective_sample_size <= low.particle_count
    assert updated.particle_count == low.particle_count


def test_extreme_tail_censoring_uses_stable_log_probability():
    low, _ = make_beliefs()
    measurement = IntervalCensoredMeasurement(-math.inf, -9.0)
    log_probability = low.log_predictive_likelihood(measurement)
    assert math.isfinite(log_probability)
    assert log_probability < -10.0


def test_measurement_and_experiment_serialization_is_strict_json():
    _, limited = make_experiments(128)
    restored = ContinuousExperiment.from_dict(limited.to_dict())
    assert restored.experiment_id == limited.experiment_id
    assert restored.lower_reporting_limit == -0.4
    assert restored.upper_reporting_limit == 0.4
    assert restored.likelihood_beliefs["H_LOW"].particle_count == 128
    assert json.dumps(limited.to_dict(), allow_nan=False)
    assert IntervalCensoredMeasurement(-math.inf, -0.4).to_dict() == {
        "kind": "interval", "lower": "-inf", "upper": -0.4
    }


def test_continuous_eig_scoring_is_reproducible_and_censor_aware():
    wide, limited = make_experiments(256)
    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    forward = score_continuous_experiments(
        prior, [wide, limited], draws=512, seed=77
    )
    repeated = score_continuous_experiments(
        prior, [wide, limited], draws=512, seed=77
    )
    reverse = score_continuous_experiments(
        prior, [limited, wide], draws=512, seed=77
    )
    assert forward == repeated == reverse
    assert {item.experiment_id for item in forward} == {"wide", "limited"}
    assert all(item.expected_information_gain_bits >= 0.0 for item in forward)
    assert all(item.monte_carlo_standard_error_bits >= 0.0 for item in forward)
    limited_score = next(item for item in forward if item.experiment_id == "limited")
    assert limited_score.simulated_censored_reports > 0
    assert limited_score.simulated_exact_reports > 0


def test_persistent_archive_updates_hypothesis_and_parameter_posteriors_and_replays(tmp_path):
    path = tmp_path / "continuous-posterior.sqlite3"
    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    initial_experiments = make_experiments(256)
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(prior, initial_experiments, ledger=ledger)
    registration = ledger.events[0]
    assert registration.event_type == ContinuousInferenceArchive.REGISTRATION_EVENT
    assert dict(archive.posterior) == pytest.approx(prior)

    first = archive.observe("wide", 0.15, observation_id="exact-001")
    assert isinstance(first.measurement, ExactContinuousMeasurement)
    assert math.fsum(first.probabilities.values()) == pytest.approx(1.0)
    assert archive.experiments["wide"].likelihood_beliefs["H_LOW"].effective_sample_size < 256

    censored = archive.observe("limited", 1.2, observation_id="censored-001")
    assert isinstance(censored.measurement, IntervalCensoredMeasurement)
    assert censored.measurement.lower == 0.4
    assert censored.measurement.upper == math.inf
    final_posterior = dict(archive.posterior)
    final_digest = archive.state_digest
    assert final_digest == censored.parameter_state_digest
    assert final_posterior != prior

    # Repeating the same observation ID/content is idempotent and returns its
    # original snapshot, even after later observations have been recorded.
    duplicate = archive.observe("wide", 0.15, observation_id="exact-001")
    assert duplicate == first
    with pytest.raises(DuplicateContinuousObservationError):
        archive.observe("wide", -0.7, observation_id="exact-001")
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = ContinuousInferenceArchive(prior, initial_experiments, ledger=reopened)
    assert dict(restored.posterior) == pytest.approx(final_posterior)
    assert restored.state_digest == final_digest
    assert restored.observe("wide", 0.15, observation_id="exact-001") == first
    assert restored.ledger.events[-1].event_type == ContinuousInferenceArchive.OBSERVATION_EVENT
    reopened.close()


def test_continuous_archive_allows_other_namespaced_evidence_before_registration(tmp_path):
    from scientia_x import ProposalMemory, ExhaustiveExpressionProposer, DiscoveryProblem

    path = tmp_path / "mixed-ledger.sqlite3"
    ledger = EvidenceLedger(path)
    problem = DiscoveryProblem(
        "mixed-ledger-problem", ("x",),
        ({"x": -1.0}, {"x": 1.0}, {"x": 2.0}),
        (-1.0, 1.0, 2.0), target_name="response",
    )
    batch = ExhaustiveExpressionProposer(
        max_nodes=1, constants=(0,), operators=("add",)
    ).propose(problem, budget=10, seed=5)
    ProposalMemory(ledger).archive_batch(batch)
    wide, _ = make_experiments(128)
    archive = ContinuousInferenceArchive(
        {"H_LOW": 0.5, "H_HIGH": 0.5}, [wide], ledger=ledger
    )
    assert ledger.events[0].event_type == "scientia_x.proposal_batch_archived"
    assert ledger.events[1].event_type == ContinuousInferenceArchive.REGISTRATION_EVENT
    archive.observe("wide", 0.5, observation_id="mixed-ledger-observation")
    ledger.close()


def test_stale_continuous_archive_cannot_append_over_a_newer_writer(tmp_path):
    from scientia_x import LedgerConflictError

    path = tmp_path / "continuous-stale-writer.sqlite3"
    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    experiments = make_experiments(128)
    ledger_a = EvidenceLedger(path)
    archive_a = ContinuousInferenceArchive(prior, experiments, ledger=ledger_a)
    ledger_b = EvidenceLedger(path)
    archive_b = ContinuousInferenceArchive(prior, experiments, ledger=ledger_b)
    archive_a.observe("wide", 0.25, observation_id="writer-a")
    before = dict(archive_b.posterior)
    with pytest.raises(LedgerConflictError, match="stale"):
        archive_b.observe("wide", -0.25, observation_id="writer-b")
    assert dict(archive_b.posterior) == pytest.approx(before)
    ledger_a.close()
    ledger_b.close()


def test_continuous_model_rejects_invalid_covariance_and_observations():
    with pytest.raises(ContinuousInferenceError, match="positive definite"):
        CorrelatedGaussianParameterBelief.from_correlated_normal(
            (0.0, 0.0), ((1.0, 2.0), (2.0, 1.0)), particle_count=32
        )
    with pytest.raises(ContinuousInferenceError, match="lower < upper"):
        IntervalCensoredMeasurement(1.0, 1.0)
    with pytest.raises(ContinuousInferenceError, match="all-real"):
        IntervalCensoredMeasurement(-math.inf, math.inf)
    with pytest.raises(ContinuousInferenceError, match="finite"):
        ExactContinuousMeasurement(float("nan"))


def test_registered_continuous_censored_benchmark_passes():
    report = run_continuous_censored_benchmark()
    assert report["protocol_id"] == "SCIENTIA-X-CONT-001"
    assert report["acceptance_passed"] is True
