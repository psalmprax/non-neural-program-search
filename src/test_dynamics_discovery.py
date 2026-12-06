"""Synthetic tests for vector-field discovery and true trajectory holdouts."""
import numpy as np

import scientific_search as S
from dynamics_discovery import PolynomialDynamicsAdapter


def _states(seed, count):
    rng = np.random.default_rng(seed)
    theta = rng.uniform(-np.pi, np.pi, count)
    x = np.column_stack([np.cos(theta), -np.sin(theta)])
    dx = np.column_stack([x[:, 1], -x[:, 0]])
    return x, dx


def _trajectories(phases):
    times = np.linspace(0.0, 1.5, 31)
    rows = []
    for phase in phases:
        states = np.column_stack([np.cos(times + phase), -np.sin(times + phase)])
        rows.append({"t": times, "x0": states[0], "states": states})
    return rows


def make_problem(corrupt_forward=False, omit_replication=False):
    x_train, dx_train = _states(1, 200)
    x_adj, dx_adj = _states(2, 100)
    xa, dxa = _states(3, 120)
    xb, dxb = _states(4, 120)
    forward = _trajectories([0.13, 1.1])
    if corrupt_forward:
        forward[0]["states"] = forward[0]["states"].copy()
        forward[0]["states"][-1, 0] += 0.5
    replication = _trajectories([0.7, 2.2])
    problem = {
        "x_train": x_train, "dx_train": dx_train,
        "x_adjudication": x_adj, "dx_adjudication": dx_adj,
        "stability_splits": [{"x": xa, "dx": dxa}, {"x": xb, "dx": dxb}],
        "trajectories_forward": forward,
        "state_names": ["position", "velocity"],
        "max_normalized_rmse": 1e-8,
        "forward_max_normalized_rmse": 2e-6,
        "replication_max_normalized_rmse": 2e-6,
        "max_coefficient_relative_drift": 1e-8,
    }
    problem["trajectories_replication"] = [] if omit_replication else replication
    return problem


def _run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=10, max_candidates=100),
        proposal_space_complete=False,
    )


def test_harmonic_oscillator_vector_field_passes_derivative_and_rollout_gates():
    adapter = PolynomialDynamicsAdapter(max_degree=1, max_terms=2)
    result = _run(adapter, make_problem())
    assert result["domain"] == "dynamical-systems-discovery"
    assert adapter.last_search_summary["complete"] is True
    assert result["validated_candidates"]
    assert all(len(row["stages"]) == 4 for row in result["assessments"] if row["status"] == "validated")
    payload = result["validated_candidates"][0]["payload"]
    assert sorted(payload["terms"]) == [[0], [1]]


def test_bad_frozen_trajectory_blocks_dynamics_candidate():
    result = _run(PolynomialDynamicsAdapter(max_degree=1, max_terms=2), make_problem(corrupt_forward=True))
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "rejected-validation" for row in result["assessments"])


def test_missing_trajectory_replication_is_unresolved():
    result = _run(PolynomialDynamicsAdapter(max_degree=1, max_terms=2), make_problem(omit_replication=True))
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "unresolved" for row in result["assessments"])


def test_truncated_dynamics_basis_is_never_reported_complete():
    x, dx = _states(9, 100)
    adapter = PolynomialDynamicsAdapter(max_degree=3, max_terms=2, max_basis_terms=2)
    list(adapter.propose({"x_train": x, "dx_train": dx}, S.ScientificBudget(max_candidates=100)))
    assert adapter.last_search_summary["basis_truncated"] is True
    assert adapter.last_search_summary["complete"] is False
