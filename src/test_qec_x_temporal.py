import pytest

from qec_x_advanced import CircuitNoiseModel, bacon_shor_3x3, bacon_shor_subsystem
from qec_x_temporal import (
    QECXTemporalScientificAdapter,
    _all_detector_bits,
    _is_gauge_equivalent,
    build_subsystem_extraction_circuit,
    build_temporal_detector_error_model,
    decode_temporal_detector_bp_osd,
    exact_ml_decoder_table,
    run_frozen_subsystem_comparison,
    run_subsystem_circuit_monte_carlo,
    subsystem_bare_logical_operators,
    subsystem_case_manifest_digest,
    subsystem_center_generators,
    verify_extraction_circuit,
)
from scientific_search import ScientificBudget, ScientificCandidate


def test_bacon_shor_centre_compiles_to_four_css_checks():
    candidate = bacon_shor_3x3()
    checks = subsystem_center_generators(candidate["gauge_generators"], n_qubits=9)
    assert len(checks) == 4
    assert all(len(check) == 9 and len(set(check) - {"I"}) in (1,) for check in checks)
    assert all(sum(symbol != "I" for symbol in check) == 6 for check in checks)


def test_repeated_extraction_circuit_has_time_resolved_detectors_and_explicit_locations():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=3
    )
    assert extraction["n_ancilla_qubits"] == 4
    assert len(extraction["measurements"]) == 12
    assert len(extraction["detectors"]) == 12
    assert sum(operation["op"] in ("MZ", "MX") for operation in extraction["circuit"]) == 12
    assert any(operation["op"] == "IDLE" for operation in extraction["circuit"])
    assert all(operation["op"] in {"H", "S", "CX", "IDLE", "R0", "R+", "MZ", "MX", "CORRELATED_PAULI"}
               for operation in extraction["circuit"])


def test_repeated_extraction_detects_a_data_x_error_in_z_checks():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    from qec_x_advanced import simulate_circuit_level_noise
    sampled = simulate_circuit_level_noise(
        extraction["circuit"], n_qubits=extraction["n_total_qubits"],
        noise=CircuitNoiseModel(), seed=10, initial_paulis={0: "X"},
        detectors=extraction["detectors"],
    )
    assert any(sampled["detector_events"].values())


def test_temporal_dem_fault_injection_builds_spacetime_signatures():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction, noise=CircuitNoiseModel(measurement_flip=0.01)
    )
    assert dem["status"] == "BUILT"
    # 2 rounds x 4 checks, plus one final detector per check (ideal readout).
    assert dem["detector_count"] == 12
    assert dem["fault_event_count"] == 8
    assert all(len(event["detector_signature"]) == 12 for event in dem["fault_events"])
    # A measurement flip fires exactly two detectors of its check: its own
    # round and the next one, or the final detector for the last round.
    assert all(sum(event["detector_signature"]) == 2 for event in dem["fault_events"])
    assert all(event["observable_mask"] == 0 for event in dem["fault_events"])


def test_temporal_dem_abstains_when_leakage_requires_a_decoder_not_yet_supported():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction, noise=CircuitNoiseModel(leakage_rate=0.01)
    )
    assert dem["status"] == "UNRESOLVED"
    assert "leakage" in dem["reason"]


def test_temporal_bp_osd_decodes_heterogeneous_fault_priors():
    # The first variable flips both detectors; the second explains detector 0 only.
    matrix = [0b11, 0b01]
    decoded = decode_temporal_detector_bp_osd(
        matrix, [1, 1], [0.01, 0.2], osd_order=2
    )
    assert decoded["status"] == "DECODED"
    mask = decoded["correction_mask"]
    assert [((mask & row).bit_count() & 1) for row in matrix] == [1, 1]


def test_temporal_bp_osd_abstains_on_inconsistent_detector_record():
    decoded = decode_temporal_detector_bp_osd([0b01, 0b01], [0, 1], [0.1])
    assert decoded["status"] == "NO_SOLUTION"


def test_repeated_round_circuit_monte_carlo_runs_and_reports_uncertainty():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=5,
        noise=CircuitNoiseModel(measurement_flip=0.01),
        seed=123, decoder="BP_OSD", osd_order=1, osd_window=8,
    )
    assert result["status"] == "COMPLETED"
    assert result["shots"] == 5
    assert 0 <= result["logical_failure_rate"] <= 1
    assert result["wilson_95_interval"][0] <= result["logical_failure_rate"]
    assert result["wilson_95_interval"][1] >= result["logical_failure_rate"]


