"""Synthetic chemical kinetics tests with independent elemental checks."""
import numpy as np

import scientific_search as S
from reaction_network_discovery import MassActionReactionNetworkAdapter


RATE = 0.7


def _sample(seed, count):
    rng = np.random.default_rng(seed)
    a = rng.uniform(0.2, 2.0, count)
    b = rng.uniform(0.1, 1.5, count)
    c = np.column_stack([a, b])
    dc = np.column_stack([-RATE * a, RATE * a])
    return c, dc


def _trajectories(initials):
    times = np.linspace(0.0, 2.0, 41)
    rows = []
    for a0, b0 in initials:
        a = a0 * np.exp(-RATE * times)
        b = b0 + a0 - a
        concentrations = np.column_stack([a, b])
        rows.append({"t": times, "c0": concentrations[0], "concentrations": concentrations})
    return rows


def make_problem(corrupt_replication=False):
    c_train, dc_train = _sample(10, 160)
    c_adj, dc_adj = _sample(11, 80)
    ca, dca = _sample(12, 100)
    cb, dcb = _sample(13, 100)
    reactions = [
        {"reactants": {"A": 1}, "products": {"B": 1}},
        {"reactants": {"A": 1}, "products": {"B": 2}},  # element imbalance: must be rejected
    ]
    replication = _trajectories([(1.6, 0.2), (0.8, 0.7)])
    if corrupt_replication:
        replication[0]["concentrations"] = replication[0]["concentrations"].copy()
        replication[0]["concentrations"][-1, 1] += 0.3
    return {
        "species_names": ["A", "B"],
        "element_matrix": [[1, 1]],
        "reaction_candidates": reactions,
        "c_train": c_train, "dc_train": dc_train,
        "c_adjudication": c_adj, "dc_adjudication": dc_adj,
        "stability_splits": [{"c": ca, "dc": dca}, {"c": cb, "dc": dcb}],
        "trajectories_forward": _trajectories([(1.9, 0.1), (0.6, 0.9)]),
        "trajectories_replication": replication,
        "max_normalized_rmse": 1e-8,
        "forward_max_normalized_rmse": 2e-5,
        "replication_max_normalized_rmse": 2e-5,
        "max_rate_relative_drift": 1e-8,
        "conservation_tolerance": 1e-9,
    }


def _run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=10, max_candidates=100),
        proposal_space_complete=False,
    )


def test_mass_action_a_to_b_is_found_and_atom_balance_is_enforced():
    adapter = MassActionReactionNetworkAdapter(max_reactions=2)
    problem = make_problem()
    result = _run(adapter, problem)
    assert result["domain"] == "chemical-mass-action-network-discovery"
    assert adapter.last_search_summary["rejected_unbalanced_reactions"] == 1
    assert adapter.last_search_summary["complete"] is True
    assert result["validated_candidates"]
    payload = result["validated_candidates"][0]["payload"]
    assert payload["reactions"][0]["stoichiometry"] == [-1, 1]
    assert abs(payload["rate_constants"][0] - RATE) < 1e-8


def test_mass_action_replication_failure_prevents_promotion():
    result = _run(MassActionReactionNetworkAdapter(max_reactions=1), make_problem(corrupt_replication=True))
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "rejected-validation" for row in result["assessments"])


def test_unbalanced_only_reaction_library_cannot_produce_a_candidate():
    adapter = MassActionReactionNetworkAdapter(max_reactions=1)
    problem = make_problem()
    problem["reaction_candidates"] = [problem["reaction_candidates"][1]]
    result = _run(adapter, problem)
    assert adapter.last_search_summary["rejected_unbalanced_reactions"] == 1
    assert result["validated_candidates"] == []
    # The bounded reaction grammar cannot support a global negative claim.
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"


def test_missing_chemical_forward_trajectories_is_unresolved():
    adapter = MassActionReactionNetworkAdapter(max_reactions=1)
    problem = make_problem()
    problem["trajectories_forward"] = []
    result = _run(adapter, problem)
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "unresolved" for row in result["assessments"])


# ---------------------------------------------------------------------------------------------
# Away from exact data (added 7 December 2026). Every test above uses exact derivatives. These
# use the chain A -> B -> C with measurement noise, derivatives that depend on nothing, noise
# above the tolerance, data from an open system, and a reaction that only one batch supports.

