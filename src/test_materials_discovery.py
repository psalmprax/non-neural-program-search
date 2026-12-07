"""Synthetic tests for structure-derived materials property discovery."""
import numpy as np

import scientific_search as S
from materials_discovery import MaterialsStructurePropertyAdapter, _structure_features, _FEATURES


def _make_structures(seed, count):
    return _structures_from(np.random.default_rng(seed), count)


def _structures_from(rng, count):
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


# ---------------------------------------------------------------------------------------------
# Away from exact data (added 7 December 2026). Every test above uses an exact property. These
# use the same relation with measurement noise, a property that depends on nothing, noise above
# the tolerance, and a descriptor that only one batch of data supports.

ATOMIC_NUMBER = _FEATURES.index("mean_atomic_number")
VOLUME = _FEATURES.index("volume_per_atom")


def _noisy_problem(seed, noise, *, null=False, volume_effect_in_first_batch=0.0):
    rng = np.random.default_rng(seed)

    def split(count, volume_effect=0.0):
        structures = _structures_from(rng, count)
        described = np.vstack([_structure_features(row) for row in structures])
        clean = 1.5 + 0.08 * described[:, ATOMIC_NUMBER] + volume_effect * described[:, VOLUME]
        if null:
            return structures, 3.0 + rng.normal(0.0, 0.5, size=count)
        return structures, clean + noise * np.std(clean) * rng.normal(size=count)

    train = split(60, volume_effect_in_first_batch)
    adjudication = split(30, volume_effect_in_first_batch)
    stability_a, stability_b, forward, replication = split(30), split(30), split(30), split(30)
    return {
        "target_unit": "eV",
        "samples_train": train[0], "properties_train": train[1],
        "samples_adjudication": adjudication[0], "properties_adjudication": adjudication[1],
        "stability_splits": [{"structures": stability_a[0], "properties": stability_a[1]},
                             {"structures": stability_b[0], "properties": stability_b[1]}],
        "samples_forward": forward[0], "properties_forward": forward[1],
        "samples_replication": replication[0], "properties_replication": replication[1],
    }                                            # no thresholds given: the adapter's defaults apply


def _wide_run(adapter, problem):
    return S.run_scientific_search(
        adapter, problem, budget=S.ScientificBudget(time_limit_seconds=120, max_candidates=1000))


def test_noisy_property_relation_is_validated_without_the_pairs_that_add_a_descriptor_to_it():
    result = _wide_run(MaterialsStructurePropertyAdapter(max_terms=2), _noisy_problem(0, 0.01))
    validated = [candidate["payload"]["features"] for candidate in result["validated_candidates"]]
    assert ["mean_atomic_number"] in validated
    assert not any(len(features) == 2 and "mean_atomic_number" in features for features in validated)
    turned_away = [row["stages"][0]["evidence"] for row in result["assessments"] if row["status"] == "rejected"]
    assert sum("a descriptor can be removed without losing held-out accuracy" in text for text in turned_away) >= 8


def test_noise_above_the_tolerance_validates_no_property_relation():
    result = _wide_run(MaterialsStructurePropertyAdapter(max_terms=1), _noisy_problem(0, 0.10))
    assert result["validated_candidates"] == []


def test_a_property_that_depends_on_nothing_validates_no_relation():
    result = _wide_run(MaterialsStructurePropertyAdapter(max_terms=1), _noisy_problem(0, 0.0, null=True))
    assert result["validated_candidates"] == []
    assert result["proposed"] == 11


def test_a_descriptor_that_one_batch_of_data_supports_fails_on_the_stability_splits():
    # The training and adjudication properties carry a small volume effect; the stability splits
    # do not. The pair with volume_per_atom passes adjudication and its coefficients drift little,
    # so only the check on the stability splits can stop it. The stages are called directly on
    # that one candidate, which keeps the test short.
    problem = _noisy_problem(5, 0.01, volume_effect_in_first_batch=0.00075)
    adapter = MaterialsStructurePropertyAdapter(max_terms=2)
    budget = S.ScientificBudget(time_limit_seconds=120, max_candidates=1000)
    pair = [candidate for candidate in adapter.propose(problem, budget)
            if candidate.payload["features"] == ["volume_per_atom", "mean_atomic_number"]]
    assert len(pair) == 1
    adjudication = adapter.adjudicate(problem, pair[0], budget)
    assert adjudication.verdict == "VALID"
    assert [row["helps"] for row in adjudication.details["term_support"]] == [True, True]
    stability = adapter.stability(problem, pair[0], budget)
    assert stability.status == "failed"
    assert "volume_per_atom (split 1)" in stability.evidence and "volume_per_atom (split 2)" in stability.evidence
    assert "mean_atomic_number (split" not in stability.evidence
    assert stability.details["max_relative_drift"] <= stability.details["threshold"]


def test_materials_term_gain_must_be_a_finite_non_negative_number():
    import pytest
    for bad in (float("nan"), float("inf"), -0.1):
        with pytest.raises(ValueError, match="min_term_rmse_gain"):
            MaterialsStructurePropertyAdapter(min_term_rmse_gain=bad)
