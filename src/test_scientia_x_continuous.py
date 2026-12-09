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


# --------------------------------------------------------------------------------------------
# Replay repair of 9 December 2026 (docs/scientia-x.md, "Replaying continuous inference").
#
# The tests below use three devices.
#   * _genuine_rows runs a real archive and returns its events, so that a test can write them
#     again, changed or unchanged, into a fresh ledger through the ledger's own append. A row
#     written that way has a valid hash and sits in a valid chain: what remains to refuse it is
#     the archive's replay, which is what these tests are about.
#   * _one_ulp_noise stands in for another machine's maths library by moving every log
#     likelihood by one unit in the last place.
#   * the subprocess test near the end switches the real C library routines where it can.
# --------------------------------------------------------------------------------------------

import random
import sqlite3
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from scientia_x import LedgerConflictError, LedgerIntegrityError
from scientia_x.continuous import (
    CONTINUOUS_REJUVENATION_EVENT,
    CONTINUOUS_SCHEMA_VERSION,
    CONTINUOUS_SNAPSHOT_SCHEMA_VERSION,
    REPLAY_TOLERANCE,
)

PRIOR = {"H_LOW": 0.5, "H_HIGH": 0.5}
OBSERVATION_EVENT = ContinuousInferenceArchive.OBSERVATION_EVENT
SCRIPT = (
    ("observe", "wide", 0.15),
    ("observe", "limited", 1.2),          # right-censored at 0.4
    ("observe", "wide", -0.35),
    ("observe", "limited", 0.1),          # inside the reporting range: exact
    ("rejuvenate", "wide", 11),
    ("observe", "limited", -2.0),         # left-censored at -0.4
    ("observe", "wide", 0.15),            # the same value again, under a new ID
    ("rejuvenate", "limited", 12),
    ("observe", "wide", 0.6),
)


def _run_script(archive, script=SCRIPT):
    """Apply the steps and return the snapshot of every observation, in order."""
    snapshots = []
    for index, (kind, experiment_id, value) in enumerate(script):
        if kind == "observe":
            snapshots.append(archive.observe(experiment_id, value, observation_id=f"step-{index}"))
        else:
            archive.rejuvenate_experiment(
                experiment_id, seed=value, moves_per_particle=3, proposal_scale=0.25
            )
    return snapshots


def _genuine_rows(experiments, script=SCRIPT):
    """(event type, event ID, payload) of every event a real archive writes for the script."""
    ledger = EvidenceLedger()
    _run_script(ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger), script)
    rows = [
        (event.event_type, event.event_id, json.loads(json.dumps(event.to_dict()["payload"])))
        for event in ledger.events
    ]
    ledger.close()
    return rows


def _write_rows(path, rows):
    ledger = EvidenceLedger(path)
    for event_type, event_id, payload in rows:
        ledger.append(event_type, payload, event_id=event_id)
    ledger.close()


def _reopen(path, experiments):
    ledger = EvidenceLedger(path)
    try:
        return ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger), ledger
    except Exception:
        ledger.close()
        raise


def _experiments_after(rows, upto):
    """The experiment map after rows[upto], rebuilt from what the events record.

    An observation records weights: particles and prior carry over and the measurement joins the history. A
    rejuvenation records particles: the weights become uniform. Built with from_dict only, so that this
    reconstruction does not share code with the replay it is used to test.
    """
    experiments = {
        item["experiment_id"]: ContinuousExperiment.from_dict(item)
        for item in rows[0][2]["experiments"]
    }
    for _, _, payload in rows[1:upto + 1]:
        record = payload["state_after"]
        observed = "weights" in record
        experiment_id = payload["experiment_id"] if observed else payload["configuration"]["experiment_id"]
        experiment = experiments[experiment_id]
        beliefs = {}
        for hypothesis_id, belief in experiment.likelihood_beliefs.items():
            stored = belief.to_dict()
            if observed:
                stored["weights"] = record["weights"][hypothesis_id]
                stored["conditioning_history"] = stored["conditioning_history"] + [payload["measurement"]]
            else:
                count = len(stored["weights"])
                assert count & (count - 1) == 0, "uniform weights are exact only for a power of two"
                stored["particles"] = record["particles"][hypothesis_id]
                stored["weights"] = [1.0 / count] * count
            beliefs[hypothesis_id] = CorrelatedGaussianParameterBelief.from_dict(stored)
        experiments[experiment_id] = replace(experiment, likelihood_beliefs=beliefs)
    return experiments