FIRST, SECOND = 0.7, 0.4
CHAIN_LIBRARY = [
    {"reactants": {"A": 1}, "products": {"B": 1}}, {"reactants": {"B": 1}, "products": {"C": 1}},
    {"reactants": {"A": 1}, "products": {"C": 1}}, {"reactants": {"B": 1}, "products": {"A": 1}},
    {"reactants": {"C": 1}, "products": {"B": 1}}, {"reactants": {"A": 1, "B": 1}, "products": {"C": 2}},
    {"reactants": {"A": 1}, "products": {"B": 2}},   # creates matter: must never enter a candidate
]
CHAIN = sorted([([1, 0, 0], [0, 1, 0]), ([0, 1, 0], [0, 0, 1])])     # A -> B and B -> C


def _chain(c, back=0.0):
    c = np.atleast_2d(c)
    first, second, reverse = FIRST * c[:, 0], SECOND * c[:, 1], back * c[:, 2]
    return np.column_stack([-first, first - second + reverse, second - reverse])


def _chain_trajectory(c0, times, substeps=20):
    state = np.asarray(c0, dtype=float)
    states = [state.copy()]
    for left, right in zip(times[:-1], times[1:]):
        step = (right - left) / substeps
        for _ in range(substeps):
            k1 = _chain(state)[0]
            k2 = _chain(state + 0.5 * step * k1)[0]
            k3 = _chain(state + 0.5 * step * k2)[0]
            k4 = _chain(state + step * k3)[0]
            state = state + step / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        states.append(state.copy())
    return np.asarray(states)


def _with_noise(rng, values, level):
    """Gaussian noise with a standard deviation of `level` times the spread of each column."""
    return values + level * np.std(values, axis=0, keepdims=True) * rng.normal(size=values.shape)


def make_noisy_problem(seed, noise, *, null=False):
    rng = np.random.default_rng(seed)

    def sample(count):
        c = rng.uniform(0.1, 2.0, size=(count, 3))
        dc = rng.normal(0.0, 0.3, size=(count, 3)) if null else _with_noise(rng, _chain(c), noise)
        return c, dc

    def trajectories(count):
        times = np.linspace(0.0, 2.0, 41)
        rows = []
        for _ in range(count):
            measured = _with_noise(rng, _chain_trajectory(rng.uniform(0.3, 2.0, size=3), times), noise)
            measured = np.maximum(measured, 0.0)
            rows.append({"t": times, "c0": measured[0], "concentrations": measured})
        return rows

    c_train, dc_train = sample(200)
    c_adj, dc_adj = sample(100)
    ca, dca = sample(120)
    cb, dcb = sample(120)
    return {
        "species_names": ["A", "B", "C"], "element_matrix": [[1, 1, 1]],
        "reaction_candidates": CHAIN_LIBRARY,
        "c_train": c_train, "dc_train": dc_train,
        "c_adjudication": c_adj, "dc_adjudication": dc_adj,
        "stability_splits": [{"c": ca, "dc": dca}, {"c": cb, "dc": dcb}],
        "trajectories_forward": trajectories(3), "trajectories_replication": trajectories(3),
    }                                            # no thresholds given: the adapter's defaults apply


def _validated_networks(result):
    return [sorted((r["reactants"], r["products"]) for r in candidate["payload"]["reactions"])
            for candidate in result["validated_candidates"]]


def _adjudications(result):
    return [row["stages"][0] for row in result["assessments"] if row["stages"]]


def test_noisy_network_is_validated_alone_with_the_default_tolerances():
    # Before 7 December 2026 the adapter required the measured derivatives to conserve the
    # elements to 1e-9, so any noise at all left it with nothing validated.
    for seed in range(3):
        adapter = MassActionReactionNetworkAdapter(max_reactions=3)
        result = _run(adapter, make_noisy_problem(seed, 0.01))
        assert _validated_networks(result) == [CHAIN]
        assert adapter.last_search_summary["rejected_unbalanced_reactions"] == 1
        details = _adjudications(result)[0]["details"]
        assert 0.003 < details["normalised_observed_element_imbalance"] < 0.03
        assert details["max_normalized_element_imbalance"] == 0.03
        assert details["conservation_tolerance"] == 1e-9


