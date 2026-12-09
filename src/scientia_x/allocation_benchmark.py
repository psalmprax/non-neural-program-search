"""Protocol-defined simulation benchmark for sequential proposer compute allocation."""
from __future__ import annotations

import hashlib
import math
import random
from typing import Any, Mapping, Sequence

from .allocation import AdaptiveComputeAllocator, ALLOCATION_POLICY_ID

PROTOCOL_ID = "SCIENTIA-X-ALLOC-001"
ALLOCATION_BENCHMARK_PROTOCOL_ID = PROTOCOL_ID
DEFAULT_SEED = 20261208
DEFAULT_REPLICATES = 200
DEFAULT_TOTAL_WORK_UNITS = 12_000
DEFAULT_CHUNK_WORK_UNITS = 100
DEFAULT_BOOTSTRAP_SAMPLES = 2_000
DEFAULT_MIN_EXPLORATION_CHUNKS = 3

PROPOSERS = (
    "symbolic-exhaustive-v1",
    "program-random-v1",
    "program-evolutionary-v1",
)

SCENARIOS: dict[str, dict[str, float]] = {
    "symbolic_dominant": {
        "symbolic-exhaustive-v1": 0.34,
        "program-random-v1": 0.19,
        "program-evolutionary-v1": 0.12,
    },
    "near_equal": {
        "symbolic-exhaustive-v1": 0.22,
        "program-random-v1": 0.20,
        "program-evolutionary-v1": 0.18,
    },
    "random_dominant": {
        "symbolic-exhaustive-v1": 0.12,
        "program-random-v1": 0.34,
        "program-evolutionary-v1": 0.19,
    },
}


def _mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values) if values else 0.0


def _bootstrap_mean_interval(
    values: Sequence[float], *, seed: int, samples: int
) -> list[float]:
    if not values:
        return [0.0, 0.0]
    rng = random.Random(seed)
    n = len(values)
    estimates = [
        _mean([values[rng.randrange(n)] for _ in range(n)])
        for _ in range(samples)
    ]
    estimates.sort()
    low = estimates[max(0, int(0.025 * samples))]
    high = estimates[min(samples - 1, int(0.975 * samples))]
    return [low, high]