def _refingerprint(rows, index, posterior=None):
    """Make the fingerprint of rows[index] agree with the state the row now carries."""
    payload = rows[index][2]
    if posterior is None:
        posterior = next(
            row[2]["state_after"]["posterior"]
            for row in reversed(rows[1:index + 1])
            if "posterior" in row[2]["state_after"]
        )
    payload["state_digest_after"] = ContinuousInferenceArchive._digest_of(
        posterior, _experiments_after(rows, index)
    )


def _one_ulp_noise(monkeypatch):
    """Move every log likelihood one unit in the last place, up or down by the particle."""
    import scientia_x.continuous as continuous_module

    original = continuous_module._measurement_log_likelihood

    def other_library(measurement, mean, log_sigma):
        value = original(measurement, mean, log_sigma)
        if not math.isfinite(value):
            return value
        upward = int(abs(mean) * 1e9) % 2 == 0
        return math.nextafter(value, math.inf if upward else -math.inf)

    monkeypatch.setattr(continuous_module, "_measurement_log_likelihood", other_library)
    return lambda: monkeypatch.setattr(
        continuous_module, "_measurement_log_likelihood", original
    )


def test_a_stored_belief_loads_back_unchanged_when_its_weights_do_not_sum_to_exactly_one():
    # The cause of the replay failure at pull request head 242bc30. Only the Mersenne Twister,
    # division and exact summation are used, so the same belief is found on every platform.
    rng = random.Random(20261209)
    belief = None
    for _ in range(200):
        candidate = CorrelatedGaussianParameterBelief(
            tuple((rng.random(), rng.random()) for _ in range(64)),
            tuple(rng.random() for _ in range(64)),
        )
        if math.fsum(candidate.weights) != 1.0:
            belief = candidate
            break
    assert belief is not None, "no belief with an inexact weight sum was found"
    total = math.fsum(belief.weights)
    assert abs(total - 1.0) < 1e-15
    # Dividing by the sum a second time, which loading used to do, changes the weights.
    assert tuple(weight / total for weight in belief.weights) != belief.weights

    stored = json.loads(json.dumps(belief.to_dict()))
    restored = CorrelatedGaussianParameterBelief.from_dict(stored)
    assert restored == belief
    assert restored.to_dict() == stored

    # Weights that are not normalised are still normalised on loading.
    doubled = dict(stored, weights=[2.0 * weight for weight in stored["weights"]])
    assert math.fsum(CorrelatedGaussianParameterBelief.from_dict(doubled).weights) == pytest.approx(1.0)


def test_state_events_record_the_numbers_they_compute_and_nothing_else():
    rows = _genuine_rows(make_experiments(64), SCRIPT[:5])
    assert rows[0][2]["schema_version"] == CONTINUOUS_SCHEMA_VERSION
    observation = rows[2][2]
    assert rows[2][0] == OBSERVATION_EVENT
    assert observation["schema_version"] == CONTINUOUS_SNAPSHOT_SCHEMA_VERSION
    assert observation["experiment_id"] == "limited"
    assert set(observation["state_after"]) == {"posterior", "weights"}
    assert math.fsum(observation["state_after"]["posterior"].values()) == pytest.approx(1.0)
    assert set(observation["state_after"]["weights"]) == {"H_LOW", "H_HIGH"}
    for weights in observation["state_after"]["weights"].values():
        assert len(weights) == 64 and abs(math.fsum(weights) - 1.0) < 1e-12
    rejuvenation = rows[5][2]
    assert rows[5][0] == CONTINUOUS_REJUVENATION_EVENT
    assert rejuvenation["schema_version"] == CONTINUOUS_SNAPSHOT_SCHEMA_VERSION
    assert set(rejuvenation["state_after"]) == {"particles"}
    for particles in rejuvenation["state_after"]["particles"].values():
        assert len(particles) == 64 and all(len(particle) == 2 for particle in particles)
    # Particles and the conditioning history are not repeated in every observation event, so an event does
    # not grow with the number of observations before it.
    first, last = (json.dumps(row[2]) for row in (_genuine_rows(make_experiments(64))[index] for index in (1, 9)))
    assert "conditioning_history" not in first and "particles" not in first
    assert abs(len(last) - len(first)) < 0.02 * len(first)
    # The states rebuilt from these records are the states the archive held.
    ledger = EvidenceLedger()
    archive = ContinuousInferenceArchive(PRIOR, make_experiments(64), ledger=ledger)
    _run_script(archive, SCRIPT[:5])
    assert _experiments_after(rows, 5) == dict(archive.experiments)
    ledger.close()


