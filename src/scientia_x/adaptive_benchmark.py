"""Deterministic, protocol-defined adaptive experiment-planning benchmark."""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from .core import Experiment, Hypothesis, HypothesisArchive

PROTOCOL_ID = "SCIENTIA-X-BENCH-002"
HYPOTHESIS_IDS = ("H1", "H2", "H3", "H4")
HYPOTHESIS_STATEMENTS = {
    "H1": "The system is in state 1",
    "H2": "The system is in state 2",
    "H3": "The system is in state 3",
    "H4": "The system is in state 4",
}
HYPOTHESES = (
    Hypothesis("H1", HYPOTHESIS_STATEMENTS["H1"], 0.25),
    Hypothesis("H2", HYPOTHESIS_STATEMENTS["H2"], 0.25),
    Hypothesis("H3", HYPOTHESIS_STATEMENTS["H3"], 0.25),
    Hypothesis("H4", HYPOTHESIS_STATEMENTS["H4"], 0.25),
)
EXPERIMENTS = (
    Experiment(
        "A_partition",
        "Separate {H1,H2} from {H3,H4}",
        0.70,
        {
            "H1": {"left": 1.0, "right": 0.0},
            "H2": {"left": 1.0, "right": 0.0},
            "H3": {"left": 0.0, "right": 1.0},
            "H4": {"left": 0.0, "right": 1.0},
        },
    ),
    Experiment(
        "B_isolate_H1",
        "Isolate H1 from {H2,H3,H4}",
        0.30,
        {
            "H1": {"yes": 1.0, "no": 0.0},
            "H2": {"yes": 0.0, "no": 1.0},
            "H3": {"yes": 0.0, "no": 1.0},
            "H4": {"yes": 0.0, "no": 1.0},
        },
    ),
    Experiment(
        "C_isolate_H3",
        "Isolate H3 from {H1,H2,H4}",
        0.30,
        {
            "H1": {"yes": 0.0, "no": 1.0},
            "H2": {"yes": 0.0, "no": 1.0},
            "H3": {"yes": 1.0, "no": 0.0},
            "H4": {"yes": 0.0, "no": 1.0},
        },
    ),
)
TOTAL_BUDGET = 1.00


def _entropy_bits(probabilities: Sequence[float]) -> float:
    return -math.fsum(p * math.log2(p) for p in probabilities if p > 0.0)


def _greedy_receding_policy(
    posterior: Mapping[str, float],
    unused: tuple[Experiment, ...],
    remaining_budget: float,
) -> dict[str, Any]:
    """Evaluate receding-horizon EIG-per-cost, recomputing after each outcome."""
    active_ids = tuple(sorted(hid for hid, probability in posterior.items() if probability > 0.0))
    probabilities = tuple(float(posterior[hid]) for hid in active_ids)
    current_entropy = _entropy_bits(probabilities)
    if len(active_ids) <= 1:
        return {
            "expected_terminal_entropy_bits": current_entropy,
            "expected_cost": 0.0,
            "first_experiment_id": None,
            "policy": None,
        }

    affordable = tuple(
        experiment for experiment in unused
        if experiment.cost <= remaining_budget + 1e-12
    )
    if not affordable:
        return {
            "expected_terminal_entropy_bits": current_entropy,
            "expected_cost": 0.0,
            "first_experiment_id": None,
            "policy": None,
        }

    local_hypotheses = tuple(
        Hypothesis(hid, HYPOTHESIS_STATEMENTS[hid], posterior[hid])
        for hid in active_ids
    )
    local_experiments = tuple(
        Experiment(
            experiment.experiment_id,
            experiment.description,
            experiment.cost,
            {hid: dict(experiment.likelihoods[hid]) for hid in active_ids},
        )
        for experiment in affordable
    )
    local_archive = HypothesisArchive(local_hypotheses)
    scores = local_archive.score_experiments(local_experiments)
    if not scores or scores[0].expected_information_gain_bits <= 1e-12:
        return {
            "expected_terminal_entropy_bits": current_entropy,
            "expected_cost": 0.0,
            "first_experiment_id": None,
            "policy": None,
        }

    selected_id = scores[0].experiment_id
    experiment = next(item for item in affordable if item.experiment_id == selected_id)
    next_unused = tuple(item for item in unused if item.experiment_id != selected_id)
    entropy_terms: list[float] = []
    cost_terms: list[float] = []
    branches: dict[str, Any] = {}

    for outcome in experiment.outcomes:
        outcome_probability = math.fsum(
            posterior[hid] * experiment.likelihoods[hid][outcome]
            for hid in active_ids
        )
        if outcome_probability <= 0.0:
            branches[outcome] = {"probability": 0.0, "next": None}
            continue

        posterior_after = {
            hid: (
                posterior[hid] * experiment.likelihoods[hid][outcome]
                / outcome_probability
            )
            for hid in active_ids
        }
        child = _greedy_receding_policy(
            posterior_after,
            next_unused,
            remaining_budget - experiment.cost,
        )
        entropy_terms.append(
            outcome_probability * child["expected_terminal_entropy_bits"]
        )
        cost_terms.append(outcome_probability * child["expected_cost"])
        branches[outcome] = {
            "probability": outcome_probability,
            "posterior_after": posterior_after,
            "next": child["policy"],
        }

    expected_entropy = math.fsum(entropy_terms)
    expected_cost = experiment.cost + math.fsum(cost_terms)
    policy = {
        "experiment_id": experiment.experiment_id,
        "experiment_cost": experiment.cost,
        "branches": branches,
    }
    return {
        "expected_terminal_entropy_bits": expected_entropy,
        "expected_cost": expected_cost,
        "first_experiment_id": experiment.experiment_id,
        "policy": policy,
    }


