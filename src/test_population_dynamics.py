"""Synthetic ecological tests for the generalized Lotka-Volterra adapter."""
import numpy as np

import scientific_search as S
from population_dynamics import GeneralizedLotkaVolterraAdapter


GROWTH = np.array([1.0, 0.6])
SELF = np.array([-0.2, -0.1])


def _sample(seed, count):
    rng = np.random.default_rng(seed)
    n = rng.uniform(0.25, 6.0, size=(count, 2))
    dn = n * (GROWTH[None, :] + n * SELF[None, :])
    return n, dn


def _trajectory(initial):
    times = np.linspace(0.0, 1.2, 49)
    values = []
    for index, n0 in enumerate(initial):
        r, a = GROWTH[index], SELF[index]
        carrying = -r / a
        values.append(carrying / (1.0 + (carrying / n0 - 1.0) * np.exp(-r * times)))
    abundance = np.column_stack(values)
    return {"t": times, "n0": abundance[0], "abundances": abundance}


def make_problem(corrupt_forward=False):
    n_train, dn_train = _sample(20, 200)
    n_adj, dn_adj = _sample(21, 100)
    na, dna = _sample(22, 120)
    nb, dnb = _sample(23, 120)
    forward = [_trajectory([0.5, 2.0]), _trajectory([3.2, 1.3])]
    if corrupt_forward:
        forward[0]["abundances"] = forward[0]["abundances"].copy()
        forward[0]["abundances"][-1, 0] += 1.0
    return {
        "population_names": ["prey", "competitor"],
        "n_train": n_train, "dn_train": dn_train,
        "n_adjudication": n_adj, "dn_adjudication": dn_adj,
        "stability_splits": [{"n": na, "dn": dna}, {"n": nb, "dn": dnb}],
        "trajectories_forward": forward,
        "trajectories_replication": [_trajectory([1.1, 4.0]), _trajectory([4.5, 0.6])],
        "interaction_candidates": [(0, 0), (0, 1), (1, 0), (1, 1)],
        "interaction_signs": {"0,0": "negative", "1,1": "negative"},
        "max_normalized_rmse": 1e-8,
        "forward_max_normalized_rmse": 1e-5,
        "replication_max_normalized_rmse": 1e-5,
        "max_coefficient_relative_drift": 1e-8,
    }


def _run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=10, max_candidates=100),
        proposal_space_complete=False,
    )


def test_glv_model_recovers_logistic_interactions_and_nonnegative_rollouts():
    adapter = GeneralizedLotkaVolterraAdapter(max_interactions=2)
    problem = make_problem()
    result = _run(adapter, problem)
    assert result["domain"] == "ecological-population-dynamics"
    assert adapter.last_search_summary["complete"] is True
    assert result["validated_candidates"]
    payload = result["validated_candidates"][0]["payload"]
    assert payload["interactions"] == [[0, 0], [1, 1]]
    assert np.allclose(payload["growth_rates"], GROWTH, atol=1e-8)
    assert np.allclose(payload["interaction_coefficients"], SELF, atol=1e-8)


def test_glv_frozen_trajectory_corruption_blocks_candidate():
    result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=2), make_problem(corrupt_forward=True))
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "rejected-validation" for row in result["assessments"])


def test_glv_extinction_invariance_is_checked_by_independent_referee():
    adapter = GeneralizedLotkaVolterraAdapter(max_interactions=2)
    problem = make_problem()
    problem["n_adjudication"] = np.vstack([problem["n_adjudication"], [0.0, 2.0]])
    problem["dn_adjudication"] = np.vstack([problem["dn_adjudication"], [0.1, 0.0]])
    result = _run(adapter, problem)
    assert result["validated_candidates"] == []
    assert any(row.get("stages", [{}])[0].get("verdict") == "INVALID" for row in result["assessments"])