@pytest.mark.parametrize("steps", [1, 2, len(SCRIPT)])
def test_reopened_archive_holds_exactly_the_state_that_was_written(tmp_path, steps):
    # One event, the two-observation case that failed, and a longer run that crosses both
    # experiments, repeats a value, censors on both sides and rejuvenates twice.
    path = tmp_path / "replay.sqlite3"
    experiments = make_experiments(64)
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    snapshots = _run_script(archive, SCRIPT[:steps])
    digest = archive.state_digest
    posterior = dict(archive.posterior)
    state = dict(archive.experiments)
    ledger.close()

    restored, reopened = _reopen(path, experiments)
    assert restored.state_digest == digest
    assert dict(restored.posterior) == posterior
    assert dict(restored.experiments) == state
    # Asking again with a recorded ID returns the recorded snapshot, bit for bit.
    observed = [step for step in enumerate(SCRIPT[:steps]) if step[1][0] == "observe"]
    for (index, (_, experiment_id, value)), snapshot in zip(observed, snapshots):
        assert restored.observe(experiment_id, value, observation_id=f"step-{index}") == snapshot
    assert len(reopened.events) == steps + 1
    # The reopened archive can go on writing, and what it writes replays too.
    restored.observe("wide", -0.05, observation_id="after-reopening")
    final = restored.state_digest
    reopened.close()
    again, ledger_again = _reopen(path, experiments)
    assert again.state_digest == final
    ledger_again.close()


# With 64 particles the uniform weights a rejuvenation leaves are exact. With 237 they are not: 237 weights of
# 1/237 sum to 0.9999999999999999, the constructor divides by that, and the result sums to 1.0000000000000002.
# That is the case that broke loading at 242bc30, reached here through a rejuvenation.
@pytest.mark.parametrize("particle_count", [64, 237])
@pytest.mark.parametrize("writer_is_the_other_library", [False, True])
def test_replay_under_different_round_off_continues_from_the_recorded_state(
    tmp_path, monkeypatch, writer_is_the_other_library, particle_count
):
    uniform = CorrelatedGaussianParameterBelief(
        ((0.0, 0.0),) * particle_count, (1.0 / particle_count,) * particle_count
    ).weights
    assert (math.fsum(uniform) == 1.0) == (particle_count == 64)
    path = tmp_path / "round-off.sqlite3"
    experiments = make_experiments(particle_count)
    restore_arithmetic = _one_ulp_noise(monkeypatch)
    if not writer_is_the_other_library:
        restore_arithmetic()
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    _run_script(archive)
    written_digest = archive.state_digest
    written_state = dict(archive.experiments)
    written_posterior = dict(archive.posterior)
    ledger.close()

    # Switch to the other arithmetic for reading.
    if writer_is_the_other_library:
        restore_arithmetic()
    else:
        _one_ulp_noise(monkeypatch)
    # Computed afresh, the reader's arithmetic gives a different state: the test has teeth.
    own_ledger = EvidenceLedger()
    own = ContinuousInferenceArchive(PRIOR, experiments, ledger=own_ledger)
    _run_script(own)
    assert own.state_digest != written_digest
    own_ledger.close()

    restored, reopened = _reopen(path, experiments)
    assert restored.state_digest == written_digest
    assert dict(restored.experiments) == written_state
    assert dict(restored.posterior) == written_posterior
    # A further event written by the reader starts from the writer's numbers.
    restored.observe("limited", 0.2, observation_id="written-by-the-reader")
    reader_digest = restored.state_digest
    reopened.close()
    again, ledger_again = _reopen(path, experiments)
    assert again.state_digest == reader_digest
    ledger_again.close()


def _forge_posterior(rows):
    state = rows[1][2]["state_after"]
    state["posterior"] = {"H_HIGH": state["posterior"]["H_HIGH"] + 1e-6,
                          "H_LOW": state["posterior"]["H_LOW"] - 1e-6}
    _refingerprint(rows, 1)


def _forge_weights(rows):
    # A tenth of the weight moved onto the first particle.
    weights = rows[1][2]["state_after"]["weights"]
    weights["H_LOW"] = [0.9 * weight for weight in weights["H_LOW"]]
    weights["H_LOW"][0] += 0.1
    _refingerprint(rows, 1)


def _forge_weights_slightly(rows):
    # A change of one part in a billion: far above round-off, far below sight.
    weights = rows[1][2]["state_after"]["weights"]
    weights["H_LOW"] = [weight * (1.0 - 1e-9) for weight in weights["H_LOW"]]
    weights["H_LOW"][0] += 1e-9
    _refingerprint(rows, 1)


