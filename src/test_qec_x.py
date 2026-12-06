"""Independent regression tests for the QEC-X CSS adapter."""
import pytest

from qec_x import (
    build_hypergraph_product,
    cycle_incidence_matrix,
    evaluate_css_iid_noise,
    gf2_rank,
    make_css_candidate,
    propose_css_candidates,
    run_qec_discovery,
    steane_7_1_3,
    verify_css_code,
)


def test_gf2_rank_and_steane_css_parameters():
    assert gf2_rank([0b011, 0b110, 0b101], 3) == 2
    candidate = steane_7_1_3()
    result = verify_css_code(candidate["hx"], candidate["hz"], n_qubits=7)
    assert result["status"] == "VALID"
    assert result["commutation"]["passed"] is True
    assert result["checks"]["rank_hx"] == 3
    assert result["checks"]["rank_hz"] == 3
    assert result["code"]["parameters"] == "[[7,1,3]]"
    assert result["distance"]["x"]["distance"] == 3
    assert result["distance"]["z"]["distance"] == 3


def test_hypergraph_product_cycle_code_has_expected_small_parameters():
    cycle = cycle_incidence_matrix(3)
    candidate = build_hypergraph_product(
        cycle, 3, cycle, 3, family="test cycle HGP"
    )
    result = verify_css_code(
        candidate["hx"], candidate["hz"], n_qubits=candidate["n_qubits"]
    )
    assert result["status"] == "VALID"
    assert result["code"]["parameters"] == "[[18,2,3]]"


def test_css_commutation_failure_is_invalid_not_a_distance_claim():
    result = verify_css_code([0b1], [0b1], n_qubits=1)
    assert result["status"] == "INVALID"
    assert result["commutation"]["passed"] is False
    assert result["code"]["d"] is None


def test_dependent_check_rows_do_not_overcount_encoded_qubits():
    candidate = make_css_candidate(
        [0b011, 0b110, 0b101, 0b101],
        [],
        n_qubits=3,
    )
    result = verify_css_code(candidate["hx"], candidate["hz"], n_qubits=3)
    assert result["status"] == "VALID"
    assert result["checks"]["rank_hx"] == 2
    assert result["code"]["k"] == 1
    assert result["code"]["d"] == 1


def test_exact_distance_budget_exhaustion_abstains():
    candidate = steane_7_1_3()
    result = verify_css_code(
        candidate["hx"], candidate["hz"], n_qubits=7, max_states=2
    )
    assert result["status"] == "UNRESOLVED"
    assert result["distance"]["status"] == "UNRESOLVED"
    assert result["code"]["d"] is None


def test_zero_logical_qubit_code_has_no_claimed_distance():
    result = verify_css_code([0b1], [], n_qubits=1)
    assert result["status"] == "VALID"
    assert result["code"]["k"] == 0
    assert result["code"]["d"] is None
    assert result["distance"]["status"] == "NOT_APPLICABLE"


def test_exact_ml_decoder_matches_one_qubit_uncoded_baseline():
    result = evaluate_css_iid_noise(
        [], [], n_qubits=1, p_x=0.1, p_z=0.1, max_states=2
    )
    assert result["status"] == "EXACT"
    assert result["x_error_channel"]["logical_failure_probability"] == pytest.approx(0.1)
    assert result["z_error_channel"]["logical_failure_probability"] == pytest.approx(0.1)
    assert result["logical_failure_probability"] == pytest.approx(0.19)


def test_exact_ml_decoder_shows_steane_suppression_in_small_iid_noise_case():
    candidate = steane_7_1_3()
    result = evaluate_css_iid_noise(
        candidate["hx"], candidate["hz"], n_qubits=7,
        p_x=0.01, p_z=0.01, max_states=128,
    )
    assert result["status"] == "EXACT"
    assert result["logical_failure_probability"] < 0.01
    assert result["noise_model"]["perfect_syndrome_measurement"] is True


def test_noise_decoder_budget_exhaustion_is_unresolved():
    candidate = steane_7_1_3()
    result = evaluate_css_iid_noise(
        candidate["hx"], candidate["hz"], n_qubits=7,
        p_x=0.01, p_z=0.01, max_states=64,
    )
    assert result["status"] == "UNRESOLVED"
    assert result["logical_failure_probability"] is None


def test_candidate_library_is_bounded_and_never_claims_unique_discovery():
    candidates = propose_css_candidates(max_qubits=10)
    assert candidates
    assert all(candidate["n_qubits"] <= 10 for candidate in candidates)
    result = run_qec_discovery(max_qubits=10, time_limit_seconds=10.0)
    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert result["unique_support"] is False
    assert result["search"]["proposal_space_complete"] is False
    assert all(row["promotion_status"] == "NOT_PROMOTED" for row in result["candidates"])


def test_candidate_digest_is_stable_for_same_css_matrices():
    first = make_css_candidate([0b11], [0b00], n_qubits=2)
    second = make_css_candidate([0b11], [0b00], n_qubits=2)
    assert first["candidate_id"] == second["candidate_id"]


@pytest.mark.parametrize(
    "hx,hz,n",
    [
        ([-1], [], 2),
        ([0b100], [], 2),
        ([True], [], 2),
    ],
)
def test_invalid_binary_check_masks_are_rejected(hx, hz, n):
    with pytest.raises(ValueError):
        verify_css_code(hx, hz, n_qubits=n)


def test_hypergraph_product_rejects_empty_or_bad_dimension_inputs():
    with pytest.raises(ValueError):
        build_hypergraph_product([], 2, [0b11], 2)
    with pytest.raises(ValueError):
        build_hypergraph_product([0b100], 2, [0b11], 2)


def test_noise_probability_out_of_range_is_rejected():
    candidate = steane_7_1_3()
    with pytest.raises(ValueError):
        evaluate_css_iid_noise(
            candidate["hx"], candidate["hz"], n_qubits=7,
            p_x=0.6, p_z=0.01, max_states=128,
        )


def test_discovery_rejects_nonpositive_search_budget():
    with pytest.raises(ValueError):
        run_qec_discovery(max_qubits=10, time_limit_seconds=0)


def test_all_bounded_generated_candidates_satisfy_css_commutation_independently():
    for candidate in propose_css_candidates(max_qubits=18):
        for x_row in candidate["hx"]:
            for z_row in candidate["hz"]:
                assert (x_row & z_row).bit_count() % 2 == 0
