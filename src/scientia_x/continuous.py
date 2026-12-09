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
# Observation and rejuvenation events written since the replay repair of
# 9 December 2026 carry the numbers they computed, so that a reader can continue
# from the writer's exact state (docs/scientia-x.md, "Replaying continuous
# inference"): the posterior and the new weights for an observation, the new
# particles for a rejuvenation. Everything else in the state follows exactly
# from the state before and the event itself. Registration events, whose shape
# did not change, and the earlier state events that recorded only a
# fingerprint keep version 1.
CONTINUOUS_SNAPSHOT_SCHEMA_VERSION = 2
# Largest disagreement that replay accepts between a state it recomputes and
# the state an event recorded, as a share of the natural size of each quantity
# (see _belief_replay_difference). Round-off between conforming floating-point
# libraries is near 1e-15, so this leaves three orders of magnitude of room and
# is far below anything that would change a conclusion.
REPLAY_TOLERANCE = 1e-12
# Stored weights that sum to one within this are loaded unchanged.
_NORMALISED_WEIGHT_TOLERANCE = 1e-12
# Probabilities at or below this have underflowed and are compared as zero.
_NEGLIGIBLE_PROBABILITY = 1e-300
CONTINUOUS_REGISTRATION_EVENT = "scientia_x.continuous_inference_registered"
CONTINUOUS_OBSERVATION_EVENT = "scientia_x.continuous_observation_recorded"
CONTINUOUS_REJUVENATION_EVENT = "scientia_x.continuous_particle_rejuvenated"
CONTINUOUS_MODEL_ID = "gaussian-correlated-parameter-particles-v2"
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
    prior_mean_vector: tuple[float, float] | None = None
    prior_covariance: tuple[tuple[float, float], tuple[float, float]] | None = None
    conditioning_history: tuple[ContinuousMeasurement, ...] = ()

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
        prior_mean = self.prior_mean_vector
        prior_covariance = self.prior_covariance
        if (prior_mean is None) != (prior_covariance is None):
            raise ContinuousInferenceError(
                "prior_mean_vector and prior_covariance must be supplied together"
            )
        if prior_mean is not None and prior_covariance is not None:
            if len(prior_mean) != 2 or len(prior_covariance) != 2 or any(
                len(row) != 2 for row in prior_covariance
            ):
                raise ContinuousInferenceError("prior metadata must describe a bivariate Gaussian")
            clean_prior_mean = (
                _finite(prior_mean[0], "prior_mean_vector[0]"),
                _finite(prior_mean[1], "prior_mean_vector[1]"),
            )
            a = _positive(prior_covariance[0][0], "prior_covariance[0][0]")
            b = _finite(prior_covariance[0][1], "prior_covariance[0][1]")
            b_reverse = _finite(prior_covariance[1][0], "prior_covariance[1][0]")
            d = _positive(prior_covariance[1][1], "prior_covariance[1][1]")
            if abs(b - b_reverse) > 1e-12 * max(1.0, abs(b), abs(b_reverse)):
                raise ContinuousInferenceError("prior covariance must be symmetric")
            if d - b * b / a <= 0.0:
                raise ContinuousInferenceError("prior covariance must be positive definite")
            object.__setattr__(self, "prior_mean_vector", clean_prior_mean)
            object.__setattr__(self, "prior_covariance", ((a, b), (b, d)))
        history = tuple(self.conditioning_history)
        if any(not isinstance(item, (ExactContinuousMeasurement, IntervalCensoredMeasurement))
               for item in history):
            raise ContinuousInferenceError("conditioning_history contains an invalid measurement")
        object.__setattr__(self, "conditioning_history", history)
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
        return cls(
            tuple(particles),
            (uniform,) * particle_count,
            (mu0, log_sigma0),
            ((a, b), (b, c)),
            (),
        )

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
            if threshold < cumulative:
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
        return CorrelatedGaussianParameterBelief(
            self.particles,
            weights,
            self.prior_mean_vector,
            self.prior_covariance,
            self.conditioning_history + (measurement,),
        )

    def rejuvenate(
        self,
        *,
        seed: int,
        moves_per_particle: int = 6,
        proposal_scale: float = 0.20,
    ) -> "ParticleRejuvenationResult":
        """Resample and run MH moves targeting prior times every stored likelihood.

        The target is the original correlated bivariate-normal prior, truncated
        to the configured safe log-sigma interval, multiplied by all exact and
        interval-censored likelihood terms in conditioning_history. A symmetric
        Gaussian random-walk proposal therefore preserves that target; this is
        not arbitrary jitter. Rejuvenation is approximate because it starts
        from the current finite particle approximation.
        """
        if self.prior_mean_vector is None or self.prior_covariance is None:
            raise ContinuousInferenceError(
                "rejuvenation requires prior metadata from from_correlated_normal"
            )
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ContinuousInferenceError("seed must be an integer")
        if (
            isinstance(moves_per_particle, bool)
            or not isinstance(moves_per_particle, int)
            or moves_per_particle < 1
        ):
            raise ContinuousInferenceError("moves_per_particle must be a positive integer")
        scale = _positive(proposal_scale, "proposal_scale")
        if scale > 5.0:
            raise ContinuousInferenceError("proposal_scale must be <= 5")

        mu0, log_sigma0 = self.prior_mean_vector
        (a, b), (_, d) = self.prior_covariance
        determinant = a * d - b * b
        if not math.isfinite(determinant) or determinant <= 0.0:
            raise ContinuousInferenceError("stored prior covariance is not positive definite")
        l00 = math.sqrt(a)
        l10 = b / l00
        l11 = math.sqrt(d - l10 * l10)
        if not math.isfinite(l11) or l11 <= 0.0:
            raise ContinuousInferenceError("stored prior covariance is not positive definite")

        def log_target(particle: tuple[float, float]) -> float:
            delta_mean = particle[0] - mu0
            delta_log_sigma = particle[1] - log_sigma0
            quadratic = (
                d * delta_mean * delta_mean
                - 2.0 * b * delta_mean * delta_log_sigma
                + a * delta_log_sigma * delta_log_sigma
            ) / determinant
            if not math.isfinite(quadratic):
                return -math.inf
            log_prior_kernel = -0.5 * quadratic
            likelihood_terms = [
                _measurement_log_likelihood(item, *particle)
                for item in self.conditioning_history
            ]
            if any(value == -math.inf for value in likelihood_terms):
                return -math.inf
            return log_prior_kernel + math.fsum(likelihood_terms)

        # Systematic resampling has O(N) cost and avoids multinomial resampling
        # variance. The while condition skips zero-weight particles even when
        # the initial random offset is exactly zero.
        rng = random.Random(seed)
        count = self.particle_count
        offset = rng.random() / count
        resampled: list[tuple[float, float]] = []
        particle_index = 0
        cumulative = self.weights[0]
        for index in range(count):
            threshold = offset + index / count
            while threshold >= cumulative and particle_index < count - 1:
                particle_index += 1
                cumulative += self.weights[particle_index]
            resampled.append(self.particles[particle_index])

        proposal_l00 = scale * l00
        proposal_l10 = scale * l10
        proposal_l11 = scale * l11
        attempted = 0
        accepted = 0
        moved: list[tuple[float, float]] = []
        for starting_particle in resampled:
            current = starting_particle
            current_target = log_target(current)
            if not math.isfinite(current_target):
                raise ContinuousInferenceError(
                    "resampling selected a particle outside the stored posterior support"
                )
            for _ in range(moves_per_particle):
                attempted += 1
                z1 = rng.gauss(0.0, 1.0)
                z2 = rng.gauss(0.0, 1.0)
                proposal = (
                    current[0] + proposal_l00 * z1,
                    current[1] + proposal_l10 * z1 + proposal_l11 * z2,
                )
                if not _LOG_SIGMA_MIN <= proposal[1] <= _LOG_SIGMA_MAX:
                    continue
                proposed_target = log_target(proposal)
                if not math.isfinite(proposed_target):
                    continue
                log_acceptance = proposed_target - current_target
                if (
                    log_acceptance >= 0.0
                    or math.log(max(rng.random(), 1e-300)) < log_acceptance
                ):
                    current = proposal
                    current_target = proposed_target
                    accepted += 1
            moved.append(current)

        uniform_weight = 1.0 / count
        rejuvenated = CorrelatedGaussianParameterBelief(
            tuple(moved),
            (uniform_weight,) * count,
            self.prior_mean_vector,
            self.prior_covariance,
            self.conditioning_history,
        )
        diagnostics = ParticleRejuvenationDiagnostics(
            particle_count=count,
            moves_per_particle=moves_per_particle,
            attempted_moves=attempted,
            accepted_moves=accepted,
            acceptance_rate=accepted / attempted,
            effective_sample_size_before=self.effective_sample_size,
            effective_sample_size_after=rejuvenated.effective_sample_size,
            unique_particles_before=len(set(self.particles)),
            unique_particles_after=len(set(rejuvenated.particles)),
        )
        return ParticleRejuvenationResult(rejuvenated, diagnostics)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": CONTINUOUS_MODEL_ID,
            "particles": [[mean, log_sigma] for mean, log_sigma in self.particles],
            "weights": list(self.weights),
            "prior_mean_vector": (
                None if self.prior_mean_vector is None else list(self.prior_mean_vector)
            ),
            "prior_covariance": (
                None if self.prior_covariance is None
                else [list(row) for row in self.prior_covariance]
            ),
            "conditioning_history": [
                measurement.to_dict() for measurement in self.conditioning_history
            ],
            "effective_sample_size": self.effective_sample_size,
            "mean_vector": list(self.mean_vector),
            "covariance": [list(row) for row in self.covariance],
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "CorrelatedGaussianParameterBelief":
        """Rebuild a belief from to_dict output without changing its numbers.

        Weights that already sum to one are kept exactly as written. The
        constructor divides weights by their sum, and doing that a second time
        to weights that were already normalised can move some of them by a unit
        in the last place: the sum of normalised weights is often
        1.0000000000000002 rather than 1. A stored state would then differ from
        itself after loading, and its fingerprint would no longer match. Weights
        that do not sum to one are normalised as the constructor does.
        """
        if not isinstance(value, Mapping) or value.get("model_id") != CONTINUOUS_MODEL_ID:
            raise ContinuousInferenceError("unsupported continuous likelihood model")
        history_raw = value.get("conditioning_history", ())
        if not isinstance(history_raw, (tuple, list)):
            raise ContinuousInferenceError("conditioning_history must be a sequence")
        return cls._with_weights_as_given(
            tuple(tuple(item) for item in value["particles"]),
            tuple(value["weights"]),
            None if value.get("prior_mean_vector") is None
            else tuple(value["prior_mean_vector"]),
            None if value.get("prior_covariance") is None
            else tuple(tuple(row) for row in value["prior_covariance"]),
            tuple(_measurement_from_dict(item) for item in history_raw),
        )

    @classmethod
    def _with_weights_as_given(
        cls,
        particles: Sequence[Sequence[float]],
        weights: Sequence[float],
        prior_mean_vector: Sequence[float] | None,
        prior_covariance: Sequence[Sequence[float]] | None,
        conditioning_history: Sequence[ContinuousMeasurement],
        *,
        require_normalised: bool = False,
    ) -> "CorrelatedGaussianParameterBelief":
        """Build a belief whose weights are exactly those given, if they sum to one.

        The constructor validates everything and normalises; the given weights
        are then put back unchanged. Weights that do not sum to one within
        1e-12 stay normalised by the constructor, unless require_normalised
        is set, in which case they are refused.
        """
        belief = cls(particles, weights, prior_mean_vector, prior_covariance, conditioning_history)
        # The constructor has checked that every weight is finite and not negative.
        given = tuple(float(weight) for weight in weights)
        if abs(math.fsum(given) - 1.0) <= _NORMALISED_WEIGHT_TOLERANCE:
            object.__setattr__(belief, "weights", given)
        elif require_normalised:
            raise ContinuousInferenceError("weights do not sum to one")
        return belief