def _forge_unnormalised_weights(rows):
    weights = rows[1][2]["state_after"]["weights"]
    weights["H_LOW"] = [2.0 * weight for weight in weights["H_LOW"]]


def _forge_negative_weight(rows):
    weights = rows[1][2]["state_after"]["weights"]["H_LOW"]
    weights[1] += 2.0 * weights[0]
    weights[0] = -weights[0]


def _forge_weight_count(rows):
    rows[1][2]["state_after"]["weights"]["H_LOW"].pop()


def _forge_weights_of_one_hypothesis_only(rows):
    del rows[1][2]["state_after"]["weights"]["H_HIGH"]


def _forge_particles_in_an_observation(rows):
    rows[1][2]["state_after"]["particles"] = {"H_LOW": [[0.0, 0.0]] * 64, "H_HIGH": [[0.0, 0.0]] * 64}


def _forge_whole_experiment_in_an_observation(rows):
    # The form the unmerged commits 98c3659 to 2a8c953 wrote under schema 2. Its fingerprint is right.
    rows[1][2]["state_after"] = {
        "posterior": rows[1][2]["state_after"]["posterior"],
        "experiment": _experiments_after(rows, 1)["wide"].to_dict(),
    }


def _forge_fingerprint(rows):
    rows[1][2]["state_digest_after"] = "0" * 64


def _forge_measurement(rows):
    rows[1][2]["measurement"]["value"] = 0.16


def _forge_unknown_experiment(rows):
    rows[1][2]["experiment_id"] = "not-registered"


def _forge_other_experiment(rows):
    # The observation is attributed to the other experiment; its weights are left as recorded.
    rows[1][2]["experiment_id"] = "limited"


def _forge_event_identity(rows):
    rows[1] = (rows[1][0], "scientia-x:continuous-observation:" + "0" * 64, rows[1][2])


def _forge_extra_field(rows):
    rows[1][2]["note"] = "added afterwards"


def _forge_missing_state(rows):
    del rows[1][2]["state_after"]


def _forge_future_schema(rows):
    rows[1][2]["schema_version"] = 3


def _forge_old_schema_with_state(rows):
    rows[1][2]["schema_version"] = CONTINUOUS_SCHEMA_VERSION


def _forge_order(rows):
    rows[1], rows[2] = rows[2], rows[1]


@pytest.mark.parametrize(
    "forge, message",
    [
        (_forge_posterior, "not what the observation produces"),
        (_forge_weights, "not what the observation produces"),
        (_forge_weights_slightly, "not what the observation produces"),
        (_forge_unnormalised_weights, "weights do not sum to one"),
        (_forge_negative_weight, "weight record at event 2 is invalid"),
        (_forge_weight_count, "weight record at event 2 is malformed"),
        (_forge_weights_of_one_hypothesis_only, "weight record at event 2 is malformed"),
        (_forge_particles_in_an_observation, "state record at event 2 is malformed"),
        (_forge_whole_experiment_in_an_observation, "state record at event 2 holds a whole experiment"),
        (_forge_fingerprint, "fingerprint does not belong to the recorded state"),
        (_forge_measurement, "does not replay|not what the observation produces"),
        (_forge_unknown_experiment, "unknown experiment"),
        # Both experiments start from the same beliefs, so the numbers agree; the fingerprint is what ties
        # the event to the experiment that changed.
        (_forge_other_experiment, "fingerprint does not belong to the recorded state"),
        (_forge_event_identity, "event ID does not match"),
        (_forge_extra_field, "does not have the fields of schema 2"),
        (_forge_missing_state, "does not have the fields of schema 2"),
        (_forge_future_schema, "unsupported continuous-observation schema"),
        (_forge_old_schema_with_state, "does not have the fields of schema 1"),
        (_forge_order, "prior-state digest does not replay"),
    ],
    ids=lambda value: value.__name__.removeprefix("_forge_") if callable(value) else None,
)
def test_replay_refuses_an_altered_observation_event_with_a_valid_hash_chain(tmp_path, forge, message):
    experiments = make_experiments(64)
    rows = _genuine_rows(experiments, SCRIPT[:3])
    genuine = tmp_path / "genuine.sqlite3"
    _write_rows(genuine, rows)
    archive, ledger = _reopen(genuine, experiments)          # the unaltered rows replay
    assert len(ledger.events) == 4
    ledger.close()

    forge(rows)
    forged = tmp_path / "forged.sqlite3"
    _write_rows(forged, rows)
    check = EvidenceLedger(forged)
    assert check.verify() is True                             # the chain itself is intact
    check.close()
    with pytest.raises(LedgerIntegrityError, match=message):
        _reopen(forged, experiments)


