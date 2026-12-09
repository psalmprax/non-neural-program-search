from __future__ import annotations

import pytest

from constructive_qec import (
    build_product_universe,
    exact_code_capacity_ml,
    search_product_profiles,
    verify_product_code,
)


def _brute_axis_failure(matrix, p, axis):
    """Independent full-error enumeration for a small irregular BBS instance."""
    import constructive_qec as cq
    alg = cq._algebra(matrix)
    n = alg["n"]
    if axis == "X":
        gauge, checks = alg["gx_basis"], alg["sz"]
    else:
        gauge, checks = alg["gz_basis"], alg["sx"]
    grouped = {}
    for error in range(1 << n):
        syndrome = sum(cq._parity(error & h) << i for i, h in enumerate(checks))
        coset = cq._reduce(error, gauge)
        weight = error.bit_count()
        probability = p**weight * (1-p)**(n-weight)
        grouped[(syndrome, coset)] = grouped.get((syndrome, coset), 0.0) + probability
    totals, maxima = {}, {}
    for (syndrome, _coset), probability in grouped.items():
        totals[syndrome] = totals.get(syndrome, 0.0) + probability
        maxima[syndrome] = max(maxima.get(syndrome, 0.0), probability)
    return sum(totals[s] - maxima[s] for s in totals)


def test_product_universe_constructs_binary_inner_product_matrix():
    assert build_product_universe([1, 2, 3], [1, 2, 3], 2) == (
        (1, 0, 1), (0, 1, 1), (1, 1, 0),
    )


def test_exact_ml_matches_full_error_enumeration_on_irregular_small_code():
    matrix = ((1, 1, 0), (1, 0, 1), (0, 1, 1))
    report = exact_code_capacity_ml(matrix, 0.07, 0.04)
    assert report["p_logical_x"] == pytest.approx(_brute_axis_failure(matrix, 0.07, "X"), abs=1e-14)
    assert report["p_logical_z"] == pytest.approx(_brute_axis_failure(matrix, 0.04, "Z"), abs=1e-14)


def test_rectangular_bacon_shor_is_recovered_as_control():
    matrix = tuple(tuple(1 for _ in range(4)) for _ in range(4))
    result = verify_product_code(matrix, max_weight=4)
    assert result["status"] == "EXACT"
    assert (result["n_physical"], result["k_logical"], result["d_x"], result["d_z"]) == (16, 1, 4, 4)
    assert result["gauge_qubits"] == 9


def test_candidate_search_finds_exact_asymmetric_40_qubit_code():
    result = search_product_profiles(
        k=3, d_x=5, d_z=4, max_rows=10, max_cols=7,
        max_physical_qubits=40, p_x=1e-3, p_z=1e-4, verify_top=1,
    )
    candidate = result["best_candidate"]
    assert result["status"] == "CANDIDATES_VERIFIED"
    assert candidate is not None
    cert = candidate["verification"]
    assert (cert["n_physical"], cert["k_logical"], cert["d_x"], cert["d_z"]) == (40, 3, 5, 4)
    assert cert["gauge_qubits"] == 26
    assert cert["gauge_rank"] == 63 and cert["center_rank"] == 11
    assert candidate["noise"]["p_logical_total"] < 1e-5
    assert cert["novelty_status"] == "UNASSESSED"


def test_invalid_profiles_and_noise_are_rejected():
    with pytest.raises(ValueError):
        build_product_universe([1, 0], [1, 2], 2)
    with pytest.raises(ValueError):
        exact_code_capacity_ml(((1, 1), (1, 0)), 0.7, 0.01)

def test_asymmetric_noise_search_finds_32_qubit_d5_d3_candidate():
    result = search_product_profiles(
        k=3, d_x=5, d_z=3, max_rows=10, max_cols=7,
        max_physical_qubits=35, p_x=1e-3, p_z=1e-4, verify_top=1,
    )
    candidate = result["best_candidate"]
    assert result["status"] == "CANDIDATES_VERIFIED"
    assert result["profile_pairs_considered"] == 7938
    assert result["feasible_candidates"] == 427
    assert candidate is not None
    cert = candidate["verification"]
    assert (cert["n_physical"], cert["k_logical"], cert["d_x"], cert["d_z"]) == (32, 3, 5, 3)
    assert cert["gauge_qubits"] == 19
    assert cert["gauge_rank"] == 48 and cert["center_rank"] == 10
    assert candidate["noise"]["p_logical_total"] == pytest.approx(5.6605426002054315e-6, rel=1e-12)


def test_bounded_28_qubit_d4_d3_search_reproduces_exact_failure():
    result = search_product_profiles(
        k=3,
        d_x=4,
        d_z=3,
        max_rows=10,
        max_cols=7,
        max_physical_qubits=28,
        p_x=1e-3,
        p_z=1e-4,
        verify_top=1,
    )
    candidate = result["best_candidate"]
    assert result["status"] == "CANDIDATES_VERIFIED"
    assert result["profile_pairs_considered"] == 257580
    assert result["feasible_candidates"] == 1002
    assert candidate is not None
    assert candidate["n_physical"] == 28
    assert candidate["verification"]["k_logical"] == 3
    assert candidate["verification"]["d_x"] == 4
    assert candidate["verification"]["d_z"] == 3
    assert candidate["noise"]["p_logical_total"] == pytest.approx(
        5.7525925573e-5, rel=1e-9, abs=1e-14
    )
