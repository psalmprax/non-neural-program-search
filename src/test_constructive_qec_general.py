from __future__ import annotations

from itertools import combinations

import pytest

from constructive_qec_general import (
    bacon_shor_grid,
    compare_css_subsystem_codes_under_qubit_permutation,
    exact_code_capacity_ml,
    listed_15_3_3_puncture_reference,
    puncture_css_subsystem,
    rotated_toric_4x4_reference,
    search_random_two_body_subsystem_codes,
    search_random_css_stabilizer_codes,
    verify_css_subsystem,
)


def _span(rows):
    values = {0}
    for row in rows:
        values |= {value ^ int(row) for value in tuple(values)}
    return tuple(sorted(values))


def _independent_sector_failure(n, checks, gauge_rows, p):
    gauge = _span(gauge_rows)
    masses = {}
    for error in range(1 << n):
        syndrome = tuple((error & check).bit_count() & 1 for check in checks)
        logical_class = min(error ^ member for member in gauge)
        probability = p ** error.bit_count() * (1.0 - p) ** (n - error.bit_count())
        key = (syndrome, logical_class)
        masses[key] = masses.get(key, 0.0) + probability
    totals, maxima = {}, {}
    for (syndrome, _logical_class), mass in masses.items():
        totals[syndrome] = totals.get(syndrome, 0.0) + mass
        maxima[syndrome] = max(maxima.get(syndrome, 0.0), mass)
    return sum(totals[key] - maxima[key] for key in totals)


def test_bacon_shor_three_by_three_is_recovered_as_exact_control():
    gx, gz, n = bacon_shor_grid(3, 3)
    report = verify_css_subsystem(gx, gz, n)
    assert report["status"] == "EXACT_ALGEBRA"
    assert (report["n"], report["k"], report["gauge_qubits"]) == (9, 1, 4)
    assert (report["d_x"], report["d_z"]) == (3, 3)
    assert (report["rank_gx"], report["rank_gz"]) == (6, 6)
    assert (report["rank_center_x"], report["rank_center_z"]) == (2, 2)


def test_exact_subsystem_ml_matches_independent_full_error_enumeration():
    gx, gz, n = bacon_shor_grid(3, 3)
    px, pz = 0.031, 0.017
    report = exact_code_capacity_ml(gx, gz, n, px, pz)
    cert = verify_css_subsystem(gx, gz, n)
    expected_x = _independent_sector_failure(n, cert["center_z"], gx, px)
    expected_z = _independent_sector_failure(n, cert["center_x"], gz, pz)
    expected_total = expected_x + expected_z - expected_x * expected_z
    assert report["p_logical_x"] == pytest.approx(expected_x, abs=1e-14)
    assert report["p_logical_z"] == pytest.approx(expected_z, abs=1e-14)
    assert report["p_logical_total"] == pytest.approx(expected_total, abs=1e-14)


def test_zero_noise_has_zero_logical_failure():
    gx, gz, n = bacon_shor_grid(3, 3)
    report = exact_code_capacity_ml(gx, gz, n, 0.0, 0.0)
    assert report["p_logical_total"] == 0.0


def test_random_two_body_search_is_seed_reproducible_and_auditable():
    kwargs = dict(
        n=9, k_target=1, trials=8, seed=20261207,
        p_x=0.01, p_z=0.005, min_d_x=2, min_d_z=2,
        gauge_generator_counts=(4, 5, 6),
    )
    first = search_random_two_body_subsystem_codes(**kwargs)
    second = search_random_two_body_subsystem_codes(**kwargs)
    assert first == second
    assert first["trials"] == 8
    assert first["gauge_generator_counts"] == [4, 5, 6]
    if first["best_candidate"] is not None:
        candidate = first["best_candidate"]
        cert = verify_css_subsystem(candidate["gx_rows"], candidate["gz_rows"], 9)
        assert cert["k"] == 1
        assert cert["d_x"] >= 2 and cert["d_z"] >= 2


def test_invalid_gauge_rows_are_rejected():
    with pytest.raises(ValueError):
        verify_css_subsystem((0,), (1,), 3)
    with pytest.raises(ValueError):
        verify_css_subsystem((1 << 4,), (1,), 3)


def test_random_orthogonal_css_stabilizer_search_is_seed_reproducible():
    kwargs = dict(
        n=9, k_target=1, trials=8, seed=20261208,
        p_x=0.01, p_z=0.005, min_d_x=2, min_d_z=2,
        rank_splits=((4, 4),),
    )
    first = search_random_css_stabilizer_codes(**kwargs)
    second = search_random_css_stabilizer_codes(**kwargs)
    assert first == second
    assert first["trials"] == 8
    assert first["rank_splits"] == [[4, 4]]
    if first["best_candidate"] is not None:
        candidate = first["best_candidate"]
        cert = verify_css_subsystem(candidate["gx_rows"], candidate["gz_rows"], 9)
        assert cert["k"] == 1
        assert cert["gauge_qubits"] == 0
        assert cert["d_x"] >= 2 and cert["d_z"] >= 2


def test_css_puncture_preserves_commutation_and_derives_15_3_3_candidate():
    from constructive_qec_general import (
        puncture_css_subsystem,
        rotated_toric_4x4_reference,
    )

    gx, gz, n = rotated_toric_4x4_reference()
    parent = verify_css_subsystem(gx, gz, n)
    assert (parent["n"], parent["k"], parent["d_x"], parent["d_z"]) == (16, 2, 4, 4)

    child = puncture_css_subsystem(gx, gz, n, qubit=0)
    cert = child["verification"]
    assert child["status"] == "PUNCTURED_AND_VERIFIED"
    assert child["operation"] == "CSS_ROWSPACE_PUNCTURE"
    assert child["punctured_qubit"] == 0
    assert (child["n"], cert["k"], cert["d_x"], cert["d_z"]) == (15, 3, 3, 3)
    assert len(child["gx_rows"]) == 6
    assert len(child["gz_rows"]) == 6