def _forge_rejuvenated_particles(rows):
    particles = rows[2][2]["state_after"]["particles"]
    particles["H_LOW"] = [[mean + 1e-6, log_sigma] for mean, log_sigma in particles["H_LOW"]]
    _refingerprint(rows, 2)


def _forge_particle_outside_the_supported_range(rows):
    rows[2][2]["state_after"]["particles"]["H_LOW"][0][1] = 25.0


def _forge_particle_count(rows):
    rows[2][2]["state_after"]["particles"]["H_LOW"].pop()


def _forge_weights_in_a_rejuvenation(rows):
    rows[2][2]["state_after"]["weights"] = {"H_LOW": [1.0 / 64] * 64, "H_HIGH": [1.0 / 64] * 64}


def _forge_whole_experiment_in_a_rejuvenation(rows):
    rows[2][2]["state_after"] = {"experiment": _experiments_after(rows, 2)["wide"].to_dict()}


def _forge_rejuvenation_diagnostics(rows):
    rows[2][2]["diagnostics"]["H_LOW"]["accepted_moves"] += 1


def _forge_rejuvenation_seed(rows):
    # The event ID is the fingerprint of the configuration, so it has to be redone as well.
    from scientia_x.continuous import _continuous_rejuvenation_event_id

    rows[2][2]["configuration"]["seed"] += 1
    rows[2] = (rows[2][0], _continuous_rejuvenation_event_id(rows[2][2]["configuration"]), rows[2][2])


def _forge_rejuvenation_fingerprint(rows):
    rows[2][2]["state_digest_after"] = "f" * 64


def _forge_rejuvenation_extra_field(rows):
    rows[2][2]["experiment_after"] = {"experiment_id": "wide"}


@pytest.mark.parametrize(
    "forge, message",
    [
        (_forge_rejuvenated_particles, "not what the recorded seed and settings produce"),
        (_forge_rejuvenation_diagnostics, "not what the recorded seed and settings produce"),
        (_forge_rejuvenation_seed, "not what the recorded seed and settings produce"),
        (_forge_particle_outside_the_supported_range, "particle record at event 3 is invalid"),
        (_forge_particle_count, "particle record at event 3 is malformed"),
        (_forge_weights_in_a_rejuvenation, "state record at event 3 is malformed"),
        (_forge_whole_experiment_in_a_rejuvenation, "state record at event 3 holds a whole experiment"),
        (_forge_rejuvenation_fingerprint, "fingerprint does not belong to the recorded state"),
        (_forge_rejuvenation_extra_field, "does not have the fields of schema 2"),
    ],
    ids=lambda value: value.__name__.removeprefix("_forge_") if callable(value) else None,
)
def test_replay_refuses_an_altered_rejuvenation_event_with_a_valid_hash_chain(tmp_path, forge, message):
    experiments = make_experiments(64)
    rows = _genuine_rows(experiments, (("observe", "wide", 0.15), ("rejuvenate", "wide", 11)))
    forge(rows)
    forged = tmp_path / "forged-rejuvenation.sqlite3"
    _write_rows(forged, rows)
    with pytest.raises(LedgerIntegrityError, match=message):
        _reopen(forged, experiments)


def test_an_event_edited_in_the_database_file_is_refused_before_replay_starts(tmp_path):
    path = tmp_path / "edited.sqlite3"
    experiments = make_experiments(64)
    _write_rows(path, _genuine_rows(experiments, SCRIPT[:2]))
    connection = sqlite3.connect(path)
    connection.execute("DROP TRIGGER scientia_events_no_update")
    connection.execute(
        "UPDATE scientia_events SET payload_json = "
        "replace(payload_json, '\"value\":0.15', '\"value\":0.16') WHERE sequence = 2"
    )
    assert connection.total_changes == 1
    connection.commit()
    connection.close()
    with pytest.raises(LedgerIntegrityError, match="event hash mismatch at sequence 2"):
        EvidenceLedger(path)