@dataclass(frozen=True)
class ParticleRejuvenationDiagnostics:
    particle_count: int
    moves_per_particle: int
    attempted_moves: int
    accepted_moves: int
    acceptance_rate: float
    effective_sample_size_before: float
    effective_sample_size_after: float
    unique_particles_before: int
    unique_particles_after: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "particle_count": self.particle_count,
            "moves_per_particle": self.moves_per_particle,
            "attempted_moves": self.attempted_moves,
            "accepted_moves": self.accepted_moves,
            "acceptance_rate": self.acceptance_rate,
            "effective_sample_size_before": self.effective_sample_size_before,
            "effective_sample_size_after": self.effective_sample_size_after,
            "unique_particles_before": self.unique_particles_before,
            "unique_particles_after": self.unique_particles_after,
        }


@dataclass(frozen=True)
class ParticleRejuvenationResult:
    belief: CorrelatedGaussianParameterBelief
    diagnostics: ParticleRejuvenationDiagnostics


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


def _continuous_rejuvenation_seed(
    seed: int,
    experiment_id: str,
    hypothesis_id: str,
) -> int:
    digest = hashlib.sha256(
        f"{seed}{chr(0)}{experiment_id}{chr(0)}{hypothesis_id}".encode("utf-8")
    ).digest()
    return int.from_bytes(digest[:8], "big")


def _continuous_rejuvenation_event_id(configuration: Mapping[str, Any]) -> str:
    return "scientia-x:continuous-rejuvenation:" + _digest(configuration)