def run_adaptive_planning_benchmark() -> dict[str, Any]:
    """Compare exact adaptive lookahead with receding one-step EIG per cost."""
    archive = HypothesisArchive(HYPOTHESES)
    adaptive = archive.plan_adaptive_experiments(
        EXPERIMENTS,
        total_budget=TOTAL_BUDGET,
        max_search_nodes=20_000,
    )
    greedy = _greedy_receding_policy(
        {hid: 0.25 for hid in HYPOTHESIS_IDS},
        EXPERIMENTS,
        TOTAL_BUDGET,
    )

    adaptive_entropy = adaptive["expected_terminal_entropy_bits"]
    greedy_entropy = greedy["expected_terminal_entropy_bits"]
    adaptive_cost = adaptive["expected_cost"]
    greedy_cost = greedy["expected_cost"]
    acceptance_passed = (
        adaptive["status"] == "PLANNED"
        and adaptive_entropy is not None
        and greedy_entropy is not None
        and adaptive_entropy < greedy_entropy - 1e-12
        and adaptive_cost is not None
        and adaptive_cost <= TOTAL_BUDGET + 1e-12
    )
    return {
        "schema_version": 1,
        "protocol_id": PROTOCOL_ID,
        "question": (
            "Does exact outcome-adaptive lookahead reduce expected terminal "
            "posterior entropy relative to receding one-step EIG-per-cost "
            "selection under a common pathwise cost budget?"
        ),
        "scope": (
            "Deterministic synthetic four-hypothesis counterexample. It checks "
            "the adaptive-planner software contract; it does not establish "
            "general or real-world scientific superiority."
        ),
        "hypotheses": [hypothesis.to_dict() for hypothesis in HYPOTHESES],
        "experiments": [experiment.to_dict() for experiment in EXPERIMENTS],
        "total_cost_budget": TOTAL_BUDGET,
        "adaptive_exact": adaptive,
        "greedy_receding_eig_per_cost": greedy,
        "paired_differences": {
            "greedy_minus_adaptive_terminal_entropy_bits": (
                None if adaptive_entropy is None or greedy_entropy is None
                else greedy_entropy - adaptive_entropy
            ),
            "adaptive_minus_greedy_expected_cost": (
                None if adaptive_cost is None or greedy_cost is None
                else adaptive_cost - greedy_cost
            ),
        },
        "acceptance_criteria": {
            "adaptive_search_completes": adaptive["status"] == "PLANNED",
            "adaptive_terminal_entropy_is_lower": (
                adaptive_entropy is not None and greedy_entropy is not None
                and adaptive_entropy < greedy_entropy - 1e-12
            ),
            "adaptive_pathwise_budget_is_enforced": (
                adaptive_cost is not None and adaptive_cost <= TOTAL_BUDGET + 1e-12
            ),
        },
        "acceptance_passed": acceptance_passed,
    }
