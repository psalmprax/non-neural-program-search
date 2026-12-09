"""Dirichlet uncertainty models for categorical experiment likelihoods.

The module keeps epistemic uncertainty about P(outcome | hypothesis, experiment)
separate from the categorical posterior predictive mean used by the original
SCIENTIA-X EIG selector. It reports a distribution of conditional EIG values
under posterior draws of the likelihood parameters; the lower-quantile policy
is an explicitly conservative ranking rule, not a guarantee of robust utility.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .core import Experiment


def _finite_positive(value: float, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite positive number")
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(f"{name} must be a finite positive number")
    return number


def _entropy_bits(probabilities: Sequence[float]) -> float:
    return -math.fsum(
        probability * math.log2(probability)
        for probability in probabilities
        if probability > 0.0
    )


@dataclass(frozen=True)
class DirichletCategoricalLikelihood:
    """A Dirichlet posterior over one hypothesis-conditional outcome vector."""

    concentrations: Mapping[str, float]

    def __post_init__(self) -> None:
        if not isinstance(self.concentrations, Mapping) or len(self.concentrations) < 2:
            raise ValueError("concentrations must map at least two outcomes")
        cleaned: dict[str, float] = {}
        for outcome, value in self.concentrations.items():
            if not isinstance(outcome, str) or not outcome.strip():
                raise ValueError("outcome names must be non-empty strings")
            cleaned[outcome] = _finite_positive(value, f"concentration[{outcome}]")
        object.__setattr__(self, "concentrations", dict(sorted(cleaned.items())))

    @classmethod
    def from_counts(
        cls,
        counts: Mapping[str, int | float],
        *,
        prior_alpha: float = 0.5,
    ) -> "DirichletCategoricalLikelihood":
        """Build a posterior from non-negative calibration counts and a symmetric prior."""
        alpha = _finite_positive(prior_alpha, "prior_alpha")
        if not isinstance(counts, Mapping) or len(counts) < 2:
            raise ValueError("counts must contain at least two outcomes")
        concentrations: dict[str, float] = {}
        for outcome, count in counts.items():
            if not isinstance(outcome, str) or not outcome.strip():
                raise ValueError("outcome names must be non-empty strings")
            if isinstance(count, bool):
                raise ValueError("calibration counts must be finite and non-negative")
            number = float(count)
            if not math.isfinite(number) or number < 0.0:
                raise ValueError("calibration counts must be finite and non-negative")
            concentrations[outcome] = alpha + number
        return cls(concentrations)

    @property
    def outcomes(self) -> tuple[str, ...]:
        return tuple(self.concentrations)

    @property
    def total_concentration(self) -> float:
        return math.fsum(self.concentrations.values())

    @property
    def mean_probabilities(self) -> dict[str, float]:
        total = self.total_concentration
        return {outcome: value / total for outcome, value in self.concentrations.items()}

    @property
    def variance_probabilities(self) -> dict[str, float]:
        total = self.total_concentration
        denominator = total * total * (total + 1.0)
        return {
            outcome: value * (total - value) / denominator
            for outcome, value in self.concentrations.items()
        }

    def observe(
        self,
        outcome: str,
        *,
        count: int | float = 1,
    ) -> "DirichletCategoricalLikelihood":
        """Return the conjugate posterior after additional calibration observations."""
        if outcome not in self.concentrations:
            raise ValueError(f"unknown outcome {outcome!r}")
        if isinstance(count, bool):
            raise ValueError("count must be finite and non-negative")
        amount = float(count)
        if not math.isfinite(amount) or amount < 0.0:
            raise ValueError("count must be finite and non-negative")
        updated = dict(self.concentrations)
        updated[outcome] += amount
        return DirichletCategoricalLikelihood(updated)

    def sample(self, rng: random.Random) -> dict[str, float]:
        """Draw one categorical likelihood vector from the Dirichlet posterior."""
        if not isinstance(rng, random.Random):
            raise TypeError("rng must be random.Random")
        gamma_values = {
            outcome: rng.gammavariate(alpha, 1.0)
            for outcome, alpha in self.concentrations.items()
        }
        total = math.fsum(gamma_values.values())
        if not math.isfinite(total) or total <= 0.0:
            raise ArithmeticError("Dirichlet draw was numerically degenerate")
        return {outcome: value / total for outcome, value in gamma_values.items()}

    def to_dict(self) -> dict[str, Any]:
        return {
            "concentrations": dict(self.concentrations),
            "mean_probabilities": self.mean_probabilities,
            "variance_probabilities": self.variance_probabilities,
            "total_concentration": self.total_concentration,
        }


@dataclass(frozen=True)
class UncertainCategoricalExperiment:
    """An experiment whose likelihood vector is uncertain under each hypothesis.

    Each hypothesis owns an independent Dirichlet posterior over the common
    outcome support. An observed outcome can update every hypothesis-conditional
    likelihood posterior; the resulting model remains conditional on that
    hypothesis and is paired with the separately updated hypothesis posterior.
    """

    experiment_id: str
    description: str
    cost: float
    likelihood_beliefs: Mapping[str, DirichletCategoricalLikelihood]

    def __post_init__(self) -> None:
        if not isinstance(self.experiment_id, str) or not self.experiment_id.strip():
            raise ValueError("experiment_id must be a non-empty string")
        if not isinstance(self.description, str):
            raise ValueError("description must be a string")
        cost = _finite_positive(self.cost, "cost")
        if not isinstance(self.likelihood_beliefs, Mapping) or not self.likelihood_beliefs:
            raise ValueError("likelihood_beliefs must contain one entry per hypothesis")
        beliefs: dict[str, DirichletCategoricalLikelihood] = {}
        expected_outcomes: tuple[str, ...] | None = None
        for hypothesis_id, belief in self.likelihood_beliefs.items():
            if not isinstance(hypothesis_id, str) or not hypothesis_id.strip():
                raise ValueError("hypothesis IDs must be non-empty strings")
            if not isinstance(belief, DirichletCategoricalLikelihood):
                raise TypeError("each likelihood belief must be DirichletCategoricalLikelihood")
            if expected_outcomes is None:
                expected_outcomes = belief.outcomes
            elif belief.outcomes != expected_outcomes:
                raise ValueError("all hypotheses must use identical ordered outcome support")
            beliefs[hypothesis_id] = belief
        object.__setattr__(self, "cost", cost)
        object.__setattr__(self, "likelihood_beliefs", dict(sorted(beliefs.items())))

    @property
    def outcomes(self) -> tuple[str, ...]:
        return next(iter(self.likelihood_beliefs.values())).outcomes

    def predictive_experiment(self) -> Experiment:
        """Return the posterior-predictive mean as a fixed-likelihood Experiment."""
        return Experiment(
            self.experiment_id,
            self.description,
            self.cost,
            {
                hypothesis_id: belief.mean_probabilities
                for hypothesis_id, belief in self.likelihood_beliefs.items()
            },
        )

    def observe(
        self,
        outcome: str,
        *,
        count: int | float = 1,
    ) -> "UncertainCategoricalExperiment":
        """Return hypothesis-conditional likelihood posteriors after an outcome.

        This updates P(theta_h | outcome, H=h) for every candidate h. The caller
        must separately update P(H) using the posterior-predictive likelihoods.
        """
        if outcome not in self.outcomes:
            raise ValueError(f"unknown outcome {outcome!r}")
        return UncertainCategoricalExperiment(
            self.experiment_id,
            self.description,
            self.cost,
            {
                hypothesis_id: belief.observe(outcome, count=count)
                for hypothesis_id, belief in self.likelihood_beliefs.items()
            },
        )

    def sample_likelihoods(
        self,
        rng: random.Random,
    ) -> dict[str, dict[str, float]]:
        return {
            hypothesis_id: belief.sample(rng)
            for hypothesis_id, belief in self.likelihood_beliefs.items()
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "description": self.description,
            "cost": self.cost,
            "likelihood_beliefs": {
                hypothesis_id: belief.to_dict()
                for hypothesis_id, belief in self.likelihood_beliefs.items()
            },
        }


def _expected_information_gain(
    posterior: Mapping[str, float],
    likelihoods: Mapping[str, Mapping[str, float]],
    outcomes: Sequence[str],
) -> float:
    hypothesis_ids = tuple(sorted(posterior))
    prior = tuple(float(posterior[hid]) for hid in hypothesis_ids)
    prior_entropy = _entropy_bits(prior)
    expected_posterior_entropy = 0.0
    for outcome in outcomes:
        outcome_probability = math.fsum(
            posterior[hid] * likelihoods[hid][outcome]
            for hid in hypothesis_ids
        )
        if outcome_probability <= 0.0:
            continue
        posterior_after = tuple(
            posterior[hid] * likelihoods[hid][outcome] / outcome_probability
            for hid in hypothesis_ids
        )
        expected_posterior_entropy += (
            outcome_probability * _entropy_bits(posterior_after)
        )
    return max(0.0, prior_entropy - expected_posterior_entropy)


def score_uncertain_experiments(
    posterior: Mapping[str, float],
    experiments: Sequence[UncertainCategoricalExperiment],
    *,
    draws: int = 1024,
    seed: int = 20261208,
    lower_quantile: float = 0.10,
) -> list[dict[str, Any]]:
    """Quantify uncertainty in EIG by drawing likelihood parameters.

    The reported EIG interval is a posterior distribution over conditional EIG
    values induced by Dirichlet likelihood uncertainty. It is not a frequentist
    confidence interval. Selection by the configured lower quantile is a
    conservative heuristic; it is not a minimax guarantee.
    """
    if not isinstance(posterior, Mapping) or not posterior:
        raise ValueError("posterior must be a non-empty mapping")
    clean_posterior: dict[str, float] = {}
    for hypothesis_id, probability in posterior.items():
        if not isinstance(hypothesis_id, str) or not hypothesis_id.strip():
            raise ValueError("hypothesis IDs must be non-empty strings")
        if isinstance(probability, bool):
            raise ValueError("posterior probabilities must be finite and non-negative")
        value = float(probability)
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("posterior probabilities must be finite and non-negative")
        clean_posterior[hypothesis_id] = value
    total_probability = math.fsum(clean_posterior.values())
    if total_probability <= 0.0 or abs(total_probability - 1.0) > 1e-9:
        raise ValueError("posterior probabilities must sum to one")

    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 20:
        raise ValueError("draws must be an integer >= 20")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(lower_quantile, bool):
        raise ValueError("lower_quantile must be in [0, 0.5]")
    quantile = float(lower_quantile)
    if not math.isfinite(quantile) or not 0.0 <= quantile <= 0.5:
        raise ValueError("lower_quantile must be in [0, 0.5]")

    seen_ids: set[str] = set()
    reports: list[dict[str, Any]] = []
    rng = random.Random(seed)
    hypothesis_ids = set(clean_posterior)
    ordered_experiments = sorted(experiments, key=lambda item: getattr(item, "experiment_id", ""))
    for experiment in ordered_experiments:
        if not isinstance(experiment, UncertainCategoricalExperiment):
            raise TypeError("experiments must contain UncertainCategoricalExperiment")
        if experiment.experiment_id in seen_ids:
            raise ValueError(f"duplicate experiment_id {experiment.experiment_id!r}")
        seen_ids.add(experiment.experiment_id)
        if set(experiment.likelihood_beliefs) != hypothesis_ids:
            raise ValueError(
                f"experiment {experiment.experiment_id!r} hypothesis IDs do not match posterior"
            )

        mean_likelihoods = {
            hypothesis_id: belief.mean_probabilities
            for hypothesis_id, belief in experiment.likelihood_beliefs.items()
        }
        plug_in_eig = _expected_information_gain(
            clean_posterior, mean_likelihoods, experiment.outcomes
        )
        samples = []
        for _ in range(draws):
            sampled_likelihoods = experiment.sample_likelihoods(rng)
            samples.append(_expected_information_gain(
                clean_posterior, sampled_likelihoods, experiment.outcomes
            ))
        samples.sort()

        def quantile_at(q: float) -> float:
            position = q * (len(samples) - 1)
            lower = int(math.floor(position))
            upper = int(math.ceil(position))
            if lower == upper:
                return samples[lower]
            fraction = position - lower
            return samples[lower] * (1.0 - fraction) + samples[upper] * fraction

        mean_eig = math.fsum(samples) / len(samples)
        variance = math.fsum((value - mean_eig) ** 2 for value in samples) / len(samples)
        lower_eig = quantile_at(quantile)
        reports.append({
            "experiment_id": experiment.experiment_id,
            "cost": experiment.cost,
            "draws": draws,
            "plug_in_mean_likelihood_eig_bits": plug_in_eig,
            "mean_eig_bits": mean_eig,
            "std_eig_bits": math.sqrt(max(0.0, variance)),
            "lower_quantile": quantile,
            "lower_quantile_eig_bits": lower_eig,
            "median_eig_bits": quantile_at(0.5),
            "upper_90_quantile_eig_bits": quantile_at(0.9),
            "mean_eig_per_cost": mean_eig / experiment.cost,
            "lower_quantile_eig_per_cost": lower_eig / experiment.cost,
            "likelihood_model_concentrations": {
                hid: dict(belief.concentrations)
                for hid, belief in experiment.likelihood_beliefs.items()
            },
            "posterior_predictive_likelihoods": mean_likelihoods,
        })

    reports.sort(
        key=lambda item: (
            -item["lower_quantile_eig_per_cost"],
            -item["mean_eig_per_cost"],
            item["experiment_id"],
        )
    )
    for rank, report in enumerate(reports, start=1):
        report["robust_rank"] = rank
    return reports


def run_likelihood_uncertainty_benchmark() -> dict[str, Any]:
    """Run a deterministic fragile-vs-calibrated likelihood-model stress test."""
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
    acceptance_passed = (
        ranked[0]["experiment_id"] == "calibrated"
        and by_id["fragile"]["plug_in_mean_likelihood_eig_bits"] <= 1e-12
        and by_id["fragile"]["mean_eig_bits"] > 0.05
        and by_id["calibrated"]["lower_quantile_eig_per_cost"]
        > by_id["fragile"]["lower_quantile_eig_per_cost"]
    )
    return {
        "schema_version": 1,
        "protocol_id": "SCIENTIA-X-BENCH-003",
        "question": (
            "Does lower-quantile EIG-per-cost avoid ranking a high-variance "
            "likelihood model above a calibrated likelihood model when the "
            "posterior-mean likelihood hides the uncertainty?"
        ),
        "scope": (
            "Deterministic synthetic Dirichlet stress fixture. It validates "
            "the uncertainty-accounting software contract; it does not "
            "establish calibration of real scientific adapters or robust "
            "decision-making under arbitrary model misspecification."
        ),
        "posterior": posterior,
        "draws": 2048,
        "seed": 20261208,
        "lower_quantile": 0.10,
        "results": ranked,
        "acceptance_criteria": {
            "calibrated_model_ranks_first": ranked[0]["experiment_id"] == "calibrated",
            "fragile_plugin_eig_is_zero": (
                by_id["fragile"]["plug_in_mean_likelihood_eig_bits"] <= 1e-12
            ),
            "fragile_posterior_draws_have_nonzero_mean_eig": (
                by_id["fragile"]["mean_eig_bits"] > 0.05
            ),
            "calibrated_lower_quantile_per_cost_is_higher": (
                by_id["calibrated"]["lower_quantile_eig_per_cost"]
                > by_id["fragile"]["lower_quantile_eig_per_cost"]
            ),
        },
        "acceptance_passed": acceptance_passed,
    }
