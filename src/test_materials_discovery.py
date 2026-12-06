"""Synthetic tests for structure-derived materials property discovery."""
import numpy as np

import scientific_search as S
from materials_discovery import MaterialsStructurePropertyAdapter, _structure_features, _FEATURES


def _make_structures(seed, count):
    rng = np.random.default_rng(seed)
    element_pairs = [
        ("Si", "O"), ("Na", "Cl"), ("Mg", "O"), ("Al", "O"), ("Ti", "O"),
        ("Fe", "O"), ("Cu", "O"), ("Ca", "O"), ("Zn", "S"), ("C", "Si"),
        ("K", "Cl"), ("Zr", "O"), ("Ni", "O"), ("Ag", "I"), ("Ba", "O"),
    ]
    rows = []
    for index in range(count):
        left, right = element_pairs[index % len(element_pairs)]
        scale = float(rng.uniform(3.2, 6.8))
        lattice = np.diag([scale, scale * rng.uniform(0.9, 1.1),
                           scale * rng.uniform(0.9, 1.1)])
        rows.append({
            "species": [left, right],
            "fractional_positions": [[0.0, 0.0, 0.0], [0.5, 0.5, 0.5]],
            "lattice": lattice,
            "neighbor_cutoff_angstrom": 3.8,
        })
    return rows


def _properties(structures):
    values = np.vstack([_structure_features(row) for row in structures])
    # Known synthetic relation in eV; no external materials-data claim is made.
    return 1.5 + 0.08 * values[:, _FEATURES.index("mean_atomic_number")]


def _problem(corrupt_forward=False):
    train = _make_structures(1, 45)
    adj = _make_structures(2, 18)
    stab_a = _make_structures(3, 20)
    stab_b = _make_structures(4, 20)
    forward = _make_structures(5, 18)
    replication = _make_structures(6, 18)
    y_forward = _properties(forward)
    if corrupt_forward:
        y_forward = y_forward + 2.0
    return {
        "target_unit": "eV",
        "property_bounds": [0.0, 10.0],
        "samples_train": train, "properties_train": _properties(train),
        "samples_adjudication": adj, "properties_adjudication": _properties(adj),
        "stability_splits": [
            {"structures": stab_a, "properties": _properties(stab_a)},
            {"structures": stab_b, "properties": _properties(stab_b)},
        ],
        "samples_forward": forward, "properties_forward": y_forward,
        "samples_replication": replication, "properties_replication": _properties(replication),
        "max_normalized_rmse": 1e-7,
        "forward_max_normalized_rmse": 1e-7,
        "replication_max_normalized_rmse": 1e-7,
        "max_coefficient_relative_drift": 1e-6,
        "min_uncertainty_coverage": 0.8,
    }


def _run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem,
        budget=S.ScientificBudget(time_limit_seconds=10, max_candidates=100),
        proposal_space_complete=False,
    )


def test_structure_derived_property_equation_is_recovered_with_units_and_uncertainty():
    adapter = MaterialsStructurePropertyAdapter(max_terms=1)
    result = _run(adapter, _problem())
    assert result["domain"] == "materials-structure-property-discovery"
    assert adapter.last_search_summary["complete"] is True
    assert result["validated_candidates"]
    candidates = result["validated_candidates"]
    recovered = [row for row in candidates
                 if "mean_atomic_number" in row["payload"]["features"]]
    assert recovered
    payload = recovered[0]["payload"]
    assert payload["target_unit"] == "eV"
    assert payload["coefficient_units"] == ["eV", "eV"]
    assert payload["feature_units"]["volume_per_atom"] == "angstrom^3/atom"
    assert np.isfinite(payload["coefficient_covariance"]).all()
    assert np.isfinite(payload["residual_std"])
    assert "zscore(mean_atomic_number)" in payload["equation"]


def test_materials_frozen_forward_failure_blocks_promotion():
    result = _run(MaterialsStructurePropertyAdapter(max_terms=1),
                  _problem(corrupt_forward=True))
    assert result["validated_candidates"] == []
    assert any(
        any(stage.get("stage") == "forward_test" and stage.get("status") == "failed"
            for stage in row.get("stages", []))
        for row in result["assessments"]
    )


def test_unknown_elements_and_singular_cells_are_rejected():
    import pytest
    with pytest.raises(ValueError, match="supported element"):
        _structure_features({
            "species": ["Xx"], "fractional_positions": [[0, 0, 0]],
            "lattice": np.eye(3),
        })
    with pytest.raises(ValueError, match="volume"):
        _structure_features({
            "species": ["Si"], "fractional_positions": [[0, 0, 0]],
            "lattice": np.zeros((3, 3)),
        })


def test_missing_replication_is_unresolved_and_not_promoted():
    problem = _problem()
    problem.pop("samples_replication")
    problem.pop("properties_replication")
    result = _run(MaterialsStructurePropertyAdapter(max_terms=1), problem)
    assert result["validated_candidates"] == []
    assert any(row.get("status") == "unresolved" for row in result["assessments"])


def test_missing_target_units_fails_closed_before_search():
    import pytest
    problem = _problem()
    problem.pop("target_unit")
    with pytest.raises(ValueError, match="target_unit"):
        list(MaterialsStructurePropertyAdapter(max_terms=1).propose(
            problem, S.ScientificBudget()
        ))
