"""Graph-derived reaction mechanism proposal and spectral-referee tests."""
import numpy as np

import scientific_search as S
from molecular_discovery import MolecularReactionDiscoveryAdapter, _ATOMIC_MASS, _PROTON_MASS


def _problem(*, corrupt_forward=False):
    reactant = {
        "atoms": ["C", "C", "O"],
        "bonds": [{"a": 0, "b": 1, "order": 1}, {"a": 1, "b": 2, "order": 1}],
    }
    product = {
        "atoms": ["C", "O", "C"],
        "bonds": [{"a": 0, "b": 1, "order": 1}, {"a": 1, "b": 2, "order": 1}],
    }
    peaks = [
        {"mz": _ATOMIC_MASS["C"] + _PROTON_MASS, "intensity": 100.0},
        {"mz": _ATOMIC_MASS["C"] + _ATOMIC_MASS["O"] + _PROTON_MASS, "intensity": 60.0},
    ]
    good = {"peaks": peaks, "charge": 1, "ion_offset_da": _PROTON_MASS, "tolerance_ppm": 0.5}
    bad = {"peaks": [{"mz": 44.0, "intensity": 100}], "charge": 1,
           "ion_offset_da": _PROTON_MASS, "tolerance_ppm": 0.5}
    return {
        "reactant_graph": reactant, "product_graph": product,
        "spectrum_adjudication": good,
        "spectra_stability": [good, good],
        "spectra_forward": [bad if corrupt_forward else good],
        "spectra_replication": [good],
        "min_fragment_recall": 1.0,
    }


def _run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=5, max_candidates=100),
        proposal_space_complete=False,
    )


def test_reaction_hypotheses_are_derived_from_graphs_without_reaction_library():
    adapter = MolecularReactionDiscoveryAdapter(max_bond_edits=2)
    result = _run(adapter, _problem())
    assert result["domain"] == "molecular-graph-reaction-discovery"
    assert adapter.last_search_summary["complete"] is True
    assert adapter.last_search_summary["total_element_compatible_atom_mappings"] == 2
    assert len(result["validated_candidates"]) == 2
    for candidate in result["validated_candidates"]:
        payload = candidate["payload"]
        assert len(payload["atom_mapping_product_to_reactant"]) == 3
        assert {edit["kind"] for edit in payload["bond_edits"]} == {"formed", "broken"}
        assert payload["step_model"].startswith("single-step")


def test_spectral_forward_failure_blocks_graph_mechanism_promotion():
    result = _run(MolecularReactionDiscoveryAdapter(max_bond_edits=2),
                  _problem(corrupt_forward=True))
    assert result["validated_candidates"] == []
    assert any(
        any(stage.get("stage") == "forward_test" and stage.get("status") == "failed"
            for stage in row.get("stages", []))
        for row in result["assessments"]
    )


def test_atom_mapping_budget_is_reported_as_incomplete():
    adapter = MolecularReactionDiscoveryAdapter(max_atom_mappings=1, max_bond_edits=2)
    result = _run(adapter, _problem())
    assert adapter.last_search_summary["mappings_examined"] == 1
    assert adapter.last_search_summary["complete"] is False
    assert result["adapter_supports_unique"] is False


def test_missing_spectral_replication_is_unresolved():
    problem = _problem()
    problem["spectra_replication"] = []
    result = _run(MolecularReactionDiscoveryAdapter(max_bond_edits=2), problem)
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "unresolved" for row in result["assessments"])


def test_nonconserving_atom_inventory_is_rejected_before_proposal():
    import pytest
    problem = _problem()
    problem["product_graph"] = {
        "atoms": ["C", "O"],
        "bonds": [{"a": 0, "b": 1, "order": 1}],
    }
    adapter = MolecularReactionDiscoveryAdapter()
    with pytest.raises(ValueError, match="atom mapping"):
        list(adapter.propose(problem, S.ScientificBudget()))


def test_total_formal_charge_must_be_conserved_for_single_graph_transformations():
    import pytest
    problem = _problem()
    problem["reactant_graph"]["atoms"][0] = {"element": "C", "formal_charge": 1}
    with pytest.raises(ValueError, match="formal-charge"):
        list(MolecularReactionDiscoveryAdapter().propose(problem, S.ScientificBudget()))