def _posterior_after_measurement(
    posterior: Mapping[str, float],
    experiment: ContinuousExperiment,
    measurement: ContinuousMeasurement,
) -> tuple[dict[str, float], float, ContinuousExperiment, float]:
    """Update P(H) and the observed experiment's beliefs for one measurement.

    The last value returned is the largest magnitude among the log evidence
    and the log predictive likelihoods of the hypotheses. Round-off in the
    updated probabilities and weights grows with it, so replay scales its
    tolerance by it (ContinuousInferenceArchive._replay_tolerance).
    """
    log_joint: dict[str, float] = {}
    updated_beliefs: dict[str, CorrelatedGaussianParameterBelief] = {}
    log_magnitude = 0.0
    for hypothesis_id, belief in experiment.likelihood_beliefs.items():
        prior = posterior[hypothesis_id]
        log_likelihood = belief.log_predictive_likelihood(measurement)
        if prior > 0.0 and math.isfinite(log_likelihood):
            log_magnitude = max(log_magnitude, abs(log_likelihood))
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
    return (
        updated_posterior,
        log_evidence,
        updated_experiment,
        max(log_magnitude, abs(log_evidence)),
    )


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
        self._latest_ledger_hash: str | None = None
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

    @staticmethod
    def _digest_of(
        posterior: Mapping[str, float],
        experiments: Mapping[str, ContinuousExperiment],
    ) -> str:
        """Fingerprint of one complete archive state.

        The formula is the one every existing ledger was written with: the
        hypothesis posterior and every experiment, in experiment-ID order, as
        canonical JSON at full float precision.
        """
        import json

        payload = {
            "posterior": dict(posterior),
            "experiments": [experiments[key].to_dict() for key in sorted(experiments)],
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
            .encode("utf-8")
        ).hexdigest()

    def _state_digest(self) -> str:
        return self._digest_of(self._posterior, self._experiments)

    @staticmethod
    def _replay_tolerance(log_magnitude: float) -> float:
        """Tolerance for one observation, scaled by the size of its log terms.

        An updated probability or weight is the exponential of a difference of
        log terms. Round-off in that difference is proportional to the size of
        the terms, and the exponential turns it into the same relative error
        in the result. An observation that every hypothesis finds wildly
        improbable has log terms in the thousands and correspondingly more
        round-off; an ordinary one has terms near 1 and the tolerance is close
        to REPLAY_TOLERANCE itself.
        """
        return REPLAY_TOLERANCE * (1.0 + log_magnitude)

    def _restore_or_register(self) -> None:
        events = self.ledger.events
        registrations = [item for item in events if item.event_type == self.REGISTRATION_EVENT]
        state_event_types = {self.OBSERVATION_EVENT, CONTINUOUS_REJUVENATION_EVENT}
        state_events = [item for item in events if item.event_type in state_event_types]
        expected = self._registration_payload()
        if not registrations:
            if state_events:
                raise LedgerIntegrityError(
                    "continuous state events exist without a registration event"
                )
            event = self.ledger.append(
                self.REGISTRATION_EVENT,
                expected,
                event_id="scientia-x:continuous-inference:v2",
            )
            events = self.ledger.events
            registration_sequence = event.sequence
        else:
            if len(registrations) != 1:
                raise LedgerConflictError("multiple continuous-inference registration events")
            registration = registrations[0]
            if registration.event_id != "scientia-x:continuous-inference:v2":
                raise LedgerIntegrityError("continuous registration event ID is invalid")
            self._adopt_registration(_plain(registration.payload), expected)
            registration_sequence = registration.sequence
        for event in events:
            if event.event_type in state_event_types and event.sequence < registration_sequence:
                raise LedgerIntegrityError("continuous state event predates model registration")
            if event.sequence <= registration_sequence:
                continue
            if event.event_type == self.OBSERVATION_EVENT:
                self._replay_observation(event)
            elif event.event_type == CONTINUOUS_REJUVENATION_EVENT:
                self._replay_rejuvenation(event)
        latest_events = self.ledger.events
        self._latest_ledger_hash = (
            None if not latest_events else latest_events[-1].event_hash
        )

    def _adopt_registration(
        self,
        recorded: Mapping[str, Any],
        expected: Mapping[str, Any],
    ) -> None:
        """Check that the caller describes the registered model, then start from the record.

        A caller rebuilds its model in its own process. Particle draws use the
        C library's log, sine and cosine, and an input such as log(0.65) uses
        its log; these can differ from the writer's in the last bit on another
        machine. A registration that agrees with the caller's model within
        REPLAY_TOLERANCE is therefore the same model, and the archive then
        starts from the registered numbers, because those are the ones every
        later event was computed from. A model that differs by more is a
        different model, as before.
        """
        different = LedgerConflictError("ledger belongs to a different continuous-inference model")
        if _canonical(recorded) == _canonical(expected):
            return
        if set(recorded) != set(expected):
            raise LedgerIntegrityError("continuous registration snapshot is malformed")
        if (
            recorded.get("schema_version") != expected["schema_version"]
            or recorded.get("model_id") != expected["model_id"]
        ):
            raise different
        recorded_prior = recorded.get("initial_posterior")
        recorded_experiments = recorded.get("experiments")
        if not isinstance(recorded_prior, Mapping) or not isinstance(recorded_experiments, list):
            raise LedgerIntegrityError("continuous registration snapshot is malformed")
        if set(recorded_prior) != set(self._initial):
            raise different
        restored_prior = _recorded_probabilities(
            recorded_prior,
            hypothesis_ids=set(self._initial),
            label="continuous registration prior",
        )
        restored_experiments: dict[str, ContinuousExperiment] = {}
        for item in recorded_experiments:
            if not isinstance(item, Mapping) or not isinstance(item.get("experiment_id"), str):
                raise LedgerIntegrityError("continuous registration snapshot is malformed")
            if item["experiment_id"] in restored_experiments:
                raise LedgerIntegrityError("duplicate experiment in registration snapshot")
            restored_experiments[item["experiment_id"]] = _recorded_experiment(
                item,
                experiment_id=item["experiment_id"],
                label="continuous registration snapshot of experiment "
                      + repr(item["experiment_id"]),
            )
        if set(restored_experiments) != set(self._initial_experiments):
            raise different
        if _probability_replay_difference(self._initial, restored_prior, REPLAY_TOLERANCE):
            raise different
        for experiment_id, experiment in self._initial_experiments.items():
            if _experiment_replay_difference(
                experiment, restored_experiments[experiment_id], REPLAY_TOLERANCE
            ):
                raise different
        self._initial = restored_prior
        self._initial_experiments = dict(sorted(restored_experiments.items()))
        self._posterior = dict(restored_prior)
        self._experiments = dict(self._initial_experiments)

    def _proposed_update(
        self,
        experiment_id: str,
        measurement: ContinuousMeasurement,
    ) -> tuple[dict[str, float], ContinuousExperiment, float, float]:
        if experiment_id not in self._experiments:
            raise ContinuousInferenceError(f"unknown experiment {experiment_id!r}")
        posterior, log_evidence, updated_experiment, log_magnitude = _posterior_after_measurement(
            self._posterior,
            self._experiments[experiment_id],
            measurement,
        )
        return posterior, updated_experiment, log_evidence, log_magnitude

    def _replay_observation(self, event: Any) -> None:
        """Check one recorded observation against a fresh computation, then adopt the record.

        Two different things are checked, and they are kept apart:

        * The event itself must be exactly what was written. The ledger's hash
          chain establishes that before this method runs, and the fingerprint
          in the event must be the fingerprint of the state rebuilt from the
          numbers the event records.
        * Those numbers must be what the observation produces. This process
          recomputes the update from the state it holds and compares its
          posterior and weights with the recorded ones within
          _replay_tolerance, because another machine's maths library can
          round the last bit differently.

        The archive then continues from the recorded numbers, so the next
        event starts from the state its writer started from. An event records
        the posterior and the weights and nothing else: particles, prior and
        conditioning history follow exactly from the state before and the
        measurement. An event with schema 1 records only a fingerprint, so it
        can be accepted only when the recomputed state has exactly that
        fingerprint.
        """
        payload = _plain(event.payload)
        version = payload.get("schema_version")
        if isinstance(version, bool) or version not in (
            CONTINUOUS_SCHEMA_VERSION, CONTINUOUS_SNAPSHOT_SCHEMA_VERSION
        ):
            raise LedgerIntegrityError("unsupported continuous-observation schema")
        _require_fields(
            payload,
            _OBSERVATION_FIELDS | (
                {"state_after"} if version == CONTINUOUS_SNAPSHOT_SCHEMA_VERSION else set()
            ),
            f"continuous observation at event {event.sequence}",
            version,
        )
        if payload.get("posterior_before_digest") != _digest(self._posterior):
            raise LedgerIntegrityError("continuous posterior prior-state digest does not replay")
        observation_id = payload.get("observation_id")
        if not isinstance(observation_id, str) or not observation_id.strip():
            raise LedgerIntegrityError("continuous observation lacks an observation ID")
        try:
            measurement = _measurement_from_dict(payload.get("measurement"))
        except ContinuousInferenceError as exc:
            raise LedgerIntegrityError(
                f"continuous observation measurement is invalid: {exc}"
            ) from exc
        experiment_id = payload.get("experiment_id")
        if not isinstance(experiment_id, str) or experiment_id not in self._experiments:
            raise LedgerIntegrityError("continuous observation references an unknown experiment")
        expected_event_id = "scientia-x:continuous-observation:" + hashlib.sha256(
            observation_id.encode("utf-8")
        ).hexdigest()
        if event.event_id != expected_event_id:
            raise LedgerIntegrityError("continuous observation event ID does not match its payload")
        observation_digest = _digest({
            "experiment_id": experiment_id,
            "measurement": measurement.to_dict(),
        })
        if observation_id in self._observations:
            if self._observations[observation_id][0] != observation_digest:
                raise LedgerIntegrityError("continuous observation ID was reused")
            raise LedgerIntegrityError("duplicate continuous observation event in ledger")

        try:
            posterior, experiment, log_evidence, log_magnitude = self._proposed_update(
                experiment_id, measurement
            )
        except ContinuousInferenceError as exc:
            raise LedgerIntegrityError(
                f"continuous observation at event {event.sequence} cannot be recomputed: {exc}"
            ) from exc
        recorded_log_evidence = payload.get("log_evidence")
        if (
            isinstance(recorded_log_evidence, bool)
            or not isinstance(recorded_log_evidence, (int, float))
            or not math.isclose(float(recorded_log_evidence), log_evidence, rel_tol=1e-10, abs_tol=1e-12)
        ):
            raise LedgerIntegrityError("continuous observation evidence value does not replay")

        expected_digest = payload.get("state_digest_after")
        experiments_after = dict(self._experiments)
        if version == CONTINUOUS_SNAPSHOT_SCHEMA_VERSION:
            recorded_state = _state_record(
                payload["state_after"],
                {"posterior", "weights"},
                f"continuous observation state record at event {event.sequence}",
            )
            recorded_posterior = _recorded_probabilities(
                recorded_state["posterior"],
                hypothesis_ids=set(self._posterior),
                label=f"continuous observation posterior record at event {event.sequence}",
            )
            # Particles, prior and conditioning history follow exactly from the
            # state before and the measurement; only the weights were computed.
            recorded_experiment = _experiment_with_recorded_weights(
                experiment,
                recorded_state["weights"],
                label=f"continuous observation weight record at event {event.sequence}",
            )
            tolerance = self._replay_tolerance(log_magnitude)
            difference = (
                _probability_replay_difference(posterior, recorded_posterior, tolerance)
                or _experiment_replay_difference(experiment, recorded_experiment, tolerance)
            )
            if difference is not None:
                raise LedgerIntegrityError(
                    f"continuous posterior replay mismatch at event {event.sequence}: "
                    f"the recorded state is not what the observation produces ({difference})"
                )
            # Continue from the writer's numbers, not from this process's round-off.
            posterior, experiment = recorded_posterior, recorded_experiment
            experiments_after[experiment_id] = experiment
            if expected_digest != self._digest_of(posterior, experiments_after):
                raise LedgerIntegrityError(
                    f"continuous posterior replay mismatch at event {event.sequence}: "
                    "the recorded fingerprint does not belong to the recorded state"
                )
        else:
            experiments_after[experiment_id] = experiment
            if expected_digest != self._digest_of(posterior, experiments_after):
                raise LedgerIntegrityError(
                    f"continuous posterior replay mismatch at event {event.sequence}: "
                    + _FINGERPRINT_ONLY_MISMATCH
                )

        self._posterior = posterior
        self._experiments = experiments_after
        self._observations[observation_id] = (observation_digest, event)
        self._snapshots[observation_id] = ContinuousPosteriorSnapshot(
            observation_id,
            experiment_id,
            measurement,
            float(recorded_log_evidence),
            MappingProxyType(dict(posterior)),
            expected_digest,
            event.event_hash,
        )

    def _replay_rejuvenation(self, event: Any) -> None:
        """Check one recorded rejuvenation by running it again, then adopt the record.

        The rejuvenation is rerun from the recorded seed and settings and
        compared with the recorded particles, for the reasons given in
        _replay_observation. Resampling is exact given the state held here.
        The moves add Gaussian draws, which can differ in the last bit on
        another machine, so particles are compared within REPLAY_TOLERANCE
        times (1 + moves per particle). A move is accepted or refused by a
        comparison, and round-off could in principle tip one: the chance is of
        the order of 1e-12 per rejuvenation, the two processes would then
        disagree about a whole particle, and replay refuses the event rather
        than guess which is right.
        """
        payload = _plain(event.payload)
        version = payload.get("schema_version")
        if isinstance(version, bool) or version not in (
            CONTINUOUS_SCHEMA_VERSION, CONTINUOUS_SNAPSHOT_SCHEMA_VERSION
        ):
            raise LedgerIntegrityError("unsupported continuous-rejuvenation schema")
        _require_fields(
            payload,
            _REJUVENATION_FIELDS | (
                {"state_after"} if version == CONTINUOUS_SNAPSHOT_SCHEMA_VERSION else set()
            ),
            f"continuous rejuvenation at event {event.sequence}",
            version,
        )
        configuration = payload.get("configuration")
        if not isinstance(configuration, Mapping):
            raise LedgerIntegrityError("continuous rejuvenation lacks its configuration")
        clean_configuration = _plain(configuration)
        experiment_id = clean_configuration.get("experiment_id")
        seed = clean_configuration.get("seed")
        moves_per_particle = clean_configuration.get("moves_per_particle")
        proposal_scale = clean_configuration.get("proposal_scale")
        if not isinstance(experiment_id, str) or experiment_id not in self._experiments:
            raise LedgerIntegrityError("continuous rejuvenation references an unknown experiment")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise LedgerIntegrityError("continuous rejuvenation seed is invalid")
        if (
            isinstance(moves_per_particle, bool)
            or not isinstance(moves_per_particle, int)
            or moves_per_particle < 1
        ):
            raise LedgerIntegrityError("continuous rejuvenation move count is invalid")
        try:
            proposal_scale = _positive(proposal_scale, "proposal_scale")
        except ContinuousInferenceError as exc:
            raise LedgerIntegrityError(f"continuous rejuvenation scale is invalid: {exc}") from exc
        if proposal_scale > 5.0:
            raise LedgerIntegrityError("continuous rejuvenation scale is outside the safe range")
        expected_event_id = _continuous_rejuvenation_event_id(clean_configuration)
        if event.event_id != expected_event_id:
            raise LedgerIntegrityError("continuous rejuvenation event ID does not match configuration")
        if clean_configuration.get("state_digest_before") != self._state_digest():
            raise LedgerIntegrityError("continuous rejuvenation prior-state digest does not replay")

        current = self._experiments[experiment_id]
        updated_beliefs: dict[str, CorrelatedGaussianParameterBelief] = {}
        diagnostics: dict[str, dict[str, Any]] = {}
        try:
            for hypothesis_id, belief in current.likelihood_beliefs.items():
                result = belief.rejuvenate(
                    seed=_continuous_rejuvenation_seed(seed, experiment_id, hypothesis_id),
                    moves_per_particle=moves_per_particle,
                    proposal_scale=proposal_scale,
                )
                updated_beliefs[hypothesis_id] = result.belief
                diagnostics[hypothesis_id] = result.diagnostics.to_dict()
        except ContinuousInferenceError as exc:
            raise LedgerIntegrityError(f"continuous rejuvenation replay failed: {exc}") from exc
        updated_experiment = ContinuousExperiment(
            current.experiment_id,
            current.description,
            current.cost,
            updated_beliefs,
            current.lower_reporting_limit,
            current.upper_reporting_limit,
        )

        recorded_diagnostics = payload.get("diagnostics")
        expected_digest = payload.get("state_digest_after")
        experiments_after = dict(self._experiments)
        if version == CONTINUOUS_SNAPSHOT_SCHEMA_VERSION:
            recorded_state = _state_record(
                payload["state_after"],
                {"particles"},
                f"continuous rejuvenation state record at event {event.sequence}",
            )
            # Weights after a rejuvenation are uniform and the prior and history
            # do not change; only the particles were computed.
            recorded_experiment = _experiment_with_recorded_particles(
                updated_experiment,
                recorded_state["particles"],
                label=f"continuous rejuvenation particle record at event {event.sequence}",
            )
            tolerance = REPLAY_TOLERANCE * (1.0 + moves_per_particle)
            difference = (
                None if _numerically_equivalent(diagnostics, recorded_diagnostics)
                else "the diagnostics differ"
            ) or _experiment_replay_difference(updated_experiment, recorded_experiment, tolerance)
            if difference is not None:
                raise LedgerIntegrityError(
                    f"continuous rejuvenation state mismatch at ledger event {event.sequence}: "
                    "the recorded state is not what the recorded seed and settings produce "
                    f"({difference})"
                )
            experiments_after[experiment_id] = recorded_experiment
            if expected_digest != self._digest_of(self._posterior, experiments_after):
                raise LedgerIntegrityError(
                    f"continuous rejuvenation state mismatch at ledger event {event.sequence}: "
                    "the recorded fingerprint does not belong to the recorded state"
                )
        else:
            if _canonical(diagnostics) != _canonical(recorded_diagnostics):
                raise LedgerIntegrityError("continuous rejuvenation diagnostics do not replay")
            experiments_after[experiment_id] = updated_experiment
            if expected_digest != self._digest_of(self._posterior, experiments_after):
                raise LedgerIntegrityError(
                    f"continuous rejuvenation state mismatch at ledger event {event.sequence}: "
                    + _FINGERPRINT_ONLY_MISMATCH
                )
        self._experiments = experiments_after

    @staticmethod
    def _weights_record(experiment: ContinuousExperiment) -> dict[str, list[float]]:
        """The weights of an experiment for an observation event, checked before writing.

        An event cannot be removed from the ledger once written. A record from
        which a reader could not rebuild this experiment exactly must
        therefore be refused here.
        """
        record = {
            hypothesis_id: list(belief.weights)
            for hypothesis_id, belief in sorted(experiment.likelihood_beliefs.items())
        }
        try:
            rebuilt = _experiment_with_recorded_weights(
                experiment, _plain(record), label="the weights about to be recorded"
            )
        except LedgerIntegrityError as exc:
            raise ContinuousInferenceError(
                f"refusing to record a state that would not replay: {exc}"
            ) from exc
        if rebuilt != experiment:
            raise ContinuousInferenceError(
                "refusing to record a state that would not replay: "
                "the experiment is not rebuilt equal to itself from its weights"
            )
        return record

    @staticmethod
    def _particles_record(experiment: ContinuousExperiment) -> dict[str, list[list[float]]]:
        """The particles of an experiment for a rejuvenation event, checked before writing."""
        record = {
            hypothesis_id: [[mean, log_sigma] for mean, log_sigma in belief.particles]
            for hypothesis_id, belief in sorted(experiment.likelihood_beliefs.items())
        }
        try:
            rebuilt = _experiment_with_recorded_particles(
                experiment, _plain(record), label="the particles about to be recorded"
            )
        except LedgerIntegrityError as exc:
            raise ContinuousInferenceError(
                f"refusing to record a state that would not replay: {exc}"
            ) from exc
        if rebuilt != experiment:
            raise ContinuousInferenceError(
                "refusing to record a state that would not replay: "
                "the experiment is not rebuilt equal to itself from its particles"
            )
        return record

    @_archive_synchronized
    def rejuvenate_experiment(
        self,
        experiment_id: str,
        *,
        seed: int,
        moves_per_particle: int = 6,
        proposal_scale: float = 0.20,
    ) -> Mapping[str, ParticleRejuvenationDiagnostics]:
        """Resample-move every hypothesis likelihood for one experiment and persist it."""
        if not isinstance(experiment_id, str) or experiment_id not in self._experiments:
            raise ContinuousInferenceError(f"unknown experiment {experiment_id!r}")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ContinuousInferenceError("seed must be an integer")
        if (
            isinstance(moves_per_particle, bool)
            or not isinstance(moves_per_particle, int)
            or moves_per_particle < 1
        ):
            raise ContinuousInferenceError("moves_per_particle must be a positive integer")
        scale = _positive(proposal_scale, "proposal_scale")
        if scale > 5.0:
            raise ContinuousInferenceError("proposal_scale must be <= 5")

        state_digest_before = self._state_digest()
        current = self._experiments[experiment_id]
        updated_beliefs: dict[str, CorrelatedGaussianParameterBelief] = {}
        diagnostics: dict[str, ParticleRejuvenationDiagnostics] = {}
        for hypothesis_id, belief in current.likelihood_beliefs.items():
            result = belief.rejuvenate(
                seed=_continuous_rejuvenation_seed(seed, experiment_id, hypothesis_id),
                moves_per_particle=moves_per_particle,
                proposal_scale=scale,
            )
            updated_beliefs[hypothesis_id] = result.belief
            diagnostics[hypothesis_id] = result.diagnostics

        updated_experiment = ContinuousExperiment(
            current.experiment_id,
            current.description,
            current.cost,
            updated_beliefs,
            current.lower_reporting_limit,
            current.upper_reporting_limit,
        )
        experiments_after = dict(self._experiments)
        experiments_after[experiment_id] = updated_experiment
        configuration = {
            "experiment_id": experiment_id,
            "seed": seed,
            "moves_per_particle": moves_per_particle,
            "proposal_scale": scale,
            "state_digest_before": state_digest_before,
        }
        payload = {
            "schema_version": CONTINUOUS_SNAPSHOT_SCHEMA_VERSION,
            "configuration": configuration,
            "diagnostics": {
                key: value.to_dict() for key, value in sorted(diagnostics.items())
            },
            "state_digest_after": self._digest_of(self._posterior, experiments_after),
            "state_after": {"particles": self._particles_record(updated_experiment)},
        }
        event = self.ledger.append(
            CONTINUOUS_REJUVENATION_EVENT,
            payload,
            event_id=_continuous_rejuvenation_event_id(configuration),
            expected_latest=("*", self._latest_ledger_hash),
        )
        self._experiments = experiments_after
        self._latest_ledger_hash = event.event_hash
        return MappingProxyType(dict(diagnostics))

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

        posterior_after, experiment_after, log_evidence, _ = self._proposed_update(
            experiment_id, measurement
        )
        experiments_after = dict(self._experiments)
        experiments_after[experiment_id] = experiment_after
        state_digest_after = self._digest_of(posterior_after, experiments_after)
        payload = {
            "schema_version": CONTINUOUS_SNAPSHOT_SCHEMA_VERSION,
            "observation_id": observation_id,
            "experiment_id": experiment_id,
            "measurement": measurement.to_dict(),
            "log_evidence": log_evidence,
            "posterior_before_digest": _digest(self._posterior),
            "state_digest_after": state_digest_after,
            # Only the numbers this observation computed are recorded; the
            # fingerprint above still covers the whole state.
            "state_after": {
                "posterior": dict(posterior_after),
                "weights": self._weights_record(experiment_after),
            },
        }
        event_id = "scientia-x:continuous-observation:" + hashlib.sha256(
            observation_id.encode("utf-8")
        ).hexdigest()
        event = self.ledger.append(
            self.OBSERVATION_EVENT,
            payload,
            event_id=event_id,
            expected_latest=("*", self._latest_ledger_hash),
        )
        self._posterior = posterior_after
        self._experiments = experiments_after
        self._observations[observation_id] = (observation_digest, event)
        self._latest_ledger_hash = event.event_hash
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


