"""Continuous and censored likelihood inference with correlated parameter particles.

Each hypothesis-conditional likelihood is represented by a weighted particle
approximation over (mean, log_standard_deviation). The joint particle cloud
preserves posterior dependence between those parameters. Exact measurements
update weights using a Gaussian density; interval-censored measurements use
the probability mass of the reported interval.

This is an explicit approximate inference model: particles are not rejuvenated
after conditioning, so effective sample size is reported and very concentrated
posteriors must be recalibrated with new particles. Predictive experiment
scoring is Monte Carlo. The module does not claim exact conjugacy or guaranteed
calibration under model misspecification.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import random
import threading
from functools import wraps
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from .core import (
    EvidenceLedger,
    LedgerConflictError,
    LedgerIntegrityError,
)

CONTINUOUS_SCHEMA_VERSION = 1
CONTINUOUS_REGISTRATION_EVENT = "scientia_x.continuous_inference_registered"
CONTINUOUS_OBSERVATION_EVENT = "scientia_x.continuous_observation_recorded"
CONTINUOUS_MODEL_ID = "gaussian-correlated-parameter-particles-v1"
_LOG_SIGMA_MIN = -20.0
_LOG_SIGMA_MAX = 20.0
_LOG_TWO_PI = math.log(2.0 * math.pi)
_SQRT_TWO = math.sqrt(2.0)


class ContinuousInferenceError(ValueError):
    """Invalid continuous model, observation, or posterior state."""


class DuplicateContinuousObservationError(ContinuousInferenceError):
    """An observation ID was reused for different content."""


@dataclass(frozen=True)
class ExactContinuousMeasurement:
    value: float

    def __post_init__(self) -> None:
        value = _finite(self.value, "measurement value")
        object.__setattr__(self, "value", value)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": "exact", "value": self.value}


@dataclass(frozen=True)
class IntervalCensoredMeasurement:
    """The latent measurement is known only to lie in (lower, upper]."""

    lower: float
    upper: float

    def __post_init__(self) -> None:
        lower = _bound(self.lower, "lower censoring bound")
        upper = _bound(self.upper, "upper censoring bound")
        if not lower < upper:
            raise ContinuousInferenceError("censoring bounds must satisfy lower < upper")
        if lower == -math.inf and upper == math.inf:
            raise ContinuousInferenceError("an all-real interval contains no information")
        object.__setattr__(self, "lower", lower)
        object.__setattr__(self, "upper", upper)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "interval",
            "lower": _bound_to_json(self.lower),
            "upper": _bound_to_json(self.upper),
        }


ContinuousMeasurement = ExactContinuousMeasurement | IntervalCensoredMeasurement


def _archive_synchronized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise ContinuousInferenceError(f"{label} must be finite")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ContinuousInferenceError(f"{label} must be finite") from exc
    if not math.isfinite(number):
        raise ContinuousInferenceError(f"{label} must be finite")
    return number


def _bound(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise ContinuousInferenceError(f"{label} must not be NaN")
    if value == "-inf":
        return -math.inf
    if value in ("+inf", "inf"):
        return math.inf
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ContinuousInferenceError(f"{label} must be numeric") from exc
    if math.isnan(number):
        raise ContinuousInferenceError(f"{label} must not be NaN")
    return number


def _bound_to_json(value: float) -> float | str:
    if value == -math.inf:
        return "-inf"
    if value == math.inf:
        return "+inf"
    return value


def _positive(value: Any, label: str) -> float:
    number = _finite(value, label)
    if number <= 0.0:
        raise ContinuousInferenceError(f"{label} must be positive")
    return number


def _logsumexp(values: Sequence[float]) -> float:
    finite_values = [value for value in values if math.isfinite(value)]
    if not finite_values:
        return -math.inf
    maximum = max(finite_values)
    return maximum + math.log(math.fsum(math.exp(value - maximum) for value in finite_values))


def _normal_log_cdf(value: float) -> float:
    """Stable log(Phi(value)) using erfc and a negative-tail expansion."""
    if value == -math.inf:
        return -math.inf
    if value == math.inf:
        return 0.0
    if value < -8.0:
        inverse_square = 1.0 / (value * value)
        series = (
            1.0 - inverse_square
            + 3.0 * inverse_square**2
            - 15.0 * inverse_square**3
            + 105.0 * inverse_square**4
        )
        if series <= 0.0:
            series = 1.0 - inverse_square
        return (
            -0.5 * value * value
            - math.log(-value)
            - 0.5 * _LOG_TWO_PI
            + math.log(series)
        )
    if value > 8.0:
        tail = 0.5 * math.erfc(value / _SQRT_TWO)
        return math.log1p(-tail)
    return math.log(0.5 * math.erfc(-value / _SQRT_TWO))


def _log_difference_exp(log_larger: float, log_smaller: float) -> float:
    if log_smaller == -math.inf:
        return log_larger
    if not log_larger > log_smaller:
        return -math.inf
    return log_larger + math.log1p(-math.exp(log_smaller - log_larger))


def _normal_log_interval_probability(
    lower: float,
    upper: float,
    mean: float,
    sigma: float,
) -> float:
    lower_z = (lower - mean) / sigma if math.isfinite(lower) else lower
    upper_z = (upper - mean) / sigma if math.isfinite(upper) else upper

    if lower_z == -math.inf:
        return _normal_log_cdf(upper_z)
    if upper_z == math.inf:
        return _normal_log_cdf(-lower_z)
    if upper_z <= 0.0:
        return _log_difference_exp(
            _normal_log_cdf(upper_z),
            _normal_log_cdf(lower_z),
        )
    if lower_z >= 0.0:
        return _log_difference_exp(
            _normal_log_cdf(-lower_z),
            _normal_log_cdf(-upper_z),
        )
    probability = (
        0.5 * math.erfc(-upper_z / _SQRT_TWO)
        - 0.5 * math.erfc(-lower_z / _SQRT_TWO)
    )
    return math.log(probability) if probability > 0.0 else -math.inf


def _measurement_log_likelihood(
    measurement: ContinuousMeasurement,
    mean: float,
    log_sigma: float,
) -> float:
    sigma = math.exp(log_sigma)
    if isinstance(measurement, ExactContinuousMeasurement):
        z = (measurement.value - mean) / sigma
        if not math.isfinite(z) or abs(z) > 1e154:
            return -math.inf
        return -0.5 * _LOG_TWO_PI - log_sigma - 0.5 * z * z
    return _normal_log_interval_probability(
        measurement.lower,
        measurement.upper,
        mean,
        sigma,
    )


@dataclass(frozen=True)
class CorrelatedGaussianParameterBelief:
    """Weighted particles for correlated (Gaussian mean, log standard deviation)."""

    particles: tuple[tuple[float, float], ...]
    weights: tuple[float, ...]

    def __post_init__(self) -> None:
        particles = tuple(tuple(item) for item in self.particles)
        weights = tuple(self.weights)
        if len(particles) < 2 or len(particles) != len(weights):
            raise ContinuousInferenceError("particles and weights must have equal length >= 2")
        cleaned_particles: list[tuple[float, float]] = []
        for index, particle in enumerate(particles):
            if len(particle) != 2:
                raise ContinuousInferenceError(f"particle {index} must contain (mean, log_sigma)")
            mean = _finite(particle[0], f"particle[{index}].mean")
            log_sigma = _finite(particle[1], f"particle[{index}].log_sigma")
            if not _LOG_SIGMA_MIN <= log_sigma <= _LOG_SIGMA_MAX:
                raise ContinuousInferenceError("particle log_sigma is outside the safe numeric range")
            cleaned_particles.append((mean, log_sigma))
        clean_weights: list[float] = []
        for index, weight in enumerate(weights):
            number = _finite(weight, f"weight[{index}]")
            if number < 0.0:
                raise ContinuousInferenceError("particle weights must be non-negative")
            clean_weights.append(number)
        total = math.fsum(clean_weights)
        if not math.isfinite(total) or total <= 0.0:
            raise ContinuousInferenceError("particle weights must have positive total mass")
        normalised = tuple(value / total for value in clean_weights)
        object.__setattr__(self, "particles", tuple(cleaned_particles))
        object.__setattr__(self, "weights", normalised)

    @classmethod
    def from_correlated_normal(
        cls,
        mean_vector: Sequence[float],
        covariance: Sequence[Sequence[float]],
        *,
        particle_count: int = 1024,
        seed: int = 20261208,
    ) -> "CorrelatedGaussianParameterBelief":
        """Sample correlated (mean, log_sigma) parameters from a bivariate normal."""
        if len(mean_vector) != 2:
            raise ContinuousInferenceError("mean_vector must contain [mean, log_sigma]")
        if len(covariance) != 2 or any(len(row) != 2 for row in covariance):
            raise ContinuousInferenceError("covariance must be a 2x2 matrix")
        if isinstance(particle_count, bool) or not isinstance(particle_count, int) or particle_count < 32:
            raise ContinuousInferenceError("particle_count must be an integer >= 32")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ContinuousInferenceError("seed must be an integer")
        mu0 = _finite(mean_vector[0], "mean_vector[0]")
        log_sigma0 = _finite(mean_vector[1], "mean_vector[1]")
        a = _positive(covariance[0][0], "covariance[0][0]")
        b = _finite(covariance[0][1], "covariance[0][1]")
        b_reverse = _finite(covariance[1][0], "covariance[1][0]")
        c = _positive(covariance[1][1], "covariance[1][1]")
        if abs(b - b_reverse) > 1e-12 * max(1.0, abs(b), abs(b_reverse)):
            raise ContinuousInferenceError("covariance must be symmetric")
        conditional_variance = c - b * b / a
        if not math.isfinite(conditional_variance) or conditional_variance <= 0.0:
            raise ContinuousInferenceError("covariance must be positive definite")
        l00 = math.sqrt(a)
        l10 = b / l00
        l11 = math.sqrt(conditional_variance)
        rng = random.Random(seed)
        particles: list[tuple[float, float]] = []
        attempts = 0
        while len(particles) < particle_count:
            attempts += 1
            if attempts > particle_count * 100:
                raise ContinuousInferenceError("could not sample parameters inside numeric bounds")
            z1 = rng.gauss(0.0, 1.0)
            z2 = rng.gauss(0.0, 1.0)
            mean = mu0 + l00 * z1
            log_sigma = log_sigma0 + l10 * z1 + l11 * z2
            if not _LOG_SIGMA_MIN <= log_sigma <= _LOG_SIGMA_MAX:
                continue
            particles.append((mean, log_sigma))
        uniform = 1.0 / particle_count
        return cls(tuple(particles), (uniform,) * particle_count)

    @property
    def particle_count(self) -> int:
        return len(self.particles)

    @property
    def effective_sample_size(self) -> float:
        return 1.0 / math.fsum(weight * weight for weight in self.weights)

    @property
    def mean_vector(self) -> tuple[float, float]:
        return (
            math.fsum(weight * particle[0] for particle, weight in zip(self.particles, self.weights)),
            math.fsum(weight * particle[1] for particle, weight in zip(self.particles, self.weights)),
        )

    @property
    def covariance(self) -> tuple[tuple[float, float], tuple[float, float]]:
        mean = self.mean_vector
        var_mean = math.fsum(
            weight * (particle[0] - mean[0]) ** 2
            for particle, weight in zip(self.particles, self.weights)
        )
        cov = math.fsum(
            weight * (particle[0] - mean[0]) * (particle[1] - mean[1])
            for particle, weight in zip(self.particles, self.weights)
        )
        var_log_sigma = math.fsum(
            weight * (particle[1] - mean[1]) ** 2
            for particle, weight in zip(self.particles, self.weights)
        )
        return ((var_mean, cov), (cov, var_log_sigma))

    @property
    def parameter_correlation(self) -> float:
        covariance = self.covariance
        denominator = math.sqrt(max(0.0, covariance[0][0] * covariance[1][1]))
        return 0.0 if denominator == 0.0 else covariance[0][1] / denominator

    def sample_parameters(self, rng: random.Random) -> tuple[float, float]:
        if not isinstance(rng, random.Random):
            raise TypeError("rng must be random.Random")
        threshold = rng.random()
        cumulative = 0.0
        for particle, weight in zip(self.particles, self.weights):
            cumulative += weight
            if threshold <= cumulative:
                return particle
        return self.particles[-1]

    def log_predictive_likelihood(self, measurement: ContinuousMeasurement) -> float:
        log_terms = [
            (math.log(weight) + _measurement_log_likelihood(measurement, *particle))
            if weight > 0.0 else -math.inf
            for particle, weight in zip(self.particles, self.weights)
        ]
        return _logsumexp(log_terms)

    def predictive_likelihood(self, measurement: ContinuousMeasurement) -> float:
        value = self.log_predictive_likelihood(measurement)
        if value == -math.inf:
            return 0.0
        if value > 709.0:
            return math.inf
        return math.exp(value)

    def condition(
        self,
        measurement: ContinuousMeasurement,
    ) -> "CorrelatedGaussianParameterBelief":
        """Importance-reweight joint parameter particles by an exact/censored datum."""
        logs = [
            (math.log(weight) + _measurement_log_likelihood(measurement, *particle))
            if weight > 0.0 else -math.inf
            for particle, weight in zip(self.particles, self.weights)
        ]
        normalizer = _logsumexp(logs)
        if not math.isfinite(normalizer):
            raise ContinuousInferenceError(
                "measurement has numerically zero predictive likelihood under every particle"
            )
        weights = tuple(
            0.0 if value == -math.inf else math.exp(value - normalizer)
            for value in logs
        )
        return CorrelatedGaussianParameterBelief(self.particles, weights)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": CONTINUOUS_MODEL_ID,
            "particles": [[mean, log_sigma] for mean, log_sigma in self.particles],
            "weights": list(self.weights),
            "effective_sample_size": self.effective_sample_size,
            "mean_vector": list(self.mean_vector),
            "covariance": [list(row) for row in self.covariance],
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "CorrelatedGaussianParameterBelief":
        if not isinstance(value, Mapping) or value.get("model_id") != CONTINUOUS_MODEL_ID:
            raise ContinuousInferenceError("unsupported continuous likelihood model")
        return cls(tuple(tuple(item) for item in value["particles"]), tuple(value["weights"]))


@dataclass(frozen=True)
class ContinuousExperiment:
    experiment_id: str
    description: str
    cost: float
    likelihood_beliefs: Mapping[str, CorrelatedGaussianParameterBelief]
    lower_reporting_limit: float = -math.inf
    upper_reporting_limit: float = math.inf

    def __post_init__(self) -> None:
        if not isinstance(self.experiment_id, str) or not self.experiment_id.strip():
            raise ContinuousInferenceError("experiment_id must be non-empty")
        if not isinstance(self.description, str):
            raise ContinuousInferenceError("description must be a string")
        cost = _positive(self.cost, "cost")
        lower = _bound(self.lower_reporting_limit, "lower reporting limit")
        upper = _bound(self.upper_reporting_limit, "upper reporting limit")
        if not lower < upper:
            raise ContinuousInferenceError("reporting limits must satisfy lower < upper")
        if not isinstance(self.likelihood_beliefs, Mapping) or len(self.likelihood_beliefs) < 2:
            raise ContinuousInferenceError("likelihood_beliefs must contain at least two hypotheses")
        cleaned: dict[str, CorrelatedGaussianParameterBelief] = {}
        for hypothesis_id, belief in self.likelihood_beliefs.items():
            if not isinstance(hypothesis_id, str) or not hypothesis_id.strip():
                raise ContinuousInferenceError("hypothesis IDs must be non-empty")
            if not isinstance(belief, CorrelatedGaussianParameterBelief):
                raise TypeError("likelihoods must be CorrelatedGaussianParameterBelief values")
            cleaned[hypothesis_id] = belief
        object.__setattr__(self, "cost", cost)
        object.__setattr__(self, "lower_reporting_limit", lower)
        object.__setattr__(self, "upper_reporting_limit", upper)
        object.__setattr__(self, "likelihood_beliefs", MappingProxyType(dict(sorted(cleaned.items()))))

    def report(self, latent_value: float) -> ContinuousMeasurement:
        """Apply the instrument's reporting limits to a latent measurement."""
        value = _finite(latent_value, "latent measurement")
        if value < self.lower_reporting_limit:
            return IntervalCensoredMeasurement(-math.inf, self.lower_reporting_limit)
        if value > self.upper_reporting_limit:
            return IntervalCensoredMeasurement(self.upper_reporting_limit, math.inf)
        return ExactContinuousMeasurement(value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "description": self.description,
            "cost": self.cost,
            "lower_reporting_limit": _bound_to_json(self.lower_reporting_limit),
            "upper_reporting_limit": _bound_to_json(self.upper_reporting_limit),
            "likelihood_beliefs": {
                hypothesis_id: belief.to_dict()
                for hypothesis_id, belief in self.likelihood_beliefs.items()
            },
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "ContinuousExperiment":
        if not isinstance(value, Mapping):
            raise ContinuousInferenceError("experiment serialization must be a mapping")
        beliefs = value.get("likelihood_beliefs")
        if not isinstance(beliefs, Mapping) or not beliefs:
            raise ContinuousInferenceError("serialized likelihood_beliefs must be a non-empty mapping")
        return cls(
            experiment_id=value["experiment_id"],
            description=value["description"],
            cost=value["cost"],
            lower_reporting_limit=value["lower_reporting_limit"],
            upper_reporting_limit=value["upper_reporting_limit"],
            likelihood_beliefs={
                hypothesis_id: CorrelatedGaussianParameterBelief.from_dict(belief)
                for hypothesis_id, belief in beliefs.items()
            },
        )


@dataclass(frozen=True)
class ContinuousExperimentScore:
    experiment_id: str
    cost: float
    draws: int
    expected_information_gain_bits: float
    monte_carlo_standard_error_bits: float
    mc_lower_90_eig_bits: float
    information_per_cost: float
    mc_lower_90_information_per_cost: float
    simulated_exact_reports: int
    simulated_censored_reports: int


@dataclass(frozen=True)
class ContinuousPosteriorSnapshot:
    observation_id: str
    experiment_id: str
    measurement: ContinuousMeasurement
    log_evidence: float
    probabilities: Mapping[str, float]
    parameter_state_digest: str
    event_hash: str


def _measurement_from_dict(value: Mapping[str, Any]) -> ContinuousMeasurement:
    if not isinstance(value, Mapping):
        raise ContinuousInferenceError("measurement serialization must be a mapping")
    kind = value.get("kind")
    if kind == "exact":
        return ExactContinuousMeasurement(value.get("value"))
    if kind == "interval":
        return IntervalCensoredMeasurement(value.get("lower"), value.get("upper"))
    raise ContinuousInferenceError(f"unknown measurement kind {kind!r}")


def _entropy_bits(probabilities: Sequence[float]) -> float:
    return -math.fsum(
        probability * math.log2(probability)
        for probability in probabilities
        if probability > 0.0
    )


def _clean_posterior(posterior: Mapping[str, float]) -> dict[str, float]:
    if not isinstance(posterior, Mapping) or len(posterior) < 2:
        raise ContinuousInferenceError("posterior must contain at least two hypotheses")
    cleaned: dict[str, float] = {}
    for hypothesis_id, probability in posterior.items():
        if not isinstance(hypothesis_id, str) or not hypothesis_id.strip():
            raise ContinuousInferenceError("hypothesis IDs must be non-empty strings")
        if isinstance(probability, bool):
            raise ContinuousInferenceError("posterior probabilities must be non-negative")
        value = _finite(probability, f"posterior[{hypothesis_id}]")
        if value < 0.0:
            raise ContinuousInferenceError("posterior probabilities must be non-negative")
        cleaned[hypothesis_id] = value
    total = math.fsum(cleaned.values())
    if not math.isfinite(total) or total <= 0.0:
        raise ContinuousInferenceError("posterior must have positive total mass")
    return {key: value / total for key, value in sorted(cleaned.items())}


def _stable_seed(seed: int, experiment_id: str) -> int:
    digest = hashlib.sha256(
        f"{seed}{chr(0)}{experiment_id}".encode("utf-8")
    ).digest()
    return int.from_bytes(digest[:8], "big")


def _posterior_after_measurement(
    posterior: Mapping[str, float],
    experiment: ContinuousExperiment,
    measurement: ContinuousMeasurement,
) -> tuple[dict[str, float], float, ContinuousExperiment]:
    log_joint: dict[str, float] = {}
    updated_beliefs: dict[str, CorrelatedGaussianParameterBelief] = {}
    for hypothesis_id, belief in experiment.likelihood_beliefs.items():
        prior = posterior[hypothesis_id]
        log_likelihood = belief.log_predictive_likelihood(measurement)
        log_joint[hypothesis_id] = (
            math.log(prior) + log_likelihood if prior > 0.0 else -math.inf
        )
        updated_beliefs[hypothesis_id] = (
            belief.condition(measurement)
            if prior > 0.0 and math.isfinite(log_likelihood)
            else belief
        )
    log_evidence = _logsumexp(tuple(log_joint.values()))
    if not math.isfinite(log_evidence):
        raise ContinuousInferenceError("observation is impossible under every hypothesis")
    updated_posterior = {
        hypothesis_id: math.exp(log_joint[hypothesis_id] - log_evidence)
        if math.isfinite(log_joint[hypothesis_id]) else 0.0
        for hypothesis_id in sorted(log_joint)
    }
    updated_experiment = ContinuousExperiment(
        experiment.experiment_id,
        experiment.description,
        experiment.cost,
        updated_beliefs,
        experiment.lower_reporting_limit,
        experiment.upper_reporting_limit,
    )
    return updated_posterior, log_evidence, updated_experiment


def score_continuous_experiments(
    posterior: Mapping[str, float],
    experiments: Sequence[ContinuousExperiment],
    *,
    draws: int = 4096,
    seed: int = 20261208,
    lower_mc_z: float = 1.645,
) -> list[ContinuousExperimentScore]:
    """Estimate EIG by simulating prior-predictive measurements and posterior updates.

    The reported lower value is a Monte Carlo uncertainty adjustment only. It
    is not a posterior credible bound or a guarantee against likelihood-model
    misspecification.
    """
    prior = _clean_posterior(posterior)
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 100:
        raise ContinuousInferenceError("draws must be an integer >= 100")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ContinuousInferenceError("seed must be an integer")
    z_value = _finite(lower_mc_z, "lower_mc_z")
    if z_value < 0.0 or z_value > 5.0:
        raise ContinuousInferenceError("lower_mc_z must be in [0, 5]")
    if any(not isinstance(item, ContinuousExperiment) for item in experiments):
        raise TypeError("experiments must contain ContinuousExperiment values")
    ordered = sorted(experiments, key=lambda item: item.experiment_id)
    if len({item.experiment_id for item in ordered}) != len(ordered):
        raise ContinuousInferenceError("continuous experiment IDs must be unique")
    prior_entropy = _entropy_bits(tuple(prior.values()))
    reports: list[ContinuousExperimentScore] = []
    for experiment in ordered:
        if not isinstance(experiment, ContinuousExperiment):
            raise TypeError("experiments must contain ContinuousExperiment values")
        if set(experiment.likelihood_beliefs) != set(prior):
            raise ContinuousInferenceError(
                f"experiment {experiment.experiment_id!r} does not cover the posterior hypotheses"
            )
        rng = random.Random(_stable_seed(seed, experiment.experiment_id))
        cumulative_prior = []
        running = 0.0
        for hypothesis_id in sorted(prior):
            running += prior[hypothesis_id]
            cumulative_prior.append((running, hypothesis_id))
        entropies: list[float] = []
        exact_count = 0
        censored_count = 0
        for _ in range(draws):
            u = rng.random()
            generating_hypothesis = cumulative_prior[-1][1]
            for boundary, hypothesis_id in cumulative_prior:
                if u <= boundary:
                    generating_hypothesis = hypothesis_id
                    break
            mean, log_sigma = experiment.likelihood_beliefs[
                generating_hypothesis
            ].sample_parameters(rng)
            latent = rng.gauss(mean, math.exp(log_sigma))
            measurement = experiment.report(latent)
            if isinstance(measurement, ExactContinuousMeasurement):
                exact_count += 1
            else:
                censored_count += 1
            log_joint = {}
            for hypothesis_id, belief in experiment.likelihood_beliefs.items():
                predictive_log_likelihood = belief.log_predictive_likelihood(measurement)
                log_joint[hypothesis_id] = (
                    math.log(prior[hypothesis_id]) + predictive_log_likelihood
                    if prior[hypothesis_id] > 0.0 else -math.inf
                )
            normalizer = _logsumexp(tuple(log_joint.values()))
            if not math.isfinite(normalizer):
                raise ContinuousInferenceError(
                    f"experiment {experiment.experiment_id!r} produced an unsupported observation"
                )
            posterior_after = [
                math.exp(log_joint[key] - normalizer)
                if math.isfinite(log_joint[key]) else 0.0
                for key in sorted(log_joint)
            ]
            entropies.append(_entropy_bits(posterior_after))
        expected_entropy = math.fsum(entropies) / draws
        variance = math.fsum(
            (value - expected_entropy) ** 2 for value in entropies
        ) / max(1, draws - 1)
        standard_error = math.sqrt(max(0.0, variance) / draws)
        eig = max(0.0, prior_entropy - expected_entropy)
        lower_eig = max(0.0, eig - z_value * standard_error)
        reports.append(ContinuousExperimentScore(
            experiment_id=experiment.experiment_id,
            cost=experiment.cost,
            draws=draws,
            expected_information_gain_bits=eig,
            monte_carlo_standard_error_bits=standard_error,
            mc_lower_90_eig_bits=lower_eig,
            information_per_cost=eig / experiment.cost,
            mc_lower_90_information_per_cost=lower_eig / experiment.cost,
            simulated_exact_reports=exact_count,
            simulated_censored_reports=censored_count,
        ))
    reports.sort(key=lambda item: (
        -item.mc_lower_90_information_per_cost,
        -item.information_per_cost,
        item.experiment_id,
    ))
    return reports


class ContinuousInferenceArchive:
    """Persistent joint hypothesis/continuous-parameter posterior with replay.

    Each observation updates P(H) using the hypothesis-specific posterior
    predictive density/mass, and separately updates each H-conditional joint
    (mean, log_sigma) particle posterior. Registration and observation events
    are replayed in the shared append-only ledger. This class deliberately
    does not modify HypothesisArchive's categorical posterior.
    """

    REGISTRATION_EVENT = CONTINUOUS_REGISTRATION_EVENT
    OBSERVATION_EVENT = CONTINUOUS_OBSERVATION_EVENT

    def __init__(
        self,
        prior: Mapping[str, float],
        experiments: Sequence[ContinuousExperiment],
        *,
        ledger: EvidenceLedger | None = None,
    ) -> None:
        self._initial = _clean_posterior(prior)
        experiment_values = tuple(experiments)
        if not experiment_values:
            raise ContinuousInferenceError("at least one continuous experiment is required")
        if any(not isinstance(item, ContinuousExperiment) for item in experiment_values):
            raise TypeError("experiments must contain ContinuousExperiment values")
        ids = [item.experiment_id for item in experiment_values]
        if len(ids) != len(set(ids)):
            raise ContinuousInferenceError("experiment IDs must be unique")
        hypothesis_ids = set(self._initial)
        if any(set(item.likelihood_beliefs) != hypothesis_ids for item in experiment_values):
            raise ContinuousInferenceError("each experiment must model every hypothesis")
        self._initial_experiments = {
            item.experiment_id: item for item in sorted(experiment_values, key=lambda x: x.experiment_id)
        }
        self._posterior = dict(self._initial)
        self._experiments = dict(self._initial_experiments)
        self._latest_observation_hash: str | None = None
        self._observations: dict[str, tuple[str, Any]] = {}
        self._snapshots: dict[str, ContinuousPosteriorSnapshot] = {}
        self._lock = threading.RLock()
        self.ledger = ledger or EvidenceLedger()
        self._restore_or_register()

    @property
    @_archive_synchronized
    def posterior(self) -> Mapping[str, float]:
        return MappingProxyType(dict(self._posterior))

    @property
    @_archive_synchronized
    def experiments(self) -> Mapping[str, ContinuousExperiment]:
        return MappingProxyType(dict(self._experiments))

    @property
    @_archive_synchronized
    def state_digest(self) -> str:
        return self._state_digest()

    def _registration_payload(self) -> dict[str, Any]:
        return {
            "schema_version": CONTINUOUS_SCHEMA_VERSION,
            "model_id": CONTINUOUS_MODEL_ID,
            "initial_posterior": dict(self._initial),
            "experiments": [
                experiment.to_dict()
                for experiment in self._initial_experiments.values()
            ],
        }

    def _state_digest(self) -> str:
        import json
        payload = {
            "posterior": self._posterior,
            "experiments": [
                self._experiments[key].to_dict() for key in sorted(self._experiments)
            ],
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
            .encode("utf-8")
        ).hexdigest()

    def _restore_or_register(self) -> None:
        events = self.ledger.events
        registrations = [item for item in events if item.event_type == self.REGISTRATION_EVENT]
        observation_events = [item for item in events if item.event_type == self.OBSERVATION_EVENT]
        expected = self._registration_payload()
        if not registrations:
            if observation_events:
                raise LedgerIntegrityError(
                    "continuous observations exist without a registration event"
                )
            event = self.ledger.append(
                self.REGISTRATION_EVENT,
                expected,
                event_id="scientia-x:continuous-inference:v1",
            )
            registration_sequence = event.sequence
        else:
            if len(registrations) != 1:
                raise LedgerConflictError("multiple continuous-inference registration events")
            registration = registrations[0]
            if registration.event_id != "scientia-x:continuous-inference:v1":
                raise LedgerIntegrityError("continuous registration event ID is invalid")
            if _canonical(expected) != _canonical(_plain(registration.payload)):
                raise LedgerConflictError("ledger belongs to a different continuous-inference model")
            registration_sequence = registration.sequence
        for event in events:
            if event.event_type == self.OBSERVATION_EVENT and event.sequence < registration_sequence:
                raise LedgerIntegrityError("continuous observation predates model registration")
            if event.event_type != self.OBSERVATION_EVENT or event.sequence <= registration_sequence:
                continue
            self._replay_observation(event)

    def _proposed_update(
        self,
        experiment_id: str,
        measurement: ContinuousMeasurement,
    ) -> tuple[dict[str, float], ContinuousExperiment, float]:
        if experiment_id not in self._experiments:
            raise ContinuousInferenceError(f"unknown experiment {experiment_id!r}")
        posterior, log_evidence, updated_experiment = _posterior_after_measurement(
            self._posterior,
            self._experiments[experiment_id],
            measurement,
        )
        return posterior, updated_experiment, log_evidence

    def _replay_observation(self, event: Any) -> None:
        payload = _plain(event.payload)
        if payload.get("schema_version") != CONTINUOUS_SCHEMA_VERSION:
            raise LedgerIntegrityError("unsupported continuous-observation schema")
        if payload.get("posterior_before_digest") != _digest(self._posterior):
            raise LedgerIntegrityError("continuous posterior prior-state digest does not replay")
        observation_id = payload.get("observation_id")
        if not isinstance(observation_id, str) or not observation_id.strip():
            raise LedgerIntegrityError("continuous observation lacks an observation ID")
        measurement = _measurement_from_dict(payload.get("measurement"))
        experiment_id = payload.get("experiment_id")
        if not isinstance(experiment_id, str) or experiment_id not in self._experiments:
            raise LedgerIntegrityError("continuous observation references an unknown experiment")
        expected_event_id = "scientia-x:continuous-observation:" + hashlib.sha256(
            observation_id.encode("utf-8")
        ).hexdigest()
        if event.event_id != expected_event_id:
            raise LedgerIntegrityError("continuous observation event ID does not match its payload")
        proposed_posterior, updated_experiment, log_evidence = self._proposed_update(
            experiment_id, measurement
        )
        expected_digest = payload.get("state_digest_after")
        self._posterior = proposed_posterior
        self._experiments[experiment_id] = updated_experiment
        actual_digest = self._state_digest()
        if expected_digest != actual_digest:
            raise LedgerIntegrityError(
                f"continuous posterior replay mismatch at event {event.sequence}"
            )
        observation_digest = _digest({
            "experiment_id": experiment_id,
            "measurement": measurement.to_dict(),
        })
        if observation_id in self._observations:
            if self._observations[observation_id][0] != observation_digest:
                raise LedgerIntegrityError("continuous observation ID was reused")
            raise LedgerIntegrityError("duplicate continuous observation event in ledger")
        self._observations[observation_id] = (observation_digest, event)
        self._latest_observation_hash = event.event_hash
        self._snapshots[observation_id] = ContinuousPosteriorSnapshot(
            observation_id,
            experiment_id,
            measurement,
            log_evidence,
            MappingProxyType(dict(self._posterior)),
            actual_digest,
            event.event_hash,
        )
        recorded_log_evidence = payload.get("log_evidence")
        if (
            isinstance(recorded_log_evidence, bool)
            or not isinstance(recorded_log_evidence, (int, float))
            or not math.isclose(float(recorded_log_evidence), log_evidence, rel_tol=1e-10, abs_tol=1e-12)
        ):
            raise LedgerIntegrityError("continuous observation evidence value does not replay")

    @_archive_synchronized
    def observe(
        self,
        experiment_id: str,
        observation: float | ContinuousMeasurement,
        *,
        observation_id: str,
    ) -> ContinuousPosteriorSnapshot:
        if not isinstance(observation_id, str) or not observation_id.strip():
            raise ContinuousInferenceError("observation_id must be non-empty")
        if not isinstance(experiment_id, str) or experiment_id not in self._experiments:
            raise ContinuousInferenceError(f"unknown experiment {experiment_id!r}")
        measurement = (
            observation
            if isinstance(observation, (ExactContinuousMeasurement, IntervalCensoredMeasurement))
            else self._experiments[experiment_id].report(observation)
        )
        observation_digest = _digest({
            "experiment_id": experiment_id,
            "measurement": measurement.to_dict(),
        })
        existing = self._observations.get(observation_id)
        if existing is not None:
            if existing[0] != observation_digest:
                raise DuplicateContinuousObservationError(
                    f"observation_id {observation_id!r} already identifies different data"
                )
            return self._snapshots[observation_id]

        posterior_after, experiment_after, log_evidence = self._proposed_update(
            experiment_id, measurement
        )
        previous_posterior = dict(self._posterior)
        previous_experiments = self._experiments
        self._posterior = posterior_after
        self._experiments = dict(previous_experiments)
        self._experiments[experiment_id] = experiment_after
        state_digest_after = self._state_digest()
        self._posterior = previous_posterior
        self._experiments = previous_experiments
        payload = {
            "schema_version": CONTINUOUS_SCHEMA_VERSION,
            "observation_id": observation_id,
            "experiment_id": experiment_id,
            "measurement": measurement.to_dict(),
            "log_evidence": log_evidence,
            "posterior_before_digest": _digest(self._posterior),
            "state_digest_after": state_digest_after,
        }
        event_id = "scientia-x:continuous-observation:" + hashlib.sha256(
            observation_id.encode("utf-8")
        ).hexdigest()
        event = self.ledger.append(
            self.OBSERVATION_EVENT,
            payload,
            event_id=event_id,
            expected_latest=(self.OBSERVATION_EVENT, self._latest_observation_hash),
        )
        self._posterior = posterior_after
        self._experiments[experiment_id] = experiment_after
        self._observations[observation_id] = (observation_digest, event)
        self._latest_observation_hash = event.event_hash
        snapshot = ContinuousPosteriorSnapshot(
            observation_id,
            experiment_id,
            measurement,
            log_evidence,
            MappingProxyType(dict(posterior_after)),
            state_digest_after,
            event.event_hash,
        )
        self._snapshots[observation_id] = snapshot
        return snapshot


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


def _canonical(value: Any) -> str:
    import json
    try:
        return json.dumps(_plain(value), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ContinuousInferenceError(f"cannot canonicalise continuous state: {exc}") from exc


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def run_continuous_censored_benchmark() -> dict[str, Any]:
    """Run a deterministic continuous/censoring, correlation and replay fixture."""
    from dataclasses import asdict

    prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
    low = CorrelatedGaussianParameterBelief.from_correlated_normal(
        (-0.8, math.log(0.65)),
        ((0.09, 0.028), (0.028, 0.12)),
        particle_count=256,
        seed=20261209,
    )
    high = CorrelatedGaussianParameterBelief.from_correlated_normal(
        (0.8, math.log(0.65)),
        ((0.09, -0.024), (-0.024, 0.12)),
        particle_count=256,
        seed=20261210,
    )
    wide = ContinuousExperiment(
        "wide-range",
        "Continuous instrument without reporting censoring",
        1.0,
        {"H_LOW": low, "H_HIGH": high},
    )
    censored = ContinuousExperiment(
        "detection-limited",
        "Instrument reporting exact values only inside [-0.4, 0.4]",
        0.7,
        {"H_LOW": low, "H_HIGH": high},
        lower_reporting_limit=-0.4,
        upper_reporting_limit=0.4,
    )
    scores = score_continuous_experiments(
        prior, [wide, censored], draws=1024, seed=20261208
    )
    score_rows = [asdict(item) for item in scores]

    ledger = EvidenceLedger()
    archive = ContinuousInferenceArchive(prior, [wide, censored], ledger=ledger)
    exact_snapshot = archive.observe(
        "wide-range", 0.15, observation_id="continuous-exact-001"
    )
    censored_snapshot = archive.observe(
        "detection-limited", 1.2, observation_id="continuous-right-censored-001"
    )
    acceptance = {
        "joint_parameter_correlations_nonzero": (
            abs(low.parameter_correlation) > 0.05
            and abs(high.parameter_correlation) > 0.05
        ),
        "continuous_score_values_finite": all(
            math.isfinite(item.expected_information_gain_bits)
            and math.isfinite(item.monte_carlo_standard_error_bits)
            for item in scores
        ),
        "censored_reports_exercised": any(
            item.simulated_censored_reports > 0 for item in scores
        ),
        "exact_observation_updated_state": (
            exact_snapshot.measurement == ExactContinuousMeasurement(0.15)
            and exact_snapshot.event_hash != ""
        ),
        "right_censored_observation_updated_state": (
            isinstance(censored_snapshot.measurement, IntervalCensoredMeasurement)
            and censored_snapshot.measurement.lower == 0.4
            and censored_snapshot.measurement.upper == math.inf
        ),
        "posterior_remains_normalised": abs(math.fsum(archive.posterior.values()) - 1.0) < 1e-10,
    }
    final_state = {
        "posterior": dict(archive.posterior),
        "state_digest": archive.state_digest,
        "parameter_effective_sample_sizes": {
            experiment_id: {
                hypothesis_id: belief.effective_sample_size
                for hypothesis_id, belief in experiment.likelihood_beliefs.items()
            }
            for experiment_id, experiment in archive.experiments.items()
        },
        "observations": [
            {
                "observation_id": exact_snapshot.observation_id,
                "kind": "exact",
                "log_evidence": exact_snapshot.log_evidence,
            },
            {
                "observation_id": censored_snapshot.observation_id,
                "kind": "right_censored",
                "log_evidence": censored_snapshot.log_evidence,
            },
        ],
    }
    ledger.close()
    return {
        "schema_version": 1,
        "protocol_id": "SCIENTIA-X-CONT-001",
        "question": (
            "Can SCIENTIA-X update continuous Gaussian likelihood parameters "
            "with correlated uncertainty under exact and interval-censored "
            "measurements, score continuous experiments, and preserve the "
            "joint state through an append-only evidence ledger?"
        ),
        "scope": (
            "Synthetic two-hypothesis scalar Gaussian fixture. It validates "
            "the continuous/censored software path and deterministic replay. "
            "It does not establish real-domain calibration or superiority "
            "over other continuous likelihood families."
        ),
        "parameters": {
            "seed": 20261208,
            "particle_count_per_hypothesis_likelihood": 256,
            "predictive_scoring_draws": 1024,
            "initial_hypothesis_prior": prior,
            "parameterisation": ["gaussian_mean", "log_standard_deviation"],
            "censoring_limits": [-0.4, 0.4],
            "particle_update": "importance_reweight_without_rejuvenation",
        },
        "initial_parameter_correlations": {
            "H_LOW": low.parameter_correlation,
            "H_HIGH": high.parameter_correlation,
        },
        "experiment_scores": score_rows,
        "final_state": final_state,
        "acceptance": acceptance,
        "acceptance_passed": all(acceptance.values()),
    }
