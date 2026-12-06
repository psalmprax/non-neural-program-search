import numpy as np
import pytest
from materials_features import _FEATURES, _FEATURE_UNITS, structure_features


def _structure():
    return {
        "species": ["Fe", "O", "O"],
        "fractional_positions": [[0,0,0],[0.5,0.5,0.5],[0.25,0.25,0.25]],
        "lattice": [[4.0,0.0,0.0],[3.8,0.4,0.0],[0.0,0.0,4.0]],
        "oxidation_states": [2,-1,-1],
        "magnetic_moments": [4.1,0.0,0.0],
        "defect_labels": [False,True,False],
        "surface_labels": [True,False,False],
        "phonon_frequencies_thz": [1.0,3.0,5.0],
        "temperature_K": 300.0,"vacancy_concentration":0.05,
    }


def test_advanced_materials_features_add_physical_context_and_coverage():
    values=structure_features(_structure())
    assert len(values)==len(_FEATURES)==len(_FEATURE_UNITS)
    assert np.isfinite(values).all()
    lookup=dict(zip(_FEATURES,values))
    assert lookup["mean_oxidation_state"]==pytest.approx(0.0)
    assert lookup["mean_magnetic_moment_muB"]==pytest.approx(4.1/3)
    assert lookup["defect_site_fraction"]==pytest.approx(1/3)
    assert lookup["surface_site_fraction"]==pytest.approx(1/3)
    assert lookup["mean_phonon_frequency_THz"]==pytest.approx(3.0)
    assert lookup["temperature_K"]==pytest.approx(300.0)


def test_periodic_geometry_is_origin_and_translation_invariant_for_skew_cells():
    structure=_structure()
    shifted=dict(structure)
    shifted["fractional_positions"]=(np.asarray(structure["fractional_positions"])+[0.32,-0.21,0.13])%1.0
    assert np.allclose(structure_features(structure),structure_features(shifted),atol=1e-10)


def test_absent_physical_metadata_is_not_fabricated():
    structure={key:value for key,value in _structure().items() if key not in {
        "oxidation_states","magnetic_moments","defect_labels","surface_labels",
        "phonon_frequencies_thz","temperature_K","vacancy_concentration"}}
    values=dict(zip(_FEATURES,structure_features(structure)))
    assert values["has_oxidation_state_data"]==0
    assert values["has_magnetic_moment_data"]==0
    assert values["has_phonon_data"]==0
    assert values["has_temperature_data"]==0



def test_imaginary_phonon_modes_are_retained_as_instability_evidence():
    structure=_structure()
    structure["phonon_frequencies_thz"]=[-1.0,1.0,3.0]
    values=dict(zip(_FEATURES,structure_features(structure)))
    assert values["min_phonon_frequency_THz"]==pytest.approx(-1.0)
    assert values["imaginary_phonon_mode_fraction"]==pytest.approx(1/3)


def test_partial_site_occupancy_derives_vacancy_concentration():
    structure=_structure()
    structure.pop("vacancy_concentration")
    structure["site_occupancies"]=[1.0,0.5,1.0]
    values=dict(zip(_FEATURES,structure_features(structure)))
    assert values["has_vacancy_concentration_data"]==1
    assert values["vacancy_concentration"]==pytest.approx(1/6)


def test_holdout_geometry_can_be_recomputed_by_independent_ase_neighbor_list():
    pytest.importorskip("ase")
    from materials_features import referee_structure_features
    proposal=structure_features(_structure())
    referee=referee_structure_features(_structure())
    assert np.allclose(proposal,referee,atol=1e-8)