_OBSERVATION_FIELDS = frozenset({
    "schema_version", "observation_id", "experiment_id", "measurement",
    "log_evidence", "posterior_before_digest", "state_digest_after",
})
_REJUVENATION_FIELDS = frozenset({
    "schema_version", "configuration", "diagnostics", "state_digest_after",
})
_FINGERPRINT_ONLY_MISMATCH = (
    "this event has schema 1, which records only a fingerprint of the state, and the "
    "state recomputed here has a different fingerprint. Schema 1 events replay only "
    "where floating-point results equal the writer's bit for bit; the writer's state "
    "cannot be recovered from the event, so either its contents were changed or it "
    "was written with a maths library that rounds differently from this one"
)


def _require_fields(
    payload: Mapping[str, Any],
    expected: frozenset[str] | set[str],
    label: str,
    version: int,
) -> None:
    """Refuse an event whose fields are not exactly those of its schema version."""
    present = set(payload)
    if present != set(expected):
        raise LedgerIntegrityError(
            f"{label} does not have the fields of schema {version}: "
            f"unexpected {sorted(present - set(expected))}, "
            f"missing {sorted(set(expected) - present)}"
        )


def _state_record(value: Any, expected: set[str], label: str) -> Mapping[str, Any]:
    """Return the state record of a schema-2 event after checking that it holds exactly `expected`.

    Commits 98c3659 to 2a8c953, which were never merged, wrote the whole
    experiment into this record. Such an event is named for what it is rather
    than reported as damaged.
    """
    if isinstance(value, Mapping) and "experiment" in value:
        raise LedgerIntegrityError(
            f"{label} holds a whole experiment. Only the unmerged commits 98c3659 to 2a8c953 "
            "wrote that form under schema 2, and it is not supported: a schema 2 event records "
            "the weights after an observation and the particles after a rejuvenation"
        )
    if not isinstance(value, Mapping) or set(value) != expected:
        raise LedgerIntegrityError(f"{label} is malformed")
    return value