def test_registration_accepts_the_same_model_rebuilt_with_different_round_off_and_keeps_the_record(tmp_path):
    path = tmp_path / "registration.sqlite3"
    experiments = make_experiments(64)
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    archive.observe("wide", 0.15, observation_id="after-registration")
    digest = archive.state_digest
    state = dict(archive.experiments)
    ledger.close()

    def rebuilt(experiment):
        # One unit in the last place on every particle, on the prior mean and on the cost,
        # as another machine's log, sine and cosine could give.
        beliefs = {
            hypothesis_id: replace(
                belief,
                particles=tuple(
                    (math.nextafter(mean, math.inf), math.nextafter(log_sigma, -math.inf))
                    for mean, log_sigma in belief.particles
                ),
                prior_mean_vector=tuple(
                    math.nextafter(value, math.inf) for value in belief.prior_mean_vector
                ),
            )
            for hypothesis_id, belief in experiment.likelihood_beliefs.items()
        }
        return replace(
            experiment, cost=math.nextafter(experiment.cost, math.inf), likelihood_beliefs=beliefs
        )

    restored, reopened = _reopen(path, tuple(rebuilt(item) for item in experiments))
    assert restored.state_digest == digest
    assert dict(restored.experiments) == state
    reopened.close()


def test_a_registration_whose_summary_numbers_do_not_follow_is_refused(tmp_path):
    experiments = make_experiments(64)
    rows = _genuine_rows(experiments, SCRIPT[:1])
    belief = rows[0][2]["experiments"][0]["likelihood_beliefs"]["H_LOW"]
    belief["effective_sample_size"] = belief["effective_sample_size"] - 1.0
    path = tmp_path / "registration-not-canonical.sqlite3"
    _write_rows(path, rows[:1])
    with pytest.raises(LedgerIntegrityError, match="not in canonical form"):
        _reopen(path, experiments)


def test_registration_still_refuses_a_different_model(tmp_path):
    path = tmp_path / "different-model.sqlite3"
    experiments = make_experiments(64)
    ledger = EvidenceLedger(path)
    ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    ledger.close()

    wide, limited = experiments
    candidates = {
        "another seed": make_experiments(64)[:1] + (replace(
            limited,
            likelihood_beliefs={
                "H_LOW": CorrelatedGaussianParameterBelief.from_correlated_normal(
                    (-0.8, math.log(0.65)), ((0.09, 0.028), (0.028, 0.12)),
                    particle_count=64, seed=999,
                ),
                "H_HIGH": limited.likelihood_beliefs["H_HIGH"],
            },
        ),),
        "another cost": (replace(wide, cost=1.0 + 1e-9), limited),
        "another reporting limit": (wide, replace(limited, upper_reporting_limit=0.4 + 1e-9)),
        "another particle count": make_experiments(128),
        "one experiment fewer": (wide,),
    }
    for label, other in candidates.items():
        with pytest.raises(LedgerConflictError, match="different continuous-inference model"):
            _reopen(path, other)
    with pytest.raises(LedgerConflictError, match="different continuous-inference model"):
        ledger = EvidenceLedger(path)
        try:
            ContinuousInferenceArchive({"H_LOW": 0.5 + 1e-9, "H_HIGH": 0.5 - 1e-9}, experiments, ledger=ledger)
        finally:
            ledger.close()


def _fingerprint_only(rows):
    """The same events in the form written before the repair: a fingerprint and no state."""
    for _, _, payload in rows[1:]:
        del payload["state_after"]
        payload["schema_version"] = CONTINUOUS_SCHEMA_VERSION
    return rows


def test_ledgers_written_before_the_repair_still_replay_where_arithmetic_is_identical(tmp_path):
    # scripts/check_242bc30/ledger_tool.py confirms on a real ledger written by commit 72fdfb3
    # that these rows are what that code wrote.
    path = tmp_path / "fingerprint-only.sqlite3"
    experiments = make_experiments(64)
    reference_ledger = EvidenceLedger()
    reference = ContinuousInferenceArchive(PRIOR, experiments, ledger=reference_ledger)
    _run_script(reference)
    _write_rows(path, _fingerprint_only(_genuine_rows(experiments)))

    restored, reopened = _reopen(path, experiments)
    assert restored.state_digest == reference.state_digest
    assert dict(restored.experiments) == dict(reference.experiments)
    # New events are written in the new form after the old ones, and the mixture replays.
    restored.observe("wide", 0.3, observation_id="first-event-in-the-new-form")
    restored.rejuvenate_experiment("wide", seed=77, moves_per_particle=2)
    digest = restored.state_digest
    versions = [event.payload["schema_version"] for event in reopened.events]
    assert versions == [1] * (len(SCRIPT) + 1) + [2, 2]
    reopened.close()
    reference_ledger.close()
    again, ledger_again = _reopen(path, experiments)
    assert again.state_digest == digest
    ledger_again.close()


