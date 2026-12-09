"""Reproducible SCIENTIA-X experiment-selection benchmark.

The benchmark compares expected information gain (EIG) with three transparent
baselines under identical synthetic tasks and cumulative-cost budgets:
random choice, a fixed predeclared schedule, and posterior predictive-mean
variance per cost (a residual-reduction proxy). It deliberately distinguishes
information in an outcome distribution from information in its mean.
"""
from __future__ import annotations

import math
import random
from typing import Any, Iterable, Mapping, Sequence

from .core import Experiment, Hypothesis, HypothesisArchive


PROTOCOL_ID = "SCIENTIA-X-BENCH-001"
HYPOTHESIS_IDS = ("H0", "H1", "H2", "H3")
STRATEGIES = ("eig", "random", "fixed", "mean_residual")
CONDITIONS = ("binary_only", "distributional")
FIXED_SCHEDULE = (
    "01_precise_A",
    "02_precise_B",
    "03_cheap_C",
    "04_cheap_A",
    "05_medium_C",
    "06_medium_B",
    "07_equal_mean_shape",
    "08_noisy_shape",
)
DEFAULT_TRIALS = 500
DEFAULT_SEED = 20261208
DEFAULT_COST_BUDGET = 1.10
IDENTIFICATION_THRESHOLD = 0.90


def _hypotheses() -> tuple[Hypothesis, ...]:
    return tuple(
        Hypothesis(
            hypothesis_id,
            f"Synthetic ground-truth mechanism {hypothesis_id}",
            1.0,
            {"benchmark": PROTOCOL_ID, "ground_truth_is_hidden_from_selector": True},
        )
        for hypothesis_id in HYPOTHESIS_IDS
    )


def _binary_experiment(experiment_id: str, positive_group: set[str],
                       accuracy: float, cost: float) -> Experiment:
    likelihoods = {}
    for hypothesis_id in HYPOTHESIS_IDS:
        positive_probability = accuracy if hypothesis_id in positive_group else 1.0 - accuracy
        likelihoods[hypothesis_id] = {
            "negative": 1.0 - positive_probability,
            "positive": positive_probability,
        }
    return Experiment(
        experiment_id,
        f"Noisy binary measurement for partition {experiment_id}",
        cost,
        likelihoods,
        {"outcome_scores": {"negative": 0.0, "positive": 1.0},
         "noise_model": "Bernoulli symmetric misclassification",
         "partition": sorted(positive_group)},
    )


def experiment_bank(condition: str = "distributional") -> tuple[Experiment, ...]:
    """Return a frozen synthetic task bank; never uses the sampled true hypothesis."""
    if condition not in CONDITIONS:
        raise ValueError(f"condition must be one of {CONDITIONS}")
    experiments = [
        _binary_experiment("01_precise_A", {"H0", "H1"}, 0.92, 0.70),
        _binary_experiment("02_precise_B", {"H0", "H2"}, 0.92, 0.70),
        _binary_experiment("03_cheap_C", {"H0", "H3"}, 0.76, 0.18),
        _binary_experiment("04_cheap_A", {"H0", "H1"}, 0.68, 0.12),
        _binary_experiment("05_medium_C", {"H0", "H3"}, 0.82, 0.48),
        _binary_experiment("06_medium_B", {"H0", "H2"}, 0.82, 0.48),
    ]
    if condition == "distributional":
        # Every hypothesis has the same expected numeric outcome (one), but
        # different categorical distributions. A selector looking only at
        # expected-value residuals sees no signal; a distribution-aware
        # selector can detect it.
        shape_likelihoods = {
            "H0": {"low": 0.50, "middle": 0.00, "high": 0.50},
            "H1": {"low": 0.00, "middle": 1.00, "high": 0.00},
            "H2": {"low": 0.25, "middle": 0.50, "high": 0.25},
            "H3": {"low": 0.10, "middle": 0.80, "high": 0.10},
        }
        experiments.append(Experiment(
            "07_equal_mean_shape",
            "Three-category measurement with hypothesis-dependent variance",
            0.35,
            shape_likelihoods,
            {"outcome_scores": {"low": 0.0, "middle": 1.0, "high": 2.0},
             "noise_model": "categorical; same conditional mean under every hypothesis",
             "diagnostic_role": "distributional information invisible to mean-only selection"},
        ))
        noisy_shape = {
            "H0": {"low": 0.44, "middle": 0.12, "high": 0.44},
            "H1": {"low": 0.12, "middle": 0.76, "high": 0.12},
            "H2": {"low": 0.29, "middle": 0.42, "high": 0.29},
            "H3": {"low": 0.18, "middle": 0.64, "high": 0.18},
        }
        experiments.append(Experiment(
            "08_noisy_shape",
            "Noisy three-category shape measurement",
            0.28,
            noisy_shape,
            {"outcome_scores": {"low": 0.0, "middle": 1.0, "high": 2.0},
             "noise_model": "categorical with overlapping outcome distributions"},
        ))
    return tuple(experiments)