def _recorded_probabilities(
    value: Any,
    *,
    hypothesis_ids: set[str],
    label: str,
) -> dict[str, float]:
    """Load recorded hypothesis probabilities exactly as written, after checking them."""
    if not isinstance(value, Mapping) or set(value) != hypothesis_ids:
        raise LedgerIntegrityError(f"{label} is malformed")
    restored: dict[str, float] = {}
    for hypothesis_id in sorted(value):
        number = value[hypothesis_id]
        if (
            isinstance(number, bool)
            or not isinstance(number, (int, float))
            or not math.isfinite(number)
            or number < 0.0
        ):
            raise LedgerIntegrityError(f"{label} is not a probability distribution")
        restored[hypothesis_id] = float(number)
    if not math.isclose(math.fsum(restored.values()), 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise LedgerIntegrityError(f"{label} is not a probability distribution")
    return restored


def _recorded_experiment(
    value: Any,
    *,
    experiment_id: str,
    label: str,
) -> ContinuousExperiment:
    """Load an experiment from a registration event and insist that it is in canonical form.

    Canonical form means that writing the loaded experiment out again gives
    the recorded text exactly. That holds for every registration this module
    writes. It fails for one whose summary fields (effective sample size, mean
    vector, covariance) do not follow from its particles and weights, or whose
    weights are not normalised.
    """
    if not isinstance(value, Mapping):
        raise LedgerIntegrityError(f"{label} is malformed")
    try:
        restored = ContinuousExperiment.from_dict(value)
    except (ContinuousInferenceError, KeyError, TypeError, ValueError) as exc:
        raise LedgerIntegrityError(f"{label} is invalid: {exc}") from exc
    if restored.experiment_id != experiment_id:
        raise LedgerIntegrityError(f"{label} describes a different experiment")
    if _canonical(restored.to_dict()) != _canonical(value):
        raise LedgerIntegrityError(f"{label} is not in canonical form")
    return restored


def _experiment_with_recorded_weights(
    experiment: ContinuousExperiment,
    recorded: Any,
    *,
    label: str,
) -> ContinuousExperiment:
    """The experiment with every belief's weights replaced by recorded ones, exactly as recorded."""
    beliefs = experiment.likelihood_beliefs
    if not isinstance(recorded, Mapping) or set(recorded) != set(beliefs):
        raise LedgerIntegrityError(f"{label} is malformed")
    rebuilt: dict[str, CorrelatedGaussianParameterBelief] = {}
    for hypothesis_id, belief in beliefs.items():
        weights = recorded[hypothesis_id]
        if not isinstance(weights, (list, tuple)) or len(weights) != belief.particle_count or any(
            isinstance(weight, bool) or not isinstance(weight, (int, float)) for weight in weights
        ):
            raise LedgerIntegrityError(f"{label} is malformed")
        try:
            rebuilt[hypothesis_id] = CorrelatedGaussianParameterBelief._with_weights_as_given(
                belief.particles,
                weights,
                belief.prior_mean_vector,
                belief.prior_covariance,
                belief.conditioning_history,
                require_normalised=True,
            )
        except ContinuousInferenceError as exc:
            raise LedgerIntegrityError(f"{label} is invalid: {exc}") from exc
    return ContinuousExperiment(
        experiment.experiment_id,
        experiment.description,
        experiment.cost,
        rebuilt,
        experiment.lower_reporting_limit,
        experiment.upper_reporting_limit,
    )


def _experiment_with_recorded_particles(
    experiment: ContinuousExperiment,
    recorded: Any,
    *,
    label: str,
) -> ContinuousExperiment:
    """The experiment with every belief's particles replaced by recorded ones; weights are kept exactly."""
    beliefs = experiment.likelihood_beliefs
    if not isinstance(recorded, Mapping) or set(recorded) != set(beliefs):
        raise LedgerIntegrityError(f"{label} is malformed")
    rebuilt: dict[str, CorrelatedGaussianParameterBelief] = {}
    for hypothesis_id, belief in beliefs.items():
        particles = recorded[hypothesis_id]
        if not isinstance(particles, (list, tuple)) or len(particles) != belief.particle_count or any(
            not isinstance(particle, (list, tuple))
            or len(particle) != 2
            or any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in particle)
            for particle in particles
        ):
            raise LedgerIntegrityError(f"{label} is malformed")
        try:
            rebuilt[hypothesis_id] = CorrelatedGaussianParameterBelief._with_weights_as_given(
                tuple(tuple(particle) for particle in particles),
                belief.weights,
                belief.prior_mean_vector,
                belief.prior_covariance,
                belief.conditioning_history,
                require_normalised=True,
            )
        except ContinuousInferenceError as exc:
            raise LedgerIntegrityError(f"{label} is invalid: {exc}") from exc
    return ContinuousExperiment(
        experiment.experiment_id,
        experiment.description,
        experiment.cost,
        rebuilt,
        experiment.lower_reporting_limit,
        experiment.upper_reporting_limit,
    )