def test_a_ledger_written_before_the_repair_says_why_it_cannot_replay_under_other_round_off(
    tmp_path, monkeypatch
):
    path = tmp_path / "fingerprint-only-elsewhere.sqlite3"
    experiments = make_experiments(64)
    _write_rows(path, _fingerprint_only(_genuine_rows(experiments)))
    _one_ulp_noise(monkeypatch)
    with pytest.raises(LedgerIntegrityError) as refusal:
        _reopen(path, experiments)
    text = str(refusal.value)
    assert "continuous posterior replay mismatch at event" in text
    assert "schema 1" in text and "bit for bit" in text


def test_the_archive_refuses_to_write_a_state_that_would_not_load_back(monkeypatch):
    import scientia_x.continuous as continuous_module

    experiments = make_experiments(64)
    ledger = EvidenceLedger()
    archive = ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    archive.observe("wide", 0.15, observation_id="written")
    digest = archive.state_digest
    events = len(ledger.events)

    # A rebuild that does not give back what was recorded stands in for any future change that would make a
    # written state unreadable.
    original = continuous_module.CorrelatedGaussianParameterBelief._with_weights_as_given.__func__

    def lossy(cls, particles, *arguments, **options):
        nudged = tuple((mean + 1e-9, log_sigma) for mean, log_sigma in particles)
        return original(cls, nudged, *arguments, **options)

    monkeypatch.setattr(
        continuous_module.CorrelatedGaussianParameterBelief,
        "_with_weights_as_given",
        classmethod(lossy),
    )
    with pytest.raises(ContinuousInferenceError, match="would not replay"):
        archive.observe("wide", 0.2, observation_id="refused")
    with pytest.raises(ContinuousInferenceError, match="would not replay"):
        archive.rejuvenate_experiment("wide", seed=5, moves_per_particle=1)
    monkeypatch.undo()
    assert len(ledger.events) == events
    assert archive.state_digest == digest
    ledger.close()


def test_a_stale_writer_adds_nothing_and_keeps_the_state_it_had(tmp_path):
    path = tmp_path / "stale.sqlite3"
    experiments = make_experiments(64)
    first, first_ledger = _reopen(path, experiments)
    second, second_ledger = _reopen(path, experiments)
    first.observe("wide", 0.25, observation_id="from-the-first-writer")
    digest = second.state_digest
    state = dict(second.experiments)
    for attempt in (
        lambda: second.observe("limited", 0.1, observation_id="from-the-stale-writer"),
        lambda: second.rejuvenate_experiment("wide", seed=3, moves_per_particle=1),
    ):
        with pytest.raises(LedgerConflictError, match="stale"):
            attempt()
        assert second.state_digest == digest
        assert dict(second.experiments) == state
    assert len(second_ledger.events) == 2
    first_ledger.close()
    second_ledger.close()
    # Reopened, the second writer sees the first writer's event and can continue.
    caught_up, ledger = _reopen(path, experiments)
    assert caught_up.state_digest == first.state_digest
    caught_up.observe("limited", 0.1, observation_id="after-catching-up")
    ledger.close()


def test_replay_tolerance_grows_with_the_size_of_the_log_terms_and_not_otherwise():
    tolerance = ContinuousInferenceArchive._replay_tolerance
    assert tolerance(0.0) == REPLAY_TOLERANCE
    assert tolerance(999.0) == pytest.approx(1000.0 * REPLAY_TOLERANCE)


def test_an_observation_far_from_a_tight_particle_cloud_replays_under_other_round_off(
    tmp_path, monkeypatch
):
    # A thousand standard deviations from a cloud that is much narrower than the noise: the
    # log likelihoods are near -500,000 and almost equal, so the weights stay spread out and
    # round-off in the log terms reaches them. The difference between writer and reader is
    # then about 1e-10, above REPLAY_TOLERANCE itself, and only the scaling by the size of
    # the log terms lets a valid ledger through. A real change is still refused.
    def tight(center, seed):
        return CorrelatedGaussianParameterBelief.from_correlated_normal(
            (center, 0.0), ((1e-10, 0.0), (0.0, 1e-10)), particle_count=64, seed=seed
        )

    experiments = (
        ContinuousExperiment("wide", "tight cloud", 1.0, {"H_LOW": tight(0.0, 1), "H_HIGH": tight(0.3, 2)}),
    )
    path = tmp_path / "far.sqlite3"
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(PRIOR, experiments, ledger=ledger)
    snapshot = archive.observe("wide", 1000.0, observation_id="far")
    assert snapshot.log_evidence < -400000.0
    written_digest = archive.state_digest
    written_posterior = dict(archive.posterior)
    rows = [
        (event.event_type, event.event_id, json.loads(json.dumps(event.to_dict()["payload"])))
        for event in ledger.events
    ]
    ledger.close()

    _one_ulp_noise(monkeypatch)
    own_ledger = EvidenceLedger()
    own = ContinuousInferenceArchive(PRIOR, experiments, ledger=own_ledger)
    own.observe("wide", 1000.0, observation_id="far")
    gap = max(
        abs(own.posterior[key] - written_posterior[key]) / max(own.posterior[key], written_posterior[key])
        for key in written_posterior
    )
    own_ledger.close()
    assert gap > 10.0 * REPLAY_TOLERANCE

    restored, reopened = _reopen(path, experiments)
    assert restored.state_digest == written_digest
    reopened.close()

    # The wider tolerance is still far below a change anyone would make on purpose.
    rows[1][2]["state_after"]["posterior"] = {"H_HIGH": 1.0 - 1e-3, "H_LOW": 1e-3}
    _refingerprint(rows, 1)
    forged = tmp_path / "far-forged.sqlite3"
    _write_rows(forged, rows)
    with pytest.raises(LedgerIntegrityError, match="not what the observation produces"):
        _reopen(forged, experiments)