def test_subsystem_circuit_loop_refuses_to_score_undecoded_leakage():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=2,
        noise=CircuitNoiseModel(leakage_rate=0.001), seed=3,
    )
    assert result["status"] == "UNRESOLVED"
    assert "leakage" in result["reason"]


def test_frozen_subsystem_manifest_detects_configuration_change():
    candidate = bacon_shor_3x3()
    noise = CircuitNoiseModel(measurement_flip=0.01)
    digest = subsystem_case_manifest_digest(
        candidate, candidate, case_id="bacon-shor-control",
        baseline_reference="frozen-reference-v1", rounds=2, shots=3,
        noise=noise, decoder="BP_OSD", seed=9,
    )
    assert len(digest) == 64
    flagged_digest = subsystem_case_manifest_digest(
        candidate, candidate, case_id="bacon-shor-control",
        baseline_reference="frozen-reference-v1", rounds=2, shots=3,
        noise=noise, decoder="BP_OSD", seed=9, flag_mode="staggered",
    )
    assert len(flagged_digest) == 64
    assert flagged_digest != digest
    noisy_terminal_digest = subsystem_case_manifest_digest(
        candidate, candidate, case_id="bacon-shor-control",
        baseline_reference="frozen-reference-v1", rounds=2, shots=3,
        noise=noise, decoder="BP_OSD", seed=9,
        final_readout_mode="noisy_stabilizer_round",
    )
    assert noisy_terminal_digest != digest
    result = run_frozen_subsystem_comparison(
        candidate, candidate, case_id="bacon-shor-control",
        baseline_reference="frozen-reference-v1", rounds=2, shots=3,
        noise=noise, decoder="BP_OSD", seed=9,
        frozen_manifest_sha256="0" * 64,
    )
    assert result["status"] == "UNRESOLVED"
    assert result["computed_manifest_sha256"] == digest


def test_frozen_subsystem_comparison_refuses_false_size_match():
    candidate = bacon_shor_3x3()
    other = bacon_shor_subsystem(2, 3)
    noise = CircuitNoiseModel()
    digest = subsystem_case_manifest_digest(
        candidate, other, case_id="size-mismatch",
        baseline_reference="frozen-ref", rounds=2, shots=2,
        noise=noise, decoder="BP_OSD", seed=4,
    )
    result = run_frozen_subsystem_comparison(
        candidate, other, case_id="size-mismatch",
        baseline_reference="frozen-ref", rounds=2, shots=2,
        noise=noise, decoder="BP_OSD", seed=4,
        frozen_manifest_sha256=digest,
    )
    assert result["status"] == "UNRESOLVED"


def test_temporal_adapter_keeps_forward_gate_unresolved_without_frozen_case():
    candidate = bacon_shor_3x3()
    adapter = QECXTemporalScientificAdapter(max_qubits=9)
    scientific_candidate = ScientificCandidate(
        candidate_id=f"subsystem-{candidate['candidate_id']}",
        payload={"code_type": "SUBSYSTEM", "candidate": candidate},
        proposer="test",
    )
    evidence = adapter.forward_test(
        {}, scientific_candidate, ScientificBudget(time_limit_seconds=10, max_candidates=5)
    )
    assert evidence.stage == "forward_test"
    assert evidence.status == "unresolved"



def test_temporal_dem_expands_two_qubit_depolarizing_faults_at_every_cnot():
    candidate = bacon_shor_3x3()
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=9, rounds=2
    )
    dem = build_temporal_detector_error_model(
        extraction, noise=CircuitNoiseModel(two_qubit_depolarizing=0.001)
    )
    cnot_count = sum(operation["op"] == "CX" for operation in extraction["circuit"])
    assert dem["status"] == "BUILT"
    assert dem["fault_event_count"] == cnot_count * 15
    assert all(event["event_group"].startswith("location-") for event in dem["fault_events"])
    assert any(event["data_pauli"] != "I" * 9 for event in dem["fault_events"])


def test_temporal_loop_maps_and_decodes_deterministic_measurement_faults():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=2,
        noise=CircuitNoiseModel(measurement_flip=1.0),
        seed=17, decoder="BP_OSD", osd_order=1, osd_window=8,
    )
    assert result["status"] == "COMPLETED"
    assert result["sampled_fault_events"] == 16
    assert result["logical_failures"] == 0


# ---------------------------------------------------------------------------
# Version 0.3.0: adds explicitly versioned noisy terminal stabilizer extraction.
# ---------------------------------------------------------------------------