def _relative_gap(computed: float, recorded: float) -> float:
    """|computed - recorded| as a share of the larger magnitude; 0 when they are equal."""
    if computed == recorded:
        return 0.0
    size = max(abs(computed), abs(recorded))
    if not math.isfinite(size) or size == 0.0:
        return math.inf
    return abs(computed - recorded) / size


def _vector_gap(
    computed: Sequence[float],
    recorded: Sequence[float],
    *,
    floor: float = 0.0,
) -> float:
    """Largest elementwise difference as a share of the largest magnitude present.

    Comparing against the largest magnitude, and not element by element, keeps
    an entry that happens to lie near zero from failing over a difference that
    is round-off at the size of its neighbours.
    """
    if len(computed) != len(recorded):
        return math.inf
    scale = floor
    worst = 0.0
    for left, right in zip(computed, recorded):
        scale = max(scale, abs(left), abs(right))
        worst = max(worst, abs(left - right))
    if worst == 0.0:
        return 0.0
    return worst / scale if scale > 0.0 else math.inf


def _total_variation(computed: Sequence[float], recorded: Sequence[float]) -> float:
    """Largest difference in the probability the two weight vectors give any set of particles."""
    if len(computed) != len(recorded):
        return math.inf
    return 0.5 * math.fsum(abs(left - right) for left, right in zip(computed, recorded))


