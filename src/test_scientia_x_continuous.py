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
    run_particle_rejuvenation_benchmark,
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


def _degenerated_belief(particle_count=512):
    low, _ = make_beliefs(particle_count)
    belief = low
    for value in (0.25, 0.35, 0.30, 0.45, 0.40, 0.20):
        belief = belief.condition(ExactContinuousMeasurement(value))
    belief = belief.condition(IntervalCensoredMeasurement(-math.inf, 0.5))
    return belief


def test_rejuvenation_is_reproducible_and_preserves_the_full_posterior_target():
    initial = _degenerated_belief()
    assert len(initial.conditioning_history) == 7
    assert initial.effective_sample_size < initial.particle_count

    first = initial.rejuvenate(
        seed=9123, moves_per_particle=8, proposal_scale=0.12
    )
    second = initial.rejuvenate(
        seed=9123, moves_per_particle=8, proposal_scale=0.12
    )
    assert first == second
    assert first.belief.particles == second.belief.particles
    assert first.belief.weights == second.belief.weights
    assert first.belief.prior_mean_vector == initial.prior_mean_vector
    assert first.belief.prior_covariance == initial.prior_covariance
    assert first.belief.conditioning_history == initial.conditioning_history

    diagnostics = first.diagnostics
    assert diagnostics.attempted_moves == initial.particle_count * 8
    assert 0.0 <= diagnostics.acceptance_rate <= 1.0
    assert diagnostics.accepted_moves > 0
    assert diagnostics.effective_sample_size_before == pytest.approx(
        initial.effective_sample_size
    )
    assert diagnostics.effective_sample_size_after == pytest.approx(
        initial.particle_count
    )
    assert diagnostics.unique_particles_after >= 1
    assert all(-20.0 <= item[1] <= 20.0 for item in first.belief.particles)
    assert math.isfinite(first.belief.parameter_correlation)


def test_rejuvenation_state_serialization_retains_prior_and_censor_history():
    initial = _degenerated_belief(256)
    result = initial.rejuvenate(
        seed=101, moves_per_particle=4, proposal_scale=0.15
    )
    encoded = result.belief.to_dict()
    assert json.dumps(encoded, allow_nan=False)
    restored = CorrelatedGaussianParameterBelief.from_dict(encoded)
    assert restored == result.belief
    assert restored.conditioning_history == initial.conditioning_history
    assert restored.prior_mean_vector == initial.prior_mean_vector
    assert restored.prior_covariance == initial.prior_covariance


def test_rejuvenation_requires_a_registered_correlated_prior():
    with pytest.raises(ContinuousInferenceError, match="prior metadata"):
        CorrelatedGaussianParameterBelief(
            ((0.0, 0.0), (1.0, 0.1)),
            (0.5, 0.5),
        ).rejuvenate(seed=1)


def test_archive_rejuvenation_is_chronological_persistent_and_replayable(tmp_path):
    path = tmp_path / "continuous-rejuvenation.sqlite3"
    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    initial_experiments = make_experiments(256)
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(prior, initial_experiments, ledger=ledger)
    archive.observe("wide", 0.15, observation_id="before-rejuvenation")
    prior_state_digest = archive.state_digest
    diagnostics = archive.rejuvenate_experiment(
        "wide",
        seed=2026,
        moves_per_particle=5,
        proposal_scale=0.15,
    )
    assert set(diagnostics) == {"H_LOW", "H_HIGH"}
    assert archive.state_digest != prior_state_digest
    assert ledger.events[-1].event_type == "scientia_x.continuous_particle_rejuvenated"
    assert all(item.accepted_moves > 0 for item in diagnostics.values())
    final_state_digest = archive.state_digest
    final_posterior = dict(archive.posterior)
    final_experiment = archive.experiments["wide"]
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = ContinuousInferenceArchive(prior, initial_experiments, ledger=reopened)
    assert restored.state_digest == final_state_digest
    assert dict(restored.posterior) == pytest.approx(final_posterior)
    assert restored.experiments["wide"] == final_experiment
    assert restored.experiments["wide"].likelihood_beliefs["H_LOW"].effective_sample_size == pytest.approx(256.0)
    reopened.close()


def test_continuous_archive_detects_unrelated_event_interleaving_between_read_and_write(tmp_path):
    from scientia_x import LedgerConflictError

    path = tmp_path / "continuous-interleaved-event.sqlite3"
    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    experiments = make_experiments(128)
    model_ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(prior, experiments, ledger=model_ledger)
    external_ledger = EvidenceLedger(path)
    external_ledger.append(
        "scientia_x.external_proposal_archived",
        {"proposal_batch": "interleaved"},
        event_id="interleaved-between-read-and-write",
    )
    before = dict(archive.posterior)
    with pytest.raises(LedgerConflictError, match="stale"):
        archive.observe("wide", 0.2, observation_id="stale-after-external-event")
    assert dict(archive.posterior) == pytest.approx(before)
    model_ledger.close()
    external_ledger.close()