_FULL_NOISE = dict(two_qubit_depolarizing=1e-3, measurement_flip=1e-3,
                   reset_error=1e-3, idle_depolarizing=1e-3)


def _extraction(rows, columns, rounds=2):
    candidate = bacon_shor_subsystem(rows, columns)
    return candidate, build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=candidate["n_qubits"], rounds=rounds
    )


@pytest.mark.parametrize("shape", [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4)])
def test_every_measurement_pulls_back_to_its_declared_check(shape):
    _candidate, extraction = _extraction(*shape)
    assert extraction["validity"]["status"] == "VALID"
    report = verify_extraction_circuit(extraction)
    assert report["status"] == "VALID" and report["violations"] == []
    assert report["measurements_checked"] == 2 * len(extraction["stabilizer_generators"])


def test_operator_check_rejects_a_z_check_gate_moved_in_front_of_an_x_check_gate():
    # This is the fault of version 0.1.0: X-type and Z-type checks mixed in one
    # block, so that a helper qubit's outcome depends on another helper's state.
    _candidate, extraction = _extraction(3, 3)
    n = extraction["n_data_qubits"]
    circuit = [dict(op) for op in extraction["circuit"]]
    first_cx = next(i for i, op in enumerate(circuit) if op["op"] == "CX")
    first_z_cx = next(i for i, op in enumerate(circuit) if op["op"] == "CX" and op["qubits"][1] >= n)
    assert circuit[first_cx]["qubits"][0] >= n           # an X-check gate: helper is the control
    circuit.insert(first_cx, circuit.pop(first_z_cx))
    report = verify_extraction_circuit({**extraction, "circuit": circuit})
    assert report["status"] == "INVALID"
    assert any("reset" in violation for violation in report["violations"])


@pytest.mark.parametrize("shape", [(2, 3), (3, 3)])
def test_one_noiseless_round_reads_plus_one_on_a_state_in_the_code_space(shape):
    # Independent of the Pauli-frame simulator: an exact state-vector run.
    # Version 0.1.0 gave probability 0.5 for every check of these two codes.
    np = pytest.importorskip("numpy")
    _candidate, extraction = _extraction(*shape)
    n, total = extraction["n_data_qubits"], extraction["n_total_qubits"]
    dim = 1 << total
    index = np.arange(dim)

    def apply_pauli(state, pauli):
        out = state.copy()
        for qubit, symbol in enumerate(pauli):
            bit = (index >> qubit) & 1
            if symbol == "X":
                out = out[index ^ (1 << qubit)]
            elif symbol == "Z":
                out = out * (1 - 2 * bit)
        return out

    def hadamard(state, qubit):
        bit = (index >> qubit) & 1
        return (state[index & ~(1 << qubit)] + (1 - 2 * bit) * state[index | (1 << qubit)]) / np.sqrt(2)

    rng = np.random.default_rng(3)
    state = np.zeros(dim, dtype=complex)
    state[: 1 << n] = rng.normal(size=1 << n) + 1j * rng.normal(size=1 << n)
    for check in extraction["stabilizer_generators"]:
        state = (state + apply_pauli(state, check)) / 2
    state /= np.linalg.norm(state)

    seen = {}
    for operation in extraction["circuit"]:
        name, qubits = operation["op"], operation["qubits"]
        if name == "CX":
            control, target = qubits
            flip = ((index >> control) & 1) == 1
            new = state.copy()
            new[flip] = state[index[flip] ^ (1 << target)]
            state = new
        elif name == "R+":                       # helpers start in |0>, so |+> is one Hadamard
            state = hadamard(state, qubits[0])
        elif name in ("MZ", "MX"):
            if not operation["measurement_id"].startswith("r0."):
                break
            view = hadamard(state, qubits[0]) if name == "MX" else state
            seen[operation["measurement_id"]] = float(
                np.sum(np.abs(view[((index >> qubits[0]) & 1) == 0]) ** 2))
    assert len(seen) == len(extraction["stabilizer_generators"])
    assert all(abs(probability - 1.0) < 1e-9 for probability in seen.values())


def test_each_check_keeps_a_hook_aware_qubit_order():
    _candidate, extraction = _extraction(3, 3)
    schedule = extraction["schedule"]
    assert schedule["blocks"] == ["X", "Z"]
    assert schedule["hook_weight_modulo_gauge"] == [1, 1, 1, 1]
    n = extraction["n_data_qubits"]
    visited = {}
    for operation in extraction["circuit"]:
        if operation["op"] == "CX":
            helper, data = max(operation["qubits"]), min(operation["qubits"])
            visited.setdefault(helper - n, []).append(data)
    for check, order in enumerate(schedule["check_qubit_order"]):
        assert visited[check] == order * extraction["rounds"]
    # Z-type checks on two rows visit their qubits column by column, so the
    # qubits still to come always pair up into gauge operators.
    assert schedule["check_qubit_order"][2] == [0, 6, 1, 7, 2, 8]


