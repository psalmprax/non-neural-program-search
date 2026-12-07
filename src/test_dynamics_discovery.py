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


# ---------------------------------------------------------------------------------------------
# Away from exact data (added 7 December 2026). Every test above uses exact derivatives and exact
# trajectories. These use a predator-prey system with measurement noise, derivatives that depend
# on nothing, noise above the tolerance, and a term that only one batch of data supports.

def _predator_prey(x):
    x = np.atleast_2d(x)
    return np.column_stack([1.0 * x[:, 0] - 0.5 * x[:, 0] * x[:, 1],
                            -0.8 * x[:, 1] + 0.3 * x[:, 0] * x[:, 1]])


def _reference_trajectory(x0, times, substeps=20):
    state = np.asarray(x0, dtype=float)
    states = [state.copy()]
    for left, right in zip(times[:-1], times[1:]):
        step = (right - left) / substeps
        for _ in range(substeps):
            k1 = _predator_prey(state)[0]
            k2 = _predator_prey(state + 0.5 * step * k1)[0]
            k3 = _predator_prey(state + 0.5 * step * k2)[0]
            k4 = _predator_prey(state + step * k3)[0]
            state = state + step / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        states.append(state.copy())
    return np.asarray(states)


def _with_noise(rng, values, level):
    """Gaussian noise with a standard deviation of `level` times the spread of each column."""
    return values + level * np.std(values, axis=0, keepdims=True) * rng.normal(size=values.shape)


def make_noisy_problem(seed, noise, *, null=False):
    rng = np.random.default_rng(seed)

    def sample(count):
        x = rng.uniform(0.5, 3.0, size=(count, 2))
        dx = rng.normal(size=(count, 2)) if null else _with_noise(rng, _predator_prey(x), noise)
        return x, dx

    def trajectories(count):
        times = np.linspace(0.0, 2.0, 41)
        rows = []
        for _ in range(count):
            states = _with_noise(rng, _reference_trajectory(rng.uniform(0.7, 2.5, size=2), times), noise)
            rows.append({"t": times, "x0": states[0], "states": states})
        return rows

    x_train, dx_train = sample(200)
    x_adj, dx_adj = sample(100)
    xa, dxa = sample(120)
    xb, dxb = sample(120)
    return {
        "x_train": x_train, "dx_train": dx_train,
        "x_adjudication": x_adj, "dx_adjudication": dx_adj,
        "stability_splits": [{"x": xa, "dx": dxa}, {"x": xb, "dx": dxb}],
        "trajectories_forward": trajectories(3), "trajectories_replication": trajectories(3),
        "state_names": ["prey", "predator"],
    }                                            # no thresholds given: the adapter's defaults apply


PREDATOR_PREY_TERMS = [[0], [0, 1], [1]]


def _validated_terms(result):
    return sorted(sorted(candidate["payload"]["terms"]) for candidate in result["validated_candidates"])


def _quadratic_adapter():
    return PolynomialDynamicsAdapter(max_degree=2, max_terms=4)


def test_noisy_vector_field_is_validated_without_the_candidates_that_add_a_term_to_it():
    for seed in range(3):
        result = _run(_quadratic_adapter(), make_noisy_problem(seed, 0.01))
        assert _validated_terms(result) == [PREDATOR_PREY_TERMS]
        turned_away = [row["stages"][0]["evidence"] for row in result["assessments"] if row["status"] == "rejected"]
        assert sum("can be removed without losing held-out accuracy" in text for text in turned_away) == 2


def test_exact_vector_field_is_validated_without_the_candidates_that_add_a_term_to_it():
    result = _run(_quadratic_adapter(), make_noisy_problem(0, 0.0))
    assert _validated_terms(result) == [PREDATOR_PREY_TERMS]


def test_noise_above_the_tolerance_validates_no_vector_field():
    for seed in range(3):
        result = _run(_quadratic_adapter(), make_noisy_problem(seed, 0.10))
        assert result["validated_candidates"] == []


def test_derivatives_that_depend_on_nothing_validate_no_vector_field():
    for seed in range(3):
        result = _run(_quadratic_adapter(), make_noisy_problem(seed, 0.0, null=True))
        assert result["validated_candidates"] == []
        assert result["proposed"] == 31


def test_a_term_that_one_batch_of_data_supports_fails_on_the_stability_splits():
    # The training and adjudication derivatives carry a small prey^2 effect; the stability splits
    # do not. The candidate with prey^2 passes adjudication, and its coefficients drift little,
    # so only the term check on the stability splits can stop it.
    problem = make_noisy_problem(5, 0.01)
    for key in ("train", "adjudication"):
        problem[f"dx_{key}"] = problem[f"dx_{key}"].copy()
        problem[f"dx_{key}"][:, 0] += 0.05 * problem[f"x_{key}"][:, 0] ** 2
    result = _run(_quadratic_adapter(), problem)
    assert result["validated_candidates"] == []
    with_square = [row for row in result["assessments"]
                   if row["stages"] and row["stages"][0]["verdict"] == "VALID"]
    assert len(with_square) == 1
    stability = with_square[0]["stages"][1]
    assert stability["stage"] == "stability" and stability["status"] == "failed"
    assert "does not help on an independent split" in stability["evidence"]
    assert "prey*prey (split 1)" in stability["evidence"] and "prey*prey (split 2)" in stability["evidence"]
    assert stability["details"]["max_relative_drift"] <= stability["details"]["threshold"]


def test_term_gain_must_be_a_finite_non_negative_number():
    import pytest
    for bad in (float("nan"), float("inf"), -0.1):
        with pytest.raises(ValueError, match="min_term_rmse_gain"):
            PolynomialDynamicsAdapter(min_term_rmse_gain=bad)
        problem = make_noisy_problem(0, 0.01)
        problem["min_term_rmse_gain"] = bad
        result = _run(_quadratic_adapter(), problem)
        assert result["validated_candidates"] == []
        assert any(row["status"] == "unresolved" and "min_term_rmse_gain" in row["stages"][0]["evidence"]
                   for row in result["assessments"])
