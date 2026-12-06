"""Tests for variable-width QPhase semantics and formal equivalence."""
import random
import pytest
import qphase_n as Q

@pytest.mark.parametrize("n", [1, 2, 3, 8, 16, 32, 64, 128])
def test_round_trip_encoding_and_boundary_qubits(n):
    for basis in (0, 1, (1 << n) - 1, 1 << (n - 1)):
        for phase in (0, 1, 7):
            packed = Q.encode_state(basis, phase, n_qubits=n)
            assert Q.decode_state(packed, n_qubits=n) == (basis, phase)
    assert Q.apply_gate(Q.encode_state(0, n_qubits=n), ("x", (n - 1,)), n_qubits=n) == 1 << (n - 1)

@pytest.mark.parametrize("n", [1, 2, 3, 8, 32, 64])
def test_random_long_circuits_are_bijective_under_inverse(n):
    rng = random.Random(20261206 + n)
    for case in range(20):
        circuit = Q.random_circuit(n, 500, seed=case + 1000 * n)
        initial = rng.randrange(1 << (n + 3))
        final = Q.apply_sequence(initial, circuit, n_qubits=n)
        assert Q.apply_sequence(final, Q.inverse_operations(circuit), n_qubits=n) == initial

def test_known_gate_relations_and_nontrivial_circuit_equivalence():
    assert Q.verify_equivalence([("x", (0,)), ("x", (0,))], [], n_qubits=3)["status"] == "equivalent"
    assert Q.verify_equivalence([("t", (1,)), ("tdg", (1,))], [], n_qubits=3)["status"] == "equivalent"
    circuit = [("cx", (0, 2)), ("t", (2,)), ("x", (1,)), ("tdg", (2,)), ("cx", (0, 2))]
    assert Q.verify_equivalence(circuit, circuit, n_qubits=3)["status"] == "equivalent"
    assert Q.verify_equivalence(circuit, circuit[:-1], n_qubits=3)["status"] == "not-equivalent"

@pytest.mark.parametrize("n", [1, 3, 8, 32, 64, 128])
def test_z3_referee_finds_wrong_candidate_at_multiple_widths(n):
    target, wrong = [("x", (n - 1,))], [("x", (0,))]
    result = Q.verify_equivalence(target, wrong, n_qubits=n)
    if n == 1:
        assert result["status"] == "equivalent"
    else:
        assert result["status"] == "not-equivalent"
        witness = result["counterexample"]
        assert Q.apply_sequence(witness, target, n_qubits=n) != Q.apply_sequence(witness, wrong, n_qubits=n)

def test_z3_referee_proves_large_register_inverse_identity():
    n = 128
    circuit = [("cx", (0, 127)), ("t", (127,)), ("x", (63,)), ("tdg", (127,))]
    result = Q.verify_equivalence(circuit + list(Q.inverse_operations(circuit)), [], n_qubits=n)
    assert result["status"] == "equivalent"
    assert result["input_bits"] == 131

def test_empty_circuit_still_validates_packed_state():
    with pytest.raises(ValueError):
        Q.apply_sequence(-1, [], n_qubits=3)

@pytest.mark.parametrize("operation", [
    ("h", (0,)), ("x", (3,)), ("cx", (1, 1)), ("t", ()), ("cx", (0,))
])
def test_invalid_gates_and_targets_are_rejected(operation):
    with pytest.raises(ValueError):
        Q.apply_gate(0, operation, n_qubits=3)

def test_variable_width_result_serialization():
    result = Q.verify_circuit([("cx", (0, 7)), ("t", (7,))], n_qubits=8)
    payload = result.to_dict()
    assert payload["status"] == "equivalent"
    assert payload["num_qubits"] == 8
    assert payload["proof"]["input_bits"] == 11