def predictive_mean_variance(experiment: Experiment,
                             posterior: Mapping[str, float]) -> float:
    """Posterior variance of the conditional mean of a numeric outcome.

    This is a conventional residual-reduction proxy, not a full categorical
    information measure. It ignores changes in distribution shape at a fixed
    conditional mean, which is an intentional stress test in condition 2.
    """
    raw_scores = experiment.metadata.get("outcome_scores")
    if not isinstance(raw_scores, Mapping):
        raise ValueError(f"{experiment.experiment_id} needs numeric outcome_scores metadata")
    scores = {str(key): float(value) for key, value in raw_scores.items()}
    if set(scores) != set(experiment.outcomes):
        raise ValueError(f"{experiment.experiment_id} outcome_scores must cover all outcomes")
    means = {
        hypothesis_id: sum(float(probability) * scores[outcome]
                           for outcome, probability in distribution.items())
        for hypothesis_id, distribution in experiment.likelihoods.items()
    }
    overall_mean = sum(float(posterior[hid]) * means[hid] for hid in posterior)
    return sum(float(posterior[hid]) * (means[hid] - overall_mean) ** 2
               for hid in posterior)


def _sample_outcome(distribution: Mapping[str, float], rng: random.Random) -> str:
    draw = rng.random()
    cumulative = 0.0
    for outcome in sorted(distribution):
        cumulative += float(distribution[outcome])
        if draw < cumulative:
            return outcome
    # Floating point normalization tolerances may leave a tiny tail.
    return sorted(distribution)[-1]


def _pick_experiment(strategy: str, archive: HypothesisArchive,
                     available: Sequence[Experiment],
                     selection_rng: random.Random) -> Experiment | None:
    if not available:
        return None
    if strategy == "eig":
        ranked = archive.score_experiments(available)
        if not ranked or ranked[0].expected_information_gain_bits <= 1e-12:
            return None
        return next((item for item in available
                     if item.experiment_id == ranked[0].experiment_id), None)
    if strategy == "random":
        return selection_rng.choice(list(available))
    if strategy == "fixed":
        by_id = {item.experiment_id: item for item in available}
        return next((by_id[item_id] for item_id in FIXED_SCHEDULE if item_id in by_id), None)
    if strategy == "mean_residual":
        ranked = sorted(
            available,
            key=lambda item: (
                -(predictive_mean_variance(item, archive.posterior) / item.cost),
                item.experiment_id,
            ),
        )
        if not ranked:
            return None
        if predictive_mean_variance(ranked[0], archive.posterior) <= 1e-15:
            return None
        return ranked[0]
    raise ValueError(f"unknown strategy {strategy!r}")


def _wilson(successes: int, total: int, z: float = 1.959963984540054) -> list[float]:
    if total < 1:
        return [0.0, 0.0]
    p = successes / total
    z2 = z * z
    denominator = 1.0 + z2 / total
    centre = (p + z2 / (2.0 * total)) / denominator
    radius = z * math.sqrt(p * (1.0 - p) / total + z2 / (4.0 * total * total)) / denominator
    return [max(0.0, centre - radius), min(1.0, centre + radius)]