def test_exact_network_is_validated_without_the_networks_that_add_a_reaction_to_it():
    result = _run(MassActionReactionNetworkAdapter(max_reactions=3), make_noisy_problem(0, 0.0))
    assert _validated_networks(result) == [CHAIN]
    assert any("a reaction can be removed without losing held-out accuracy" in stage["evidence"]
               for stage in _adjudications(result))


def test_noise_above_the_tolerance_validates_no_network():
    for seed in range(3):
        result = _run(MassActionReactionNetworkAdapter(max_reactions=3), make_noisy_problem(seed, 0.10))
        assert result["validated_candidates"] == []


def test_derivatives_that_depend_on_nothing_validate_no_network():
    for seed in range(3):
        result = _run(MassActionReactionNetworkAdapter(max_reactions=3), make_noisy_problem(seed, 0.0, null=True))
        assert result["validated_candidates"] == []


def test_data_from_an_open_system_are_refused_for_every_candidate():
    # C also leaves the vessel. The sum of the three derivatives is then far from zero, and no
    # network of balanced reactions may be validated on such data, whatever its residual.
    problem = make_noisy_problem(0, 0.01)
    for key in ("train", "adjudication"):
        problem[f"dc_{key}"] = problem[f"dc_{key}"].copy()
        problem[f"dc_{key}"][:, 2] -= 0.3 * problem[f"c_{key}"][:, 2]
    problem["max_normalized_rmse"] = 10.0        # even with the residual test switched off ...
    problem["max_normalized_element_imbalance"] = 0.03   # ... as long as the data limit is kept
    result = _run(MassActionReactionNetworkAdapter(max_reactions=3), problem)
    assert result["validated_candidates"] == []
    stages = _adjudications(result)
    assert stages and all(stage["verdict"] == "INVALID" for stage in stages)
    assert all("do not conserve the elements" in stage["evidence"] for stage in stages)
    assert all(stage["details"]["normalised_observed_element_imbalance"] > 0.2 for stage in stages)


def test_the_data_limit_is_its_own_setting_and_does_not_loosen_the_balance_of_reactions():
    import pytest
    # A limit of zero refuses the noisy data outright ...
    problem = make_noisy_problem(0, 0.01)
    problem["max_normalized_element_imbalance"] = 0.0
    assert _run(MassActionReactionNetworkAdapter(max_reactions=3), problem)["validated_candidates"] == []
    # ... and a very loose one still keeps the reaction that creates matter out of every candidate.
    adapter = MassActionReactionNetworkAdapter(max_reactions=3, max_normalized_element_imbalance=100.0)
    result = _run(adapter, make_noisy_problem(0, 0.01))
    assert adapter.last_search_summary["rejected_unbalanced_reactions"] == 1
    assert _validated_networks(result) == [CHAIN]
    for bad in (float("nan"), float("inf"), -1.0):
        with pytest.raises(ValueError, match="max_normalized_element_imbalance"):
            MassActionReactionNetworkAdapter(max_normalized_element_imbalance=bad)
        with pytest.raises(ValueError, match="min_term_rmse_gain"):
            MassActionReactionNetworkAdapter(min_term_rmse_gain=bad)


def test_a_reaction_that_one_batch_of_data_supports_fails_on_the_stability_splits():
    # In the training and adjudication data C slowly turns back into B; in the stability splits
    # it does not. The network with C -> B passes adjudication and its rates drift little.
    rng = np.random.default_rng(11)
    problem = make_noisy_problem(5, 0.01)
    for key in ("train", "adjudication"):
        c = problem[f"c_{key}"]
        problem[f"dc_{key}"] = _with_noise(rng, _chain(c, back=0.08), 0.01)
    result = _run(MassActionReactionNetworkAdapter(max_reactions=3), problem)
    assert result["validated_candidates"] == []
    passed = [row for row in result["assessments"] if row["stages"] and row["stages"][0]["verdict"] == "VALID"]
    assert len(passed) == 1
    stability = passed[0]["stages"][1]
    assert stability["stage"] == "stability" and stability["status"] == "failed"
    assert "C -> B (split 1)" in stability["evidence"] and "C -> B (split 2)" in stability["evidence"]
    assert stability["details"]["max_relative_drift"] <= stability["details"]["threshold"]
