"""Independent regression tests for the QEC-X CSS adapter."""
import pytest

from qec_x import (
    build_hypergraph_product,
    css_as_stabilizer_candidate,
    cycle_incidence_matrix,
    evaluate_stabilizer_depolarizing_noise,
    five_qubit_perfect_code,
    evaluate_css_iid_noise,
    gf2_rank,
    make_css_candidate,
    make_stabilizer_candidate,
    QECXScientificAdapter,
    propose_css_candidates,
    propose_stabilizer_candidates,
    run_qec_discovery,
    steane_7_1_3,
    verify_css_code,
    verify_stabilizer_code,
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
    assert any(
        row["code_type"] == "STABILIZER"
        and row["candidate"]["family"] == "five-qubit perfect stabilizer code"
        for row in result["candidates"]
    )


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


def test_five_qubit_non_css_perfect_code_has_exact_parameters():
    candidate = five_qubit_perfect_code()
    result = verify_stabilizer_code(
        candidate["generators"], n_qubits=candidate["n_qubits"]
    )
    assert result["status"] == "VALID"
    assert result["code"]["parameters"] == "[[5,1,3]]"
    assert result["checks"]["stabilizer_rank"] == 4
    assert result["distance"]["distance"] == 3
    assert sum(symbol != "I" for symbol in result["distance"]["witness"]["pauli"]) == 3


def test_general_stabilizer_referee_rejects_anticommuting_generators():
    result = verify_stabilizer_code(["X", "Z"], n_qubits=1)
    assert result["status"] == "INVALID"
    assert result["commutation"]["passed"] is False


def test_general_stabilizer_referee_rejects_identity_generator():
    result = verify_stabilizer_code(["II"], n_qubits=2)
    assert result["status"] == "INVALID"


def test_redundant_generators_do_not_change_general_stabilizer_rank():
    candidate = five_qubit_perfect_code()
    generators = candidate["generators"] + [candidate["generators"][0]]
    result = verify_stabilizer_code(generators, n_qubits=5)
    assert result["status"] == "VALID"
    assert result["code"]["parameters"] == "[[5,1,3]]"
    assert result["checks"]["dependent_generators_removed_by_rank"] == 1


def test_general_stabilizer_distance_budget_exhaustion_abstains():
    candidate = five_qubit_perfect_code()
    result = verify_stabilizer_code(
        candidate["generators"], n_qubits=5, max_states=2
    )
    assert result["status"] == "UNRESOLVED"
    assert result["code"]["d"] is None


def test_css_code_converted_to_general_pauli_representation():
    css = steane_7_1_3()
    stabilizer = css_as_stabilizer_candidate(css)
    result = verify_stabilizer_code(
        stabilizer["generators"], n_qubits=stabilizer["n_qubits"]
    )
    assert result["status"] == "VALID"
    assert result["code"]["parameters"] == "[[7,1,3]]"


def test_exact_depolarizing_ml_decoder_for_uncoded_qubit():
    result = evaluate_stabilizer_depolarizing_noise(
        [], n_qubits=1, p=0.12, max_states=4
    )
    assert result["status"] == "EXACT"
    assert result["logical_failure_probability"] == pytest.approx(0.12)


def test_five_qubit_code_suppresses_iid_depolarizing_data_errors():
    candidate = five_qubit_perfect_code()
    result = evaluate_stabilizer_depolarizing_noise(
        candidate["generators"], n_qubits=5, p=0.01, max_states=4**5
    )
    assert result["status"] == "EXACT"
    assert result["logical_failure_probability"] < 0.01
    assert result["noise_model"]["perfect_syndrome_measurement"] is True


def test_depolarizing_decoder_budget_exhaustion_is_unresolved():
    candidate = five_qubit_perfect_code()
    result = evaluate_stabilizer_depolarizing_noise(
        candidate["generators"], n_qubits=5, p=0.01, max_states=4**5 - 1
    )
    assert result["status"] == "UNRESOLVED"
    assert result["logical_failure_probability"] is None


def test_general_stabilizer_digest_is_invariant_to_generator_order_and_redundancy():
    candidate = five_qubit_perfect_code()
    reordered = make_stabilizer_candidate(
        list(reversed(candidate["generators"])) + [candidate["generators"][0]],
        n_qubits=5,
    )
    assert candidate["candidate_id"] == reordered["candidate_id"]


def test_stabilizer_proposer_includes_non_css_reference_code():
    candidates = propose_stabilizer_candidates(max_qubits=7)
    assert any(candidate["family"] == "five-qubit perfect stabilizer code"
               for candidate in candidates)
    assert all(candidate["n_qubits"] <= 7 for candidate in candidates)


def test_general_stabilizer_input_validation():
    with pytest.raises(ValueError):
        make_stabilizer_candidate(["AB"], n_qubits=2)
    with pytest.raises(ValueError):
        make_stabilizer_candidate(["X"], n_qubits=2)


def test_full_discovery_path_runs_general_stabilizer_referee_without_promotion():
    result = run_qec_discovery(max_qubits=7, time_limit_seconds=10.0)
    five = [
        row for row in result["candidates"]
        if row["candidate"]["family"] == "five-qubit perfect stabilizer code"
    ]
    assert len(five) == 1
    assert five[0]["mathematical_referee"]["code"]["parameters"] == "[[5,1,3]]"
    assert result["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert five[0]["promotion_status"] == "NOT_PROMOTED"


def test_phase_aware_referee_rejects_dependent_generators_whose_product_is_minus_identity():
    # XX and ZZ commute, as does YY, but XX * ZZ * YY = -I.
    result = verify_stabilizer_code(["XX", "ZZ", "YY"], n_qubits=2)
    assert result["status"] == "INVALID"
    assert "-I" in result["reason"]


def test_phase_aware_referee_accepts_consistent_redundant_generators():
    result = verify_stabilizer_code(["XX", "ZZ", "XX"], n_qubits=2)
    assert result["status"] == "VALID"
    assert result["checks"]["stabilizer_rank"] == 2
    assert result["checks"]["dependent_generators_removed_by_rank"] == 1


def test_phase_conflicting_stabilizer_is_rejected_by_exact_decoder():
    with pytest.raises(ValueError):
        evaluate_stabilizer_depolarizing_noise(
            ["XX", "ZZ", "YY"], n_qubits=2, p=0.01, max_states=16
        )


def test_stabilizer_referee_rejects_nan_time_budget():
    with pytest.raises(ValueError):
        verify_stabilizer_code(
            five_qubit_perfect_code()["generators"],
            n_qubits=5,
            time_limit_seconds=float("nan"),
        )


def test_stabilizer_proposer_digest_and_referee_agree_for_permuted_checks():
    candidate = five_qubit_perfect_code()
    reversed_candidate = list(reversed(candidate["generators"]))
    original = verify_stabilizer_code(candidate["generators"], n_qubits=5)
    permuted = verify_stabilizer_code(reversed_candidate, n_qubits=5)
    assert original["evidence"]["candidate_digest"] == permuted["evidence"]["candidate_digest"]
    assert original["code"]["parameters"] == permuted["code"]["parameters"]


def test_qec_x_uses_shared_nnps_scientific_search_and_abstains_without_forward_evidence():
    from nnps import System
    from scientific_search import ScientificBudget

    adapter = QECXScientificAdapter(
        max_qubits=5,
        max_distance_states=100_000,
        candidate_time_limit_seconds=5.0,
    )
    result = System(log=lambda _message: None).scientific_search(
        adapter,
        {"max_qubits": 5},
        budget=ScientificBudget(time_limit_seconds=10.0, max_candidates=1),
    )
    assert result["domain"] == "qec-x"
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert result["validated_candidate_ids"] == []
    assert result["assessments"][0]["stages"][0]["verdict"] == "VALID"
    assert result["assessments"][0]["stages"][1]["status"] == "passed"
    assert result["assessments"][0]["stages"][2]["status"] == "unresolved"