def _probability_replay_difference(
    computed: Mapping[str, float],
    recorded: Mapping[str, float],
    tolerance: float,
) -> str | None:
    """Say how recomputed hypothesis probabilities differ from recorded ones, or None."""
    if set(computed) != set(recorded):
        return "the hypotheses differ"
    for hypothesis_id in sorted(computed):
        left, right = computed[hypothesis_id], recorded[hypothesis_id]
        if max(left, right) <= _NEGLIGIBLE_PROBABILITY:
            continue
        gap = _relative_gap(left, right)
        if not gap <= tolerance:
            return (
                f"the probability of {hypothesis_id!r} differs by {gap:.3g} of its size, "
                f"limit {tolerance:.3g}"
            )
    return None


def _belief_replay_difference(
    computed: CorrelatedGaussianParameterBelief,
    recorded: CorrelatedGaussianParameterBelief,
    tolerance: float,
) -> str | None:
    """Say how a recomputed belief differs from a recorded one, or None if it does not.

    * Particle means: largest difference as a share of the largest mean, so
      the rule does not depend on the unit of measurement.
    * Particle log standard deviations: largest difference as a share of
      max(1, largest magnitude). A difference d in a logarithm is a relative
      change of about d in the standard deviation itself.
    * Weights: total variation distance, the largest change in the probability
      of any set of particles.
    * Prior mean and covariance: element by element as a share of the larger
      magnitude. They are inputs that every update copies unchanged.
    * Conditioning history: equal exactly. It holds the measurements.

    Summary numbers (effective sample size, mean vector, covariance) follow
    exactly from particles and weights and are not compared separately.
    """
    if computed.particle_count != recorded.particle_count:
        return "the particle counts differ"
    if computed.conditioning_history != recorded.conditioning_history:
        return "the conditioning histories differ"
    if (computed.prior_mean_vector is None) != (recorded.prior_mean_vector is None):
        return "one has prior metadata and the other has none"
    if computed.prior_mean_vector is not None:
        left = list(computed.prior_mean_vector) + [
            item for row in computed.prior_covariance for item in row
        ]
        right = list(recorded.prior_mean_vector) + [
            item for row in recorded.prior_covariance for item in row
        ]
        gap = max(_relative_gap(a, b) for a, b in zip(left, right))
        if not gap <= tolerance:
            return f"the prior metadata differs by {gap:.3g} of its size, limit {tolerance:.3g}"
    gap = _vector_gap(
        [particle[0] for particle in computed.particles],
        [particle[0] for particle in recorded.particles],
    )
    if not gap <= tolerance:
        return (
            f"the particle means differ by {gap:.3g} of the largest mean, "
            f"limit {tolerance:.3g}"
        )
    gap = _vector_gap(
        [particle[1] for particle in computed.particles],
        [particle[1] for particle in recorded.particles],
        floor=1.0,
    )
    if not gap <= tolerance:
        return (
            f"the particle log standard deviations differ by {gap:.3g}, "
            f"limit {tolerance:.3g}"
        )
    gap = _total_variation(computed.weights, recorded.weights)
    if not gap <= tolerance:
        return (
            f"the particle weights differ by a total variation distance of {gap:.3g}, "
            f"limit {tolerance:.3g}"
        )
    return None