def test_bare_logical_operators_commute_with_the_gauge_group_and_are_not_stabilizers():
    candidate = bacon_shor_3x3()
    logicals = subsystem_bare_logical_operators(candidate["gauge_generators"], n_qubits=9)
    assert len(logicals) == 2                     # one logical qubit
    for logical in logicals:
        for generator in candidate["gauge_generators"]:
            anticommute = sum(a != "I" and b != "I" and a != b for a, b in zip(logical, generator)) % 2
            assert anticommute == 0
        assert not _is_gauge_equivalent(logical, candidate["gauge_generators"])
    anticommute = sum(a != "I" and b != "I" and a != b for a, b in zip(*logicals)) % 2
    assert anticommute == 1


def test_no_single_fault_is_beyond_any_decoder():
    # Version 0.1.0: 78 of 1,196 single faults ended in a logical error that no
    # decoder could prevent, six of them without firing any detector.
    candidate, extraction = _extraction(3, 3)
    dem = build_temporal_detector_error_model(extraction, noise=CircuitNoiseModel(**_FULL_NOISE))
    audit = dem["single_fault_audit"]
    assert dem["fault_event_count"] > 1000
    assert audit["undetected_logical_single_faults"] == 0
    assert audit["ambiguous_single_faults"] == 0
    assert audit["first_order_failure_floor"] == 0.0


def test_exact_table_failure_falls_quadratically_and_beats_a_bare_qubit():
    candidate, extraction = _extraction(3, 3)
    rates = []
    for scale in (1.0, 0.5):
        noise = CircuitNoiseModel(**{key: value * scale for key, value in _FULL_NOISE.items()})
        dem = build_temporal_detector_error_model(extraction, noise=noise)
        table = exact_ml_decoder_table(dem)
        assert table["status"] == "BUILT"
        rates.append(table["logical_failure_probability"])
    layers = extraction["schedule"]["layers_total"]
    assert 3.0 < rates[0] / rates[1] < 5.0            # halving the noise quarters the failures
    assert rates[0] < 1 - (1 - 1e-3) ** layers        # below one bare qubit idling as long
    assert rates[1] < 1 - (1 - 5e-4) ** layers


def test_exact_table_abstains_when_the_model_is_too_large():
    candidate, extraction = _extraction(3, 3)
    dem = build_temporal_detector_error_model(extraction, noise=CircuitNoiseModel(measurement_flip=1e-3))
    assert exact_ml_decoder_table(dem, max_states=1 << 8)["status"] == "UNRESOLVED"


def test_bp_osd_decodes_every_single_fault_like_the_exact_table():
    candidate, extraction = _extraction(3, 3)
    dem = build_temporal_detector_error_model(extraction, noise=CircuitNoiseModel(**_FULL_NOISE))
    table = exact_ml_decoder_table(dem)["observable_for_detector_record"]
    merged, count = dem["merged_faults"], dem["detector_count"]
    checked = 0
    for variable in merged[::3]:                       # every third variable keeps the test short
        signature = variable["detector_signature_mask"]
        if signature == 0:
            continue
        bits = [(signature >> i) & 1 for i in range(count)]
        decoded = decode_temporal_detector_bp_osd(
            dem["merged_detector_matrix"], bits, dem["merged_fault_probabilities"])
        assert decoded["status"] == "DECODED"
        predicted = 0
        for index in decoded["correction_event_indices"]:
            predicted ^= merged[index]["observable_mask"]
        assert predicted == variable["observable_mask"] == int(table[signature])
        checked += 1
    assert checked >= 30