def _run_trial(condition: str, strategy: str, *, truth: str,
               trial_seed: int, cost_budget: float) -> dict[str, Any]:
    archive = HypothesisArchive(_hypotheses())
    available = {item.experiment_id: item for item in experiment_bank(condition)}
    selection_rng = random.Random(trial_seed ^ 0xA5A5A5A5)
    observation_rng = random.Random(trial_seed ^ 0x5A5A5A5A)
    spent = 0.0
    selected: list[str] = []
    while True:
        affordable = [
            item for item in available.values()
            if spent + item.cost <= cost_budget + 1e-12
        ]
        if not affordable:
            break
        chosen = _pick_experiment(strategy, archive, affordable, selection_rng)
        if chosen is None:
            break
        outcome = _sample_outcome(chosen.likelihoods[truth], observation_rng)
        archive.observe(
            chosen, outcome,
            observation_id=f"{condition}:{strategy}:{trial_seed}:{len(selected)}",
            details={"synthetic": True, "ground_truth_hidden_from_selector": True},
        )
        selected.append(chosen.experiment_id)
        spent += chosen.cost
        del available[chosen.experiment_id]

    posterior = dict(archive.posterior)
    winner = min(posterior, key=lambda hid: (-posterior[hid], hid))
    true_probability = posterior[truth]
    max_probability = posterior[winner]
    correct = winner == truth
    brier = sum((posterior[hid] - (1.0 if hid == truth else 0.0)) ** 2
                for hid in HYPOTHESIS_IDS)
    log_loss = -math.log(max(true_probability, 1e-15))
    return {
        "truth": truth,
        "winner": winner,
        "top1_correct": correct,
        "identified_at_0_90": correct and true_probability >= IDENTIFICATION_THRESHOLD,
        "false_confidence_at_0_90": (not correct) and max_probability >= IDENTIFICATION_THRESHOLD,
        "true_hypothesis_posterior": true_probability,
        "posterior_entropy_bits": archive.entropy_bits,
        "brier_score": brier,
        "log_loss_nats": log_loss,
        "spent_cost": spent,
        "experiments_run": len(selected),
        "selected_experiments": selected,
    }


def _mean_ci(values: Sequence[float]) -> list[float]:
    """Approximate two-sided 95% normal interval for an independent-trial mean."""
    count = len(values)
    average = sum(values) / count
    if count < 2:
        return [average, average]
    sample_variance = sum((value - average) ** 2 for value in values) / (count - 1)
    radius = 1.959963984540054 * math.sqrt(sample_variance / count)
    return [average - radius, average + radius]


def _paired_delta(eig_rows: Sequence[Mapping[str, Any]],
                  baseline_rows: Sequence[Mapping[str, Any]],
                  metric: str) -> dict[str, Any]:
    if len(eig_rows) != len(baseline_rows) or not eig_rows:
        raise ValueError("paired strategy rows must have the same non-zero length")
    differences = [
        float(eig[metric]) - float(baseline[metric])
        for eig, baseline in zip(eig_rows, baseline_rows)
    ]
    return {"mean_delta_eig_minus_baseline": sum(differences) / len(differences),
            "normal_approx_95": _mean_ci(differences)}


def _summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    count = len(rows)
    if count == 0:
        raise ValueError("cannot summarize an empty benchmark")
    correct = sum(bool(row["top1_correct"]) for row in rows)
    identified = sum(bool(row["identified_at_0_90"]) for row in rows)
    false_confident = sum(bool(row["false_confidence_at_0_90"]) for row in rows)

    def values(key: str) -> list[float]:
        return [float(row[key]) for row in rows]

    def mean(key: str) -> float:
        return sum(values(key)) / count

    return {
        "trials": count,
        "top1_accuracy": correct / count,
        "top1_accuracy_wilson_95": _wilson(correct, count),
        "identification_rate_at_0_90": identified / count,
        "false_confidence_rate_at_0_90": false_confident / count,
        "true_hypothesis_posterior_mean": mean("true_hypothesis_posterior"),
        "true_hypothesis_posterior_mean_normal_approx_95": _mean_ci(values("true_hypothesis_posterior")),
        "posterior_entropy_bits_mean": mean("posterior_entropy_bits"),
        "posterior_entropy_bits_mean_normal_approx_95": _mean_ci(values("posterior_entropy_bits")),
        "brier_score_mean": mean("brier_score"),
        "brier_score_mean_normal_approx_95": _mean_ci(values("brier_score")),
        "log_loss_nats_mean": mean("log_loss_nats"),
        "log_loss_nats_mean_normal_approx_95": _mean_ci(values("log_loss_nats")),
        "spent_cost_mean": mean("spent_cost"),
        "spent_cost_mean_normal_approx_95": _mean_ci(values("spent_cost")),
        "experiments_run_mean": mean("experiments_run"),
    }


