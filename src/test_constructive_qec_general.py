from __future__ import annotations

from itertools import combinations

import pytest

from constructive_qec_general import (
    bacon_shor_grid,
    exact_code_capacity_ml,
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