def test_registered_particle_rejuvenation_benchmark_passes():
    report = run_particle_rejuvenation_benchmark()
    assert report["protocol_id"] == "SCIENTIA-X-CONT-002"
    assert report["acceptance_passed"] is True
    assert report["diagnostics"]["attempted_moves"] == 512 * 8
    assert report["diagnostics"]["accepted_moves"] > 0



def test_continuous_replay_comparison_tolerates_subprecision_roundoff():
    from scientia_x.continuous import _numerically_equivalent

    recorded = {"posterior": [0.1234567890123456, 0.8765432109876544]}
    replayed = {"posterior": [0.1234567890123457, 0.8765432109876543]}
    changed = {"posterior": [0.1234567891123456, 0.8765432108876544]}

    assert _numerically_equivalent(recorded, replayed)
    assert not _numerically_equivalent(recorded, changed)
    assert _numerically_equivalent(
        {"acceptance_rate": 0.250000000000001, "moves": 12},
        {"acceptance_rate": 0.25, "moves": 12},
    )
    assert not _numerically_equivalent(
        {"acceptance_rate": 0.2501, "moves": 12},
        {"acceptance_rate": 0.25, "moves": 12},
    )


def test_persistent_archive_replays_across_small_likelihood_roundoff(tmp_path, monkeypatch):
    import scientia_x.continuous as continuous_module

    path = tmp_path / "continuous-portable-replay.sqlite3"
    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    initial_experiments = make_experiments(128)
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(prior, initial_experiments, ledger=ledger)
    archive.observe("wide", 0.15, observation_id="portable-replay-001")
    # Replay must also survive a later event on a different experiment; the
    # aggregate state digest covers the complete archive, not just one experiment.
    archive.observe("limited", 1.2, observation_id="portable-replay-002")
    expected_digest = archive.state_digest
    expected_posterior = dict(archive.posterior)
    expected_experiments = {
        key: value.to_dict() for key, value in archive.experiments.items()
    }
    ledger.close()

    original_likelihood = continuous_module._measurement_log_likelihood

    def alternate_libm_roundoff(measurement, mean, log_sigma):
        value = original_likelihood(measurement, mean, log_sigma)
        if math.isfinite(value):
            return value + (mean - log_sigma) * 1e-15
        return value

    monkeypatch.setattr(
        continuous_module, "_measurement_log_likelihood", alternate_libm_roundoff
    )
    from dataclasses import replace

    # A second runtime may reconstruct a model input with harmless last-bit drift.
    reopened_experiments = tuple(
        replace(experiment, cost=experiment.cost + 1e-15)
        for experiment in initial_experiments
    )
    reopened = EvidenceLedger(path)
    restored = ContinuousInferenceArchive(prior, reopened_experiments, ledger=reopened)
    assert restored.state_digest == expected_digest
    assert dict(restored.posterior) == pytest.approx(expected_posterior, rel=1e-12, abs=1e-14)
    assert {
        key: value.to_dict() for key, value in restored.experiments.items()
    } == expected_experiments
    reopened.close()



def test_rejuvenation_replay_runs_the_rejuvenation_again_and_then_adopts_the_record(tmp_path, monkeypatch):
    import scientia_x.continuous as continuous_module

    PRIOR = {"H_LOW": 0.5, "H_HIGH": 0.5}
    path = tmp_path / "continuous-rejuvenation-snapshot.sqlite3"
    experiments = make_experiments(128)
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    archive.observe("wide", 0.15, observation_id="rejuvenation-snapshot-observation")
    archive.rejuvenate_experiment("wide", seed=20261208, moves_per_particle=1)
    expected_digest = archive.state_digest
    expected_experiment = archive.experiments["wide"]
    ledger.close()

    calls = []
    original = continuous_module.CorrelatedGaussianParameterBelief.rejuvenate

    def counted(self, **kwargs):
        calls.append(kwargs["seed"])
        return original(self, **kwargs)

    monkeypatch.setattr(continuous_module.CorrelatedGaussianParameterBelief, "rejuvenate", counted)
    reopened = EvidenceLedger(path)
    restored = ContinuousInferenceArchive(PRIOR, experiments, ledger=reopened)
    # One call per hypothesis: the recorded particles are checked against a fresh run.
    assert len(calls) == 2
    assert restored.state_digest == expected_digest
    assert restored.experiments["wide"] == expected_experiment
    reopened.close()