def _experiment_replay_difference(
    computed: ContinuousExperiment,
    recorded: ContinuousExperiment,
    tolerance: float,
) -> str | None:
    """Say how a recomputed experiment differs from a recorded one, or None if it does not."""
    if computed.experiment_id != recorded.experiment_id:
        return "the experiment IDs differ"
    if computed.description != recorded.description:
        return "the experiment descriptions differ"
    for label, left, right in (
        ("cost", computed.cost, recorded.cost),
        ("lower reporting limit", computed.lower_reporting_limit, recorded.lower_reporting_limit),
        ("upper reporting limit", computed.upper_reporting_limit, recorded.upper_reporting_limit),
    ):
        gap = _relative_gap(left, right)
        if not gap <= tolerance:
            return f"the {label} differs by {gap:.3g} of its size, limit {tolerance:.3g}"
    if set(computed.likelihood_beliefs) != set(recorded.likelihood_beliefs):
        return "the hypotheses differ"
    for hypothesis_id in sorted(computed.likelihood_beliefs):
        reason = _belief_replay_difference(
            computed.likelihood_beliefs[hypothesis_id],
            recorded.likelihood_beliefs[hypothesis_id],
            tolerance,
        )
        if reason is not None:
            return f"under {hypothesis_id!r}, {reason}"
    return None


def _numerically_equivalent(left: Any, right: Any) -> bool:
    """Compare rejuvenation diagnostics: counts exactly, ratios within REPLAY_TOLERANCE."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, int) and isinstance(right, int):
        return left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(float(left), float(right), rel_tol=REPLAY_TOLERANCE, abs_tol=1e-14)
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        return (
            set(left) == set(right)
            and all(_numerically_equivalent(left[key], right[key]) for key in left)
        )
    if isinstance(left, (tuple, list)) and isinstance(right, (tuple, list)):
        return (
            len(left) == len(right)
            and all(_numerically_equivalent(a, b) for a, b in zip(left, right))
        )
    return left == right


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


def run_particle_rejuvenation_benchmark() -> dict[str, Any]:
    """Exercise exact-target resample-move on a fixed mixed-observation sequence."""
    initial = CorrelatedGaussianParameterBelief.from_correlated_normal(
        (-0.8, math.log(0.65)),
        ((0.09, 0.028), (0.028, 0.12)),
        particle_count=512,
        seed=20261209,
    )
    conditioned = initial
    exact_values = (0.25, 0.35, 0.30, 0.45, 0.40, 0.20)
    for value in exact_values:
        conditioned = conditioned.condition(ExactContinuousMeasurement(value))
    conditioned = conditioned.condition(
        IntervalCensoredMeasurement(-math.inf, 0.5)
    )
    first = conditioned.rejuvenate(
        seed=9123, moves_per_particle=8, proposal_scale=0.12
    )
    repeated = conditioned.rejuvenate(
        seed=9123, moves_per_particle=8, proposal_scale=0.12
    )
    serialized = first.belief.to_dict()
    round_trip = CorrelatedGaussianParameterBelief.from_dict(serialized)
    diagnostics = first.diagnostics
    acceptance = {
        "conditioning_history_retained": (
            first.belief.conditioning_history == conditioned.conditioning_history
        ),
        "original_prior_retained": (
            first.belief.prior_mean_vector == conditioned.prior_mean_vector
            and first.belief.prior_covariance == conditioned.prior_covariance
        ),
        "deterministic_seed_reproduces_particles": (
            first.belief.particles == repeated.belief.particles
            and first.belief.weights == repeated.belief.weights
        ),
        "rejuvenation_moves_are_exercised": (
            diagnostics.attempted_moves == conditioned.particle_count * 8
            and diagnostics.accepted_moves > 0
        ),
        "importance_weight_degeneracy_is_removed_by_resampling": (
            diagnostics.effective_sample_size_after
            >= conditioned.particle_count * (1.0 - 1e-10)
        ),
        "posterior_particle_diversity_is_nontrivial": (
            diagnostics.unique_particles_after >= 2
        ),
        "posterior_state_roundtrips": round_trip == first.belief,
        "parameter_moments_remain_finite": all(
            math.isfinite(value)
            for value in (
                *first.belief.mean_vector,
                *first.belief.covariance[0],
                *first.belief.covariance[1],
                first.belief.parameter_correlation,
            )
        ),
    }
    return {
        "schema_version": 1,
        "protocol_id": "SCIENTIA-X-CONT-002",
        "question": (
            "Can SCIENTIA-X rejuvenate a weighted, correlated parameter-particle "
            "posterior by systematic resampling and symmetric Metropolis moves "
            "whose target is the original prior multiplied by the entire exact/"
            "censored observation history?"
        ),
        "scope": (
            "Synthetic scalar-Gaussian particle software benchmark. It checks "
            "target-history preservation, reproducibility, resampling, finite "
            "moments and persistence-ready serialization. It does not establish "
            "calibration or lower posterior error on real scientific data."
        ),
        "parameters": {
            "seed": 9123,
            "initial_particle_seed": 20261209,
            "particle_count": conditioned.particle_count,
            "exact_observations": list(exact_values),
            "interval_observation": {
                "kind": "left_censored",
                "upper": 0.5,
            },
            "moves_per_particle": 8,
            "proposal_scale": 0.12,
            "proposal_covariance": "proposal_scale_squared_times_initial_prior_covariance",
            "target": "initial_bivariate_normal_prior_times_all_conditioning_likelihoods",
            "log_sigma_support": [_LOG_SIGMA_MIN, _LOG_SIGMA_MAX],
        },
        "before": {
            "effective_sample_size": conditioned.effective_sample_size,
            "unique_particles": len(set(conditioned.particles)),
            "mean_vector": list(conditioned.mean_vector),
            "parameter_correlation": conditioned.parameter_correlation,
        },
        "after": {
            "effective_sample_size": diagnostics.effective_sample_size_after,
            "unique_particles": diagnostics.unique_particles_after,
            "mean_vector": list(first.belief.mean_vector),
            "parameter_correlation": first.belief.parameter_correlation,
            "accepted_moves": diagnostics.accepted_moves,
            "attempted_moves": diagnostics.attempted_moves,
            "acceptance_rate": diagnostics.acceptance_rate,
        },
        "diagnostics": diagnostics.to_dict(),
        "acceptance": acceptance,
        "acceptance_passed": all(acceptance.values()),
        "interpretation": (
            "Acceptance demonstrates that the deterministic resample-move path "
            "preserves and reuses the recorded target density. Uniform post-"
            "resampling weights alone do not prove posterior accuracy. The "
            "acceptance rate, unique-particle count and ESS must be monitored; "
            "accuracy requires separate reference-posterior calibration studies."
        ),
    }