def run_benchmark(*, trials: int = DEFAULT_TRIALS,
                  seed: int = DEFAULT_SEED,
                  cost_budget: float = DEFAULT_COST_BUDGET,
                  conditions: Iterable[str] = CONDITIONS) -> dict[str, Any]:
    """Run paired, seed-controlled strategy comparisons on two task families."""
    if isinstance(trials, bool) or not isinstance(trials, int) or trials < 1:
        raise ValueError("trials must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if not math.isfinite(cost_budget) or cost_budget <= 0.0:
        raise ValueError("cost_budget must be a finite positive number")
    requested_conditions = tuple(conditions)
    if not requested_conditions or len(set(requested_conditions)) != len(requested_conditions):
        raise ValueError("conditions must be a non-empty sequence without duplicates")
    if any(item not in CONDITIONS for item in requested_conditions):
        raise ValueError(f"conditions must be selected from {CONDITIONS}")

    output: dict[str, Any] = {
        "protocol_id": PROTOCOL_ID,
        "protocol_version": 1,
        "seed": seed,
        "trials_per_condition": trials,
        "cost_budget": float(cost_budget),
        "identification_threshold": IDENTIFICATION_THRESHOLD,
        "conditions": {},
        "interpretation": {
            "eig": "expected categorical information gain per unit cost",
            "random": "uniform random choice among currently affordable unused experiments",
            "fixed": "predeclared experiment ID order, skipping items that exceed remaining budget",
            "mean_residual": "posterior variance of numeric conditional outcome means per cost",
            "warning": "synthetic software benchmark; not evidence of real-world scientific discovery",
        },
    }
    for condition_index, condition in enumerate(requested_conditions):
        bank = experiment_bank(condition)
        if sum(item.cost for item in bank) < 0:
            raise AssertionError("invalid negative experiment cost")
        rows_by_strategy: dict[str, list[dict[str, Any]]] = {name: [] for name in STRATEGIES}
        for trial in range(trials):
            truth_rng = random.Random(seed + condition_index * 10_000_019 + trial * 1_000_003)
            truth = truth_rng.choice(HYPOTHESIS_IDS)
            for strategy_index, strategy in enumerate(STRATEGIES):
                trial_seed = seed + condition_index * 10_000_019 + trial * 1_000_003 + strategy_index * 97_409
                rows_by_strategy[strategy].append(_run_trial(
                    condition, strategy, truth=truth, trial_seed=trial_seed,
                    cost_budget=float(cost_budget),
                ))
        eig_rows = rows_by_strategy["eig"]
        paired = {}
        paired_metrics = (
            "true_hypothesis_posterior",
            "posterior_entropy_bits",
            "top1_correct",
            "false_confidence_at_0_90",
            "brier_score",
            "log_loss_nats",
            "spent_cost",
        )
        for baseline in ("random", "fixed", "mean_residual"):
            paired[baseline] = {
                metric: _paired_delta(eig_rows, rows_by_strategy[baseline], metric)
                for metric in paired_metrics
            }
        output["conditions"][condition] = {
            "hypothesis_count": len(HYPOTHESIS_IDS),
            "experiment_count": len(bank),
            "strategies": {
                strategy: _summarize(rows_by_strategy[strategy])
                for strategy in STRATEGIES
            },
            "paired_eig_minus_baseline": paired,
        }
    return output