def _stable_seed(*parts: Any) -> int:
    digest = hashlib.sha256("|".join(str(part) for part in parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def _make_reward_streams(
    probabilities: Mapping[str, float], *, seed: int, blocks: int
) -> dict[str, tuple[bool, ...]]:
    streams: dict[str, tuple[bool, ...]] = {}
    for proposer_id, probability in probabilities.items():
        rng = random.Random(_stable_seed(seed, proposer_id, "reward-stream-v1"))
        streams[proposer_id] = tuple(rng.random() < probability for _ in range(blocks))
    return streams


def _run_policy(
    policy: str,
    probabilities: Mapping[str, float],
    *,
    seed: int,
    total_work_units: int,
    chunk_work_units: int,
    min_exploration_chunks: int,
    context_id: str,
) -> dict[str, Any]:
    if total_work_units % chunk_work_units:
        raise ValueError("benchmark total work must be divisible by the chunk size")
    total_chunks = total_work_units // chunk_work_units
    streams = _make_reward_streams(probabilities, seed=seed, blocks=total_chunks)
    offsets = {arm: 0 for arm in PROPOSERS}
    allocated = {arm: 0 for arm in PROPOSERS}
    decisions: list[dict[str, Any]] = []
    successes = 0

    allocator = None
    if policy == "adaptive_thompson":
        allocator = AdaptiveComputeAllocator(
            PROPOSERS,
            context_id=context_id,
            chunk_work_units=chunk_work_units,
            min_exploration_chunks_per_proposer=min_exploration_chunks,
            seed=_stable_seed(seed, "adaptive-policy"),
        )
    elif policy not in {"fixed_equal", "oracle_known_rates"}:
        raise ValueError(f"unknown benchmark policy {policy!r}")

    for block_index in range(total_chunks):
        if allocator is not None:
            decision = allocator.next_chunk(
                total_work_units - block_index * chunk_work_units
            )
            proposer_id = decision.proposer_id
            work_units = decision.work_units
            selection_mode = decision.selection_mode
        elif policy == "fixed_equal":
            proposer_id = PROPOSERS[block_index % len(PROPOSERS)]
            work_units = chunk_work_units
            selection_mode = "fixed_round_robin"
        else:
            proposer_id = max(
                PROPOSERS,
                key=lambda arm: (probabilities[arm], -PROPOSERS.index(arm)),
            )
            work_units = chunk_work_units
            selection_mode = "oracle_known_success_rates"

        outcome = streams[proposer_id][offsets[proposer_id]]
        offsets[proposer_id] += 1
        allocated[proposer_id] += work_units
        successes += int(outcome)
        decisions.append({
            "block": block_index,
            "proposer_id": proposer_id,
            "work_units": work_units,
            "selection_mode": selection_mode,
            "validated_discovery": outcome,
        })
        if allocator is not None:
            receipt = hashlib.sha256(
                f"{seed}:{policy}:{block_index}:{proposer_id}".encode("utf-8")
            ).hexdigest()
            allocator._record_simulated_result(
                proposer_id, passed=outcome, receipt_digest=receipt
            )

    if sum(allocated.values()) != total_work_units:
        raise AssertionError("policy did not allocate the exact total work budget")
    if any(value % chunk_work_units for value in allocated.values()):
        raise AssertionError("policy allocated a partial work chunk unexpectedly")
    if allocator is not None and any(
        allocator.posterior(arm).allocated_chunks < min_exploration_chunks
        for arm in PROPOSERS
    ):
        raise AssertionError("adaptive policy violated its exploration floor")

    return {
        "policy": policy,
        "total_work_units": total_work_units,
        "total_chunks": total_chunks,
        "validated_discoveries": successes,
        "discovery_rate_per_chunk": successes / total_chunks,
        "discovery_rate_per_100_work_units": successes / (total_work_units / 100.0),
        "work_by_proposer": allocated,
        "chunks_by_proposer": {
            arm: allocated[arm] // chunk_work_units for arm in PROPOSERS
        },
        "exploration_floor_respected": (
            True if allocator is None else all(
                allocator.posterior(arm).allocated_chunks >= min_exploration_chunks
                for arm in PROPOSERS
            )
        ),
        "allocator_posterior": (
            None if allocator is None else allocator.summary()["proposers"]
        ),
        "decisions": decisions,
    }


def _summarize(
    results: Sequence[Mapping[str, Any]],
    policy: str,
    *,
    bootstrap_seed: int,
    bootstrap_samples: int,
) -> dict[str, Any]:
    rows = [row for row in results if row["policy"] == policy]
    discoveries = [float(row["validated_discoveries"]) for row in rows]
    total_work = [float(row["total_work_units"]) for row in rows]
    return {
        "policy": policy,
        "replicates": len(rows),
        "mean_validated_discoveries": _mean(discoveries),
        "mean_discovery_rate_per_chunk": _mean(
            [float(row["discovery_rate_per_chunk"]) for row in rows]
        ),
        "mean_work_by_proposer": {
            arm: _mean([float(row["work_by_proposer"][arm]) for row in rows])
            for arm in PROPOSERS
        },
        "mean_chunks_by_proposer": {
            arm: _mean([float(row["chunks_by_proposer"][arm]) for row in rows])
            for arm in PROPOSERS
        },
        "mean_allocated_work_units": _mean(total_work),
        "mean_discoveries_bootstrap_95_ci": _bootstrap_mean_interval(
            discoveries, seed=bootstrap_seed, samples=bootstrap_samples
        ),
    }


def run_compute_allocation_benchmark(
    *,
    seed: int = DEFAULT_SEED,
    replicates: int = DEFAULT_REPLICATES,
    total_work_units: int = DEFAULT_TOTAL_WORK_UNITS,
    chunk_work_units: int = DEFAULT_CHUNK_WORK_UNITS,
    min_exploration_chunks: int = DEFAULT_MIN_EXPLORATION_CHUNKS,
    bootstrap_samples: int = DEFAULT_BOOTSTRAP_SAMPLES,
) -> dict[str, Any]:
    """Compare adaptive Thompson allocation, equal allocation and an oracle."""
    for value, label in (
        (seed, "seed"),
        (replicates, "replicates"),
        (total_work_units, "total_work_units"),
        (chunk_work_units, "chunk_work_units"),
        (min_exploration_chunks, "min_exploration_chunks"),
        (bootstrap_samples, "bootstrap_samples"),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{label} must be an integer")
    if replicates < 1:
        raise ValueError("replicates must be positive")
    if total_work_units < 1 or chunk_work_units < 1:
        raise ValueError("work budgets must be positive")
    if total_work_units % chunk_work_units:
        raise ValueError("total_work_units must be divisible by chunk_work_units")
    if min_exploration_chunks < 1:
        raise ValueError("min_exploration_chunks must be at least one")
    if min_exploration_chunks * len(PROPOSERS) > total_work_units // chunk_work_units:
        raise ValueError("total work budget is too small to satisfy exploration floors")
    if bootstrap_samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")

    rows: list[dict[str, Any]] = []
    scenario_summaries: dict[str, Any] = {}
    acceptance_rows: list[dict[str, Any]] = []
    for scenario_index, (scenario_id, probabilities) in enumerate(SCENARIOS.items()):
        scenario_rows: list[dict[str, Any]] = []
        for replicate in range(replicates):
            trial_seed = _stable_seed(seed, scenario_id, replicate)
            for policy in ("adaptive_thompson", "fixed_equal", "oracle_known_rates"):
                result = _run_policy(
                    policy,
                    probabilities,
                    seed=trial_seed,
                    total_work_units=total_work_units,
                    chunk_work_units=chunk_work_units,
                    min_exploration_chunks=min_exploration_chunks,
                    context_id=scenario_id,
                )
                result["scenario_id"] = scenario_id
                result["replicate"] = replicate
                rows.append(result)
                scenario_rows.append(result)

        adaptive_by_rep = {
            int(row["replicate"]): row for row in scenario_rows
            if row["policy"] == "adaptive_thompson"
        }
        fixed_by_rep = {
            int(row["replicate"]): row for row in scenario_rows
            if row["policy"] == "fixed_equal"
        }
        oracle_by_rep = {
            int(row["replicate"]): row for row in scenario_rows
            if row["policy"] == "oracle_known_rates"
        }
        adaptive_delta = [
            float(adaptive_by_rep[index]["validated_discoveries"])
            - float(fixed_by_rep[index]["validated_discoveries"])
            for index in range(replicates)
        ]
        oracle_gap = [
            float(oracle_by_rep[index]["validated_discoveries"])
            - float(adaptive_by_rep[index]["validated_discoveries"])
            for index in range(replicates)
        ]
        summaries = [
            _summarize(
                scenario_rows, policy,
                bootstrap_seed=_stable_seed(seed, scenario_id, policy, "bootstrap"),
                bootstrap_samples=bootstrap_samples,
            )
            for policy in ("adaptive_thompson", "fixed_equal", "oracle_known_rates")
        ]
        scenario_summaries[scenario_id] = {
            "success_probabilities_per_100_work_unit_chunk": dict(probabilities),
            "summaries": summaries,
            "paired_adaptive_minus_fixed_discoveries": {
                "mean": _mean(adaptive_delta),
                "bootstrap_95_ci": _bootstrap_mean_interval(
                    adaptive_delta,
                    seed=_stable_seed(seed, scenario_id, "paired-bootstrap"),
                    samples=bootstrap_samples,
                ),
            },
            "oracle_minus_adaptive_discoveries": {
                "mean": _mean(oracle_gap),
                "bootstrap_95_ci": _bootstrap_mean_interval(
                    oracle_gap,
                    seed=_stable_seed(seed, scenario_id, "oracle-bootstrap"),
                    samples=bootstrap_samples,
                ),
            },
        }
        for row in scenario_rows:
            acceptance_rows.append({
                "scenario_id": scenario_id,
                "policy": row["policy"],
                "replicate": row["replicate"],
                "exact_budget": row["total_work_units"] == total_work_units,
                "exploration_floor": row["exploration_floor_respected"],
                "work_conserved": sum(row["work_by_proposer"].values()) == total_work_units,
            })

    acceptance_passed = all(
        item["exact_budget"] and item["exploration_floor"] and item["work_conserved"]
        for item in acceptance_rows
    )
    return {
        "schema_version": 1,
        "protocol_id": PROTOCOL_ID,
        "policy_id": ALLOCATION_POLICY_ID,
        "question": (
            "Can sequential Beta-Thompson allocation, updated after each "
            "independent validation outcome, improve validated-discovery yield "
            "over fixed equal work allocation under the same total static-work budget?"
        ),
        "scope": (
            "Synthetic stationary Bernoulli reward simulation with three "
            "proposer arms. It validates policy mechanics and paired budget "
            "accounting only; it is not evidence that adaptive allocation "
            "improves actual SCIENTIA-X scientific discoveries."
        ),
        "resource_model": {
            "work_unit_model": "static_ast_nodes_times_training_rows_v1",
            "chunk_work_units": chunk_work_units,
            "total_work_units_per_policy_run": total_work_units,
            "chunks_per_policy_run": total_work_units // chunk_work_units,
            "exploration_chunks_per_proposer_minimum": min_exploration_chunks,
            "explanation": (
                "Each simulated block consumes the same fixed number of static "
                "work units and returns one independently validated binary "
                "discovery outcome. Reward streams are paired by proposer and "
                "replicate across policies."
            ),
        },
        "parameters": {
            "seed": seed,
            "replicates_per_scenario": replicates,
            "scenarios": list(SCENARIOS),
            "policies": ["adaptive_thompson", "fixed_equal", "oracle_known_rates"],
            "proposers": list(PROPOSERS),
            "bootstrap_samples": bootstrap_samples,
            "bootstrap_confidence_level": 0.95,
            "beta_prior": {"alpha": 1.0, "beta": 1.0},
        },
        "scenario_summaries": scenario_summaries,
        "run_results": rows,
        "acceptance": {
            "all_policies_conserve_exact_work_budget": all(
                item["exact_budget"] and item["work_conserved"] for item in acceptance_rows
            ),
            "all_adaptive_runs_respect_exploration_floor": all(
                item["exploration_floor"] for item in acceptance_rows
                if item["policy"] == "adaptive_thompson"
            ),
            "runs_checked": len(acceptance_rows),
            "acceptance_passed": acceptance_passed,
        },
        "interpretation": (
            "Adaptive allocation is not automatically preferred. It should "
            "be retained only if real matched-budget tests show a repeatable "
            "gain across varied scientific tasks without sacrificing discovery "
            "diversity or overfitting validation outcomes."
        ),
    }
