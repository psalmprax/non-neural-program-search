"""Spectrum-first fragment formula and neutral-loss discovery tests."""
import numpy as np

import scientific_search as S
from molecular_discovery import _ATOMIC_MASS, _PROTON_MASS
from spectral_discovery import SpectralFormulaDiscoveryAdapter


def _problem(corrupt_forward=False):
    peaks = [
        {"mz": _ATOMIC_MASS["C"] + 4 * _ATOMIC_MASS["H"] + _PROTON_MASS,
         "intensity": 100.0},
        {"mz": _ATOMIC_MASS["C"] + 2 * _ATOMIC_MASS["H"] + _ATOMIC_MASS["O"] + _PROTON_MASS,
         "intensity": 60.0},
    ]
    good = {"peaks": peaks, "charge": 1, "ion_offset_da": _PROTON_MASS,
            "tolerance_ppm": 0.5}
    bad = {"peaks": [{"mz": 44.0, "intensity": 100.0}], "charge": 1,
           "ion_offset_da": _PROTON_MASS, "tolerance_ppm": 0.5}
    return {
        "precursor_formula": {"C": 1, "H": 4, "O": 1},
        "spectrum_train": good,
        "spectrum_adjudication": good,
        "spectra_stability": [good, good],
        "spectra_forward": [bad if corrupt_forward else good],
        "spectra_replication": [good],
        "min_peak_recall": 1.0,
    }


def _run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=5, max_candidates=100),
        proposal_space_complete=False,
    )


def test_spectrum_first_discovery_generates_fragment_and_neutral_loss_formulas():
    adapter = SpectralFormulaDiscoveryAdapter(max_peaks=4)
    result = _run(adapter, _problem())
    assert result["domain"] == "spectrum-first-fragment-formula-discovery"
    assert adapter.last_search_summary["complete"] is True
    assert len(result["validated_candidates"]) == 1
    assignments = result["validated_candidates"][0]["payload"]["assignments"]
    assert {tuple(sorted(row["fragment_formula"].items())) for row in assignments} == {
        (("C", 1), ("H", 4)),
        (("C", 1), ("H", 2), ("O", 1)),
    }
    assert {tuple(sorted(row["neutral_loss_formula"].items())) for row in assignments} == {
        (("O", 1),), (("H", 2),),
    }


def test_spectrum_first_frozen_forward_failure_blocks_promotion():
    result = _run(SpectralFormulaDiscoveryAdapter(), _problem(corrupt_forward=True))
    assert result["validated_candidates"] == []
    assert any(
        any(stage.get("stage") == "forward_test" and stage.get("status") == "failed"
            for stage in row.get("stages", []))
        for row in result["assessments"]
    )


def test_spectrum_first_missing_replication_is_unresolved():
    problem = _problem()
    problem["spectra_replication"] = []
    result = _run(SpectralFormulaDiscoveryAdapter(), problem)
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "unresolved" for row in result["assessments"])


def test_formula_search_budget_reports_truncation():
    problem = _problem()
    # Widen proposal-only tolerance so a peak has multiple precursor-subformula
    # explanations; the bounded assignment search must report truncation.
    problem["spectrum_train"]["tolerance_ppm"] = 100000.0
    adapter = SpectralFormulaDiscoveryAdapter(max_peaks=1, max_formula_assignments=1)
    list(adapter.propose(problem, S.ScientificBudget(max_candidates=1)))
    assert adapter.last_search_summary["complete"] is False
    assert adapter.last_search_summary["evaluated_assignments"] == 1


def test_spectrum_first_rejects_nonpositive_or_unknown_precursor_inventory():
    import pytest
    problem = _problem()
    problem["precursor_formula"] = {"C": -1}
    with pytest.raises(ValueError):
        list(SpectralFormulaDiscoveryAdapter().propose(problem, S.ScientificBudget()))


def test_formula_enumerator_has_a_hard_internal_state_cap():
    problem = _problem()
    adapter = SpectralFormulaDiscoveryAdapter(max_formula_states=1)
    list(adapter.propose(problem, S.ScientificBudget(max_candidates=100)))
    assert adapter.last_search_summary["formula_states_examined"] == 1
    assert adapter.last_search_summary["formula_enumeration_complete"] is False
    assert adapter.last_search_summary["complete"] is False


def test_precursor_formula_size_is_bounded():
    import pytest
    problem = _problem()
    problem["precursor_formula"] = {"C": 129}
    with pytest.raises(ValueError, match="max_precursor_atoms"):
        list(SpectralFormulaDiscoveryAdapter().propose(problem, S.ScientificBudget()))
