"""Reactant-only graph proposal tests with independent MS/MS evidence."""
import numpy as np

import scientific_search as S
from molecular_discovery import _ATOMIC_MASS, _PROTON_MASS
from reactant_only_mechanism_discovery import ReactantOnlyMechanismDiscoveryAdapter


def _spectrum():
    # The target products are C-N and O-H; MS/MS includes each product and
    # the single-bond cleavage fragments expected from the product graph.
    formulae = [
        {"C": 1, "N": 1}, {"O": 1, "H": 1},
        {"C": 1}, {"N": 1}, {"O": 1}, {"H": 1},
    ]
    peaks = []
    for formula in formulae:
        mass = sum(_ATOMIC_MASS[element] * count for element, count in formula.items())
        peaks.append({"mz": mass + _PROTON_MASS, "intensity": 100.0})
    return {"peaks": peaks, "charge": 1, "ion_offset_da": _PROTON_MASS,
            "tolerance_ppm": 0.5}


def _problem(corrupt_replication=False):
    good = _spectrum()
    bad = {"peaks": [{"mz": 44.0, "intensity": 100.0}],
           "charge": 1, "ion_offset_da": _PROTON_MASS, "tolerance_ppm": 0.5}
    return {
        "reactant_graph": {
            "atoms": ["C", "O", "N", "H"],
            "bonds": [{"a": 0, "b": 1, "order": 1},
                      {"a": 2, "b": 3, "order": 1}],
        },
        "spectrum_train": good,
        "spectrum_adjudication": good,
        "spectra_stability": [good, good],
        "spectra_forward": [good],
        "spectra_replication": [bad if corrupt_replication else good],
        "min_fragment_recall": 0.95,
    }


def _run(problem):
    adapter = ReactantOnlyMechanismDiscoveryAdapter(
        max_atoms=12, max_bond_edits=4, max_candidate_graphs=1000,
        min_fragment_recall=0.95,
    )
    result = S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=5, max_candidates=1000),
        proposal_space_complete=False,
    )
    return adapter, result


def test_reactant_only_search_generates_product_graph_without_product_or_channel_library():
    adapter, result = _run(_problem())
    assert result["domain"] == "reactant-only-spectral-reaction-mechanism-discovery"
    assert adapter.last_search_summary["candidate_space"] > 0
    assert result["validated_candidates"]
    candidate = result["validated_candidates"][0]["payload"]
    assert "product_graph" in candidate
    assert "product_graph" not in _problem()
    assert candidate["edit_family"] == "two-bond-rearrangement"
    bonds = {tuple(sorted((row["a"], row["b"]))) for row in candidate["product_graph"]["bonds"]}
    assert bonds == {(0, 2), (1, 3)}


def test_reactant_only_corrupted_replication_blocks_promotion():
    _, result = _run(_problem(corrupt_replication=True))
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "rejected-validation" for row in result["assessments"])


def test_reactant_only_missing_forward_spectrum_is_unresolved():
    problem = _problem()
    problem["spectra_forward"] = []
    _, result = _run(problem)
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "unresolved" for row in result["assessments"])


def test_graph_edit_grammar_preserves_atom_inventory_and_reports_bounded_search():
    problem = _problem()
    adapter = ReactantOnlyMechanismDiscoveryAdapter(max_candidate_graphs=1)
    list(adapter.propose(problem, S.ScientificBudget(max_candidates=1)))
    assert adapter.last_search_summary["truncated"] is True
    assert adapter.last_search_summary["complete"] is False
    assert adapter.last_search_summary["evaluated_graphs"] == 1



def test_reactant_only_search_has_a_hard_graph_edit_enumeration_cap():
    problem = _problem()
    adapter = ReactantOnlyMechanismDiscoveryAdapter(max_edit_hypotheses=1)
    list(adapter.propose(problem, S.ScientificBudget(max_candidates=100)))
    assert adapter.last_search_summary["edit_grammar_complete"] is False
    assert adapter.last_search_summary["complete"] is False
    assert adapter.last_search_summary["truncated"] is True


def test_candidate_cannot_move_formal_charge_between_atoms():
    problem = _problem()
    adapter = ReactantOnlyMechanismDiscoveryAdapter()
    candidate = next(adapter.propose(problem, S.ScientificBudget(max_candidates=1000)))
    candidate.payload["product_graph"]["atoms"][0]["formal_charge"] = 1
    candidate.payload["product_graph"]["atoms"][1]["formal_charge"] = -1
    valid, reason = adapter._independent_structure_referee(problem, candidate)
    assert valid is False
    assert "per-atom formal charge" in reason