def test_a_data_error_after_the_last_round_is_caught_by_the_final_detectors_and_corrected():
    # Version 0.1.0 had no final readout and counted such an error as a logical failure.
    from qec_x_advanced import simulate_circuit_level_noise
    candidate, extraction = _extraction(3, 3)
    dem = build_temporal_detector_error_model(extraction, noise=CircuitNoiseModel(idle_depolarizing=1e-3))
    late = extraction["circuit"] + [
        {"op": "CORRELATED_PAULI", "qubits": [4], "pauli": "X", "probability": 1.0}]
    sampled = simulate_circuit_level_noise(late, n_qubits=extraction["n_total_qubits"],
                                           detectors=extraction["detectors"])
    bits = _all_detector_bits(extraction, sampled)
    n_circuit = len(extraction["detectors"])
    assert not any(bits[:n_circuit]) and any(bits[n_circuit:])
    decoded = decode_temporal_detector_bp_osd(
        dem["merged_detector_matrix"], bits, dem["merged_fault_probabilities"])
    assert decoded["status"] == "DECODED"
    predicted = 0
    for index in decoded["correction_event_indices"]:
        predicted ^= dem["merged_faults"][index]["observable_mask"]
    assert predicted == 0                              # a single X is not a logical operator
    assert not _is_gauge_equivalent(sampled["final_pauli_frame"][:9], candidate["gauge_generators"])


@pytest.mark.parametrize("decoder", ["BP_OSD", "ML"])
def test_noiseless_run_has_no_failures_and_reports_the_bare_qubit_reference(decoder):
    result = run_subsystem_circuit_monte_carlo(
        bacon_shor_3x3(), rounds=2, shots=5, noise=CircuitNoiseModel(), seed=1, decoder=decoder)
    assert result["status"] == "COMPLETED"
    assert result["logical_failures"] == 0
    assert result["unencoded_idle_reference"]["failure_probability"] == 0.0
    assert result["detector_error_model"]["single_fault_audit"]["first_order_failure_floor"] == 0.0
    assert "ideal final stabilizer readout" in result["scoring"]


def test_monte_carlo_with_the_exact_table_agrees_with_the_exact_failure_probability():
    result = run_subsystem_circuit_monte_carlo(
        bacon_shor_3x3(), rounds=2, shots=3000, noise=CircuitNoiseModel(**_FULL_NOISE),
        seed=20261207, decoder="ML")
    assert result["status"] == "COMPLETED"
    exact = result["exact_table"]["logical_failure_probability"]
    low, high = result["wilson_95_interval"]
    # The sampler draws exclusive Pauli alternatives; the table assumes independent
    # ones. They agree to first order, so allow a margin on top of the interval.
    assert low - 0.004 <= exact <= high + 0.004
    assert result["logical_failure_rate"] < result["unencoded_idle_reference"]["failure_probability"]


def test_staggered_flagged_monte_carlo_runs_and_accounts_for_extra_register_qubits():
    candidate = bacon_shor_3x3()
    result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=2, shots=3, noise=CircuitNoiseModel(),
        seed=17, decoder="BP_OSD", flag_mode="staggered",
    )
    assert result["status"] == "COMPLETED"
    assert result["flag_mode"] == "staggered"
    assert result["code"]["flag_ancillas"] > 0
    assert result["code"]["total_register_qubits"] == (
        result["code"]["n"] + result["code"]["ancillas"]
    )
    assert result["circuit_resources"]["flag_ancilla_qubits"] == result["code"]["flag_ancillas"]



def test_noisy_terminal_stabilizer_round_uses_no_ideal_final_detectors():
    candidate = bacon_shor_3x3()
    requested_rounds = 2
    default_extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=candidate["n_qubits"],
        rounds=requested_rounds,
    )
    assert default_extraction["schema_version"] == 3
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"],
        n_data_qubits=candidate["n_qubits"],
        rounds=requested_rounds,
        final_readout_mode="noisy_stabilizer_round",
    )
    assert extraction["validity"]["status"] == "VALID"
    assert extraction["schema_version"] == 3
    assert extraction["rounds"] == requested_rounds
    assert extraction["syndrome_rounds_total"] == requested_rounds + 1
    assert extraction["final_readout_mode"] == "noisy_stabilizer_round"
    assert extraction["final_detectors"] == {}
    assert len(extraction["detectors"]) == (
        extraction["syndrome_rounds_total"] * len(extraction["stabilizer_generators"])
    )

    terminal_measurement_id = f"r{requested_rounds}.c0"
    terminal_location = next(
        index for index, operation in enumerate(extraction["circuit"])
        if operation.get("measurement_id") == terminal_measurement_id
    )
    dem = build_temporal_detector_error_model(
        extraction,
        noise=CircuitNoiseModel(measurement_flip=1e-3),
        max_fault_events=100,
    )
    assert dem["status"] == "BUILT"
    terminal_measurement_fault = next(
        event for event in dem["fault_events"]
        if event["location"] == terminal_location
        and event["fault_type"] == "measurement_flip"
    )
    assert terminal_measurement_fault["detector_signature_mask"] != 0

