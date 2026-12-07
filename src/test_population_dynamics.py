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


# ---------------------------------------------------------------------------------------------
# Away from exact data (added 7 December 2026). Every test above uses exact derivatives. These
# use two competing populations with measurement noise, derivatives that depend on nothing,
# noise above the tolerance, and an interaction that only one batch of data supports.

RATES = np.array([1.0, 0.6])
EFFECTS = np.array([[-0.2, -0.05], [0.0, -0.1]])       # EFFECTS[target, source]
COMPETITION = [[0, 0], [0, 1], [1, 1]]


def _competition(n, first_on_second=0.0):
    n = np.atleast_2d(n)
    effects = EFFECTS.copy()
    effects[1, 0] = first_on_second
    return n * (RATES[None, :] + n @ effects.T)


def _competition_trajectory(n0, times, substeps=20):
    state = np.asarray(n0, dtype=float)
    states = [state.copy()]
    for left, right in zip(times[:-1], times[1:]):
        step = (right - left) / substeps
        for _ in range(substeps):
            k1 = _competition(state)[0]
            k2 = _competition(state + 0.5 * step * k1)[0]
            k3 = _competition(state + 0.5 * step * k2)[0]
            k4 = _competition(state + step * k3)[0]
            state = state + step / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        states.append(state.copy())
    return np.asarray(states)


def _with_noise(rng, values, level):
    """Gaussian noise with a standard deviation of `level` times the spread of each column."""
    return values + level * np.std(values, axis=0, keepdims=True) * rng.normal(size=values.shape)


def make_noisy_problem(seed, noise, *, null=False):
    rng = np.random.default_rng(seed)

    def sample(count):
        n = rng.uniform(0.25, 6.0, size=(count, 2))
        dn = rng.normal(size=(count, 2)) if null else _with_noise(rng, _competition(n), noise)
        return n, dn

    def trajectories(count):
        times = np.linspace(0.0, 1.2, 49)
        rows = []
        for _ in range(count):
            measured = _with_noise(rng, _competition_trajectory(rng.uniform(0.5, 5.0, size=2), times), noise)
            measured = np.maximum(measured, 0.0)
            rows.append({"t": times, "n0": measured[0], "abundances": measured})
        return rows

    n_train, dn_train = sample(200)
    n_adj, dn_adj = sample(100)
    na, dna = sample(120)
    nb, dnb = sample(120)
    return {
        "population_names": ["first", "second"],
        "n_train": n_train, "dn_train": dn_train,
        "n_adjudication": n_adj, "dn_adjudication": dn_adj,
        "stability_splits": [{"n": na, "dn": dna}, {"n": nb, "dn": dnb}],
        "trajectories_forward": trajectories(3), "trajectories_replication": trajectories(3),
        "interaction_candidates": [(0, 0), (0, 1), (1, 0), (1, 1)],
    }                                            # no thresholds given: the adapter's defaults apply


def _validated_graphs(result):
    return [sorted(candidate["payload"]["interactions"]) for candidate in result["validated_candidates"]]


def test_noisy_interaction_graph_is_validated_without_the_graph_that_adds_an_interaction_to_it():
    for seed in range(3):
        result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=4), make_noisy_problem(seed, 0.01))
        assert _validated_graphs(result) == [COMPETITION]
        turned_away = [row["stages"][0]["evidence"] for row in result["assessments"] if row["status"] == "rejected"]
        assert any("an interaction can be removed without losing held-out accuracy: first on second" in text
                   for text in turned_away)


def test_noise_above_the_tolerance_validates_no_interaction_graph():
    for seed in range(3):
        result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=4), make_noisy_problem(seed, 0.10))
        assert result["validated_candidates"] == []


def test_derivatives_that_depend_on_nothing_validate_no_interaction_graph():
    for seed in range(3):
        result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=4),
                      make_noisy_problem(seed, 0.0, null=True))
        assert result["validated_candidates"] == []
        assert result["proposed"] == 16


def test_an_interaction_that_one_batch_of_data_supports_fails_on_the_stability_splits():
    # In the training and adjudication data the first population helps the second a little; in
    # the stability splits it does not. The graph with that interaction passes adjudication and
    # its coefficients drift little, so only the check on the stability splits can stop it.
    rng = np.random.default_rng(11)
    problem = make_noisy_problem(5, 0.01)
    for key in ("train", "adjudication"):
        problem[f"dn_{key}"] = _with_noise(rng, _competition(problem[f"n_{key}"], first_on_second=0.02), 0.01)
    result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=4), problem)
    assert result["validated_candidates"] == []
    passed = [row for row in result["assessments"] if row["stages"] and row["stages"][0]["verdict"] == "VALID"]
    assert len(passed) == 1
    stability = passed[0]["stages"][1]
    assert stability["stage"] == "stability" and stability["status"] == "failed"
    assert "first on second (split 1)" in stability["evidence"]
    assert "first on second (split 2)" in stability["evidence"]
    assert stability["details"]["max_relative_drift"] <= stability["details"]["threshold"]


def test_population_term_gain_must_be_a_finite_non_negative_number():
    import pytest
    for bad in (float("nan"), float("inf"), -0.1):
        with pytest.raises(ValueError, match="min_term_rmse_gain"):
            GeneralizedLotkaVolterraAdapter(min_term_rmse_gain=bad)


def test_samples_of_an_absent_population_need_the_boundary_tolerance_raised_when_rates_are_noisy():
    # Left as designed, and written down here. Where a population is absent its measured rate of
    # change must be zero to within boundary_tolerance (1e-9 unless set). With noisy rates the
    # adapter therefore proposes nothing until the caller says how much noise to allow.
    rng = np.random.default_rng(900)
    problem = make_noisy_problem(0, 0.01)
    for key, count in (("train", 20), ("adjudication", 10)):
        absent = np.column_stack([np.zeros(count), rng.uniform(0.25, 6.0, size=count)])
        rates = _competition(absent) + 0.01 * np.std(problem[f"dn_{key}"], axis=0, keepdims=True) * rng.normal(size=(count, 2))
        problem[f"n_{key}"] = np.vstack([problem[f"n_{key}"], absent])
        problem[f"dn_{key}"] = np.vstack([problem[f"dn_{key}"], rates])
    result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=4), problem)
    assert result["proposed"] == 0 and result["validated_candidates"] == []
    problem["boundary_tolerance"] = 0.05
    result = _run(GeneralizedLotkaVolterraAdapter(max_interactions=4), problem)
    assert _validated_graphs(result) == [COMPETITION]