def test_puncture_calculus_finds_and_exactly_scores_target_code():
    from constructive_qec_general import (
        rotated_toric_4x4_reference,
        search_css_puncture_calculus,
    )

    gx, gz, n = rotated_toric_4x4_reference()
    result = search_css_puncture_calculus(
        gx, gz, n,
        target_n=15,
        k_target=3,
        min_d_x=3,
        min_d_z=3,
        p_x=1e-3,
        p_z=1e-4,
        max_nodes=64,
    )
    assert result["status"] == "CANDIDATES_FOUND"
    assert result["target_states_evaluated"] > 0
    assert result["candidates_examined"] > 0
    best = result["best_candidate"]
    assert best["verification"]["k"] == 3
    assert (best["verification"]["d_x"], best["verification"]["d_z"]) == (3, 3)
    assert best["noise"]["decoder"] == "exact_maximum_likelihood_over_gauge_cosets"
    assert best["novelty_status"] == "UNASSESSED"
    public_gx, public_gz, public_n = listed_15_3_3_puncture_reference()
    equivalence = compare_css_subsystem_codes_under_qubit_permutation(
        best["gx_rows"], best["gz_rows"], public_gx, public_gz, public_n
    )
    assert equivalence["status"] == "EQUIVALENT"
    assert equivalence["not_a_novelty_certificate"] is True


def test_listed_15q_puncture_reference_is_exactly_verified_by_gf2_enumeration():
    from constructive_qec_general import listed_15_3_3_puncture_reference

    gx, gz, n = listed_15_3_3_puncture_reference()
    cert = verify_css_subsystem(gx, gz, n)
    assert (cert["n"], cert["k"], cert["gauge_qubits"]) == (15, 3, 0)
    assert (cert["d_x"], cert["d_z"], cert["distance"]) == (3, 3, 3)


def test_puncture_rejects_bad_coordinate_and_accepts_one_empty_axis():
    from constructive_qec_general import puncture_css_subsystem

    with pytest.raises(ValueError):
        puncture_css_subsystem((0b11,), (0b11,), 2, qubit=2)

    # A CSS code with only Z checks is valid; puncturing a qubit that all checks
    # avoid must still produce a mathematically well-defined child.
    result = puncture_css_subsystem((), (0b011,), 3, qubit=2)
    assert result["n"] == 2
    assert result["verification"]["k"] == 1

def _permute_mask(mask, permutation):
    return sum(
        1 << permutation[qubit]
        for qubit in range(len(permutation))
        if (int(mask) >> qubit) & 1
    )


def test_code_equivalence_is_independent_of_generator_basis_and_physical_order():
    gx, gz, n = rotated_toric_4x4_reference()
    source = verify_css_subsystem(gx, gz, n, compute_distances=False)
    # Apply invertible row operations, then a nontrivial physical-qubit permutation.
    x_basis = list(source["gauge_x_basis"])
    z_basis = list(source["gauge_z_basis"])
    x_basis[0] ^= x_basis[1]
    z_basis[0] ^= z_basis[1]
    permutation = tuple((5 * qubit + 3) % n for qubit in range(n))
    target_x = tuple(_permute_mask(row, permutation) for row in x_basis)
    target_z = tuple(_permute_mask(row, permutation) for row in z_basis)

    result = compare_css_subsystem_codes_under_qubit_permutation(
        gx, gz, target_x, target_z, n
    )
    assert result["status"] == "EQUIVALENT"
    assert sorted(result["source_to_target_qubit_permutation"]) == list(range(n))
    assert "independent GF(2) row-space check" in result["method"]
    assert result["not_a_novelty_certificate"] is True


def test_code_equivalence_rejects_different_subsystem_parameters():
    source_x, source_z, n = bacon_shor_grid(3, 3)
    target_x, target_z = (0b000000111,), (0b000111000,)
    result = compare_css_subsystem_codes_under_qubit_permutation(
        source_x, source_z, target_x, target_z, n
    )
    assert result["status"] == "NOT_EQUIVALENT"
    assert "dimensions or X/Z row-space ranks differ" in result["reason"]


def test_code_equivalence_abstains_when_incidence_graph_exceeds_budget():
    gx, gz, n = bacon_shor_grid(3, 3)
    result = compare_css_subsystem_codes_under_qubit_permutation(
        gx, gz, gx, gz, n, max_codewords=8
    )
    assert result["status"] == "UNRESOLVED"
    assert result["required_codewords"] > result["max_codewords"]


def test_punctured_candidate_is_compared_to_the_listed_15q_reference():
    parent_x, parent_z, parent_n = rotated_toric_4x4_reference()
    punctured = puncture_css_subsystem(parent_x, parent_z, parent_n, qubit=0)
    public_x, public_z, public_n = listed_15_3_3_puncture_reference()
    assert punctured["n"] == public_n == 15
    result = compare_css_subsystem_codes_under_qubit_permutation(
        punctured["gx_rows"], punctured["gz_rows"],
        public_x, public_z, public_n,
    )
    assert result["status"] in ("EQUIVALENT", "NOT_EQUIVALENT")
    assert result["not_a_novelty_certificate"] is True