_CHILD = r"""
import json, math, random, sys
sys.path.insert(0, sys.argv[1])
from scientia_x import (ContinuousExperiment, ContinuousInferenceArchive,
                        CorrelatedGaussianParameterBelief, EvidenceLedger)
low = CorrelatedGaussianParameterBelief.from_correlated_normal(
    (-0.8, math.log(0.65)), ((0.09, 0.028), (0.028, 0.12)), particle_count=128, seed=101)
high = CorrelatedGaussianParameterBelief.from_correlated_normal(
    (0.8, math.log(0.65)), ((0.09, -0.024), (-0.024, 0.12)), particle_count=128, seed=202)
experiments = [
    ContinuousExperiment("wide", "no censoring", 1.0, {"H_LOW": low, "H_HIGH": high}),
    ContinuousExperiment("limited", "exact inside the range", 0.7, {"H_LOW": low, "H_HIGH": high},
                         lower_reporting_limit=-0.4, upper_reporting_limit=0.4),
]
mode, path = sys.argv[2], sys.argv[3]
ledger = EvidenceLedger(path)
archive = ContinuousInferenceArchive({"H_LOW": 0.5, "H_HIGH": 0.5}, experiments, ledger=ledger)
if mode == "write":
    values = random.Random(7)
    for index in range(24):
        name = "wide" if index % 2 == 0 else "limited"
        archive.observe(name, round(values.uniform(-1.3, 1.3), 3), observation_id=f"obs-{index}")
        if index % 6 == 5:
            archive.rejuvenate_experiment(name, seed=100 + index, moves_per_particle=3)
print(json.dumps({"events": len(ledger.events), "digest": archive.state_digest}))
ledger.close()
"""


def _child(mode, path, tunables):
    import os

    environment = dict(os.environ, GLIBC_TUNABLES=tunables)
    result = subprocess.run(
        [sys.executable, "-c", _CHILD, str(Path(__file__).resolve().parent), mode, str(path)],
        capture_output=True, text=True, env=environment, timeout=300,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_a_ledger_written_with_one_set_of_c_library_maths_routines_reopens_with_the_other(tmp_path):
    # glibc on x86-64 chooses between maths routines that use fused multiply-add and ones that
    # do not, and the two round the last bit of exp, log, erfc, sine and cosine differently for
    # a small share of arguments. GLIBC_TUNABLES makes the choice from outside the process.
    # This is the difference that made a ledger written on one machine unreadable on another.
    import platform

    if sys.platform != "linux" or platform.libc_ver()[0] != "glibc":
        pytest.skip("needs glibc on Linux, whose maths routines can be switched from outside")
    plain, without_fma = "", "glibc.cpu.hwcaps=-FMA,-FMA4"
    written = {}
    for label, tunables in (("plain", plain), ("without_fma", without_fma)):
        written[label] = _child("write", tmp_path / f"{label}.sqlite3", tunables)
        assert written[label]["events"] == 1 + 24 + 4
    if written["plain"]["digest"] == written["without_fma"]["digest"]:
        pytest.skip(
            "on this machine both sets of maths routines give the same state for this run "
            "(no fused multiply-add, or the tunable is not honoured), so there is nothing to compare"
        )
    for label, other in (("plain", without_fma), ("without_fma", plain)):
        reopened = _child("read", tmp_path / f"{label}.sqlite3", other)
        assert reopened == written[label]
