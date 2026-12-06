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
