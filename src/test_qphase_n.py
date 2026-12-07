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

# ---- operations are read as written (7 December 2026) ---------------------------------------
# Names went through str() and targets through int(), so each of these was read as a gate and
# the Z3 referee certified the gate it had been turned into. The same reader now serves
# qphase_n, qphase_superopt and voc_qphase (the other two are tested in test_qphase.py).
LOOSE_OPERATIONS = {
    "a fraction as a target": {"name": "x", "targets": [1.9]},
    "1.0 as a target": {"name": "x", "targets": [1.0]},
    "a text as a target": {"name": "x", "targets": ["1"]},
    "the text '01' as the targets": {"name": "cx", "targets": "01"},
    "True as a target": {"name": "t", "targets": [True]},
    "a key that is not read": {"name": "x", "targets": [0], "condition": "c0"},
    "the text 'x0' as an operation": "x0",
    "a pair whose targets are a text": ("x", "0"),
    "a pair with a fraction": ("x", (0.5,)),
    "a pair with False": ("x", (False,)),
    "a name that is a number": {"name": 7, "targets": [0]},
    "a name that is bytes": {"name": b"x", "targets": [0]},
    "a name that is None": {"name": None, "targets": [0]},
    "targets that are a set": {"name": "x", "targets": {0}},
    "targets that are a number": {"name": "x", "targets": 0},
    "no targets": {"name": "x"},
    "no name": {"targets": [0]},
    "three items": ("x", (0,), "extra"),
    "one item": ("x",),
    "three targets": ("x", (0, 1, 2)),
    "None": None,
    "a number": 5,
}

@pytest.mark.parametrize("label", sorted(LOOSE_OPERATIONS))
def test_a_loosely_typed_operation_is_refused_not_converted(label):
    operation = LOOSE_OPERATIONS[label]
    with pytest.raises(ValueError):
        Q.read_operation(operation)
    with pytest.raises(ValueError):
        Q.normalize_operations([operation])
    with pytest.raises(ValueError):
        Q.apply_gate(0, operation, n_qubits=3)
    with pytest.raises(ValueError):
        Q.verify_equivalence([operation], [("x", (0,))], n_qubits=3)
    with pytest.raises(ValueError):
        Q.verify_circuit([operation], n_qubits=3)

def test_the_referee_no_longer_certifies_a_gate_the_reader_made_up():
    # each of these three came back "equivalent" with an UNSAT proof
    for made_up, real in (
        ([("x", (1.9,))], [("x", (1,))]),
        (["x0"], [("x", (0,))]),
        ([("t", (True,))], [("t", (1,))]),
    ):
        with pytest.raises(ValueError):
            Q.verify_equivalence(made_up, real, n_qubits=2)
        assert Q.verify_equivalence(real, real, n_qubits=2)["status"] == "equivalent"

def test_well_formed_operations_are_read_as_before():
    expected = (("x", (0,)), ("cx", (0, 1)), ("t", (1,)), ("tdg", (0,)))
    as_pairs = [("x", (0,)), ("cx", (0, 1)), ("t", (1,)), ("tdg", (0,))]
    as_lists = [["X", [0]], ["CX", [0, 1]], ["T", [1]], ["TDG", [0]]]
    as_dicts = [{"name": name, "targets": list(targets)} for name, targets in expected]
    for operations in (as_pairs, as_lists, as_dicts, tuple(as_pairs), iter(as_pairs)):
        assert Q.normalize_operations(operations) == expected
    # a result in the form to_dict() writes is read back unchanged
    written = Q.verify_circuit(expected, n_qubits=2).to_dict()["operations"]
    assert Q.normalize_operations(written) == expected

def test_whole_numbers_of_other_integer_types_are_still_targets():
    np = pytest.importorskip("numpy")
    assert Q.normalize_operations([("cx", (np.int64(0), np.int32(1)))]) == (("cx", (0, 1)),)
    assert Q.encode_state(1, n_qubits=np.int64(3)) == 1
    with pytest.raises(ValueError):
        Q.normalize_operations([("x", (np.float64(1.0),))])
    with pytest.raises(ValueError):
        Q.normalize_operations([("x", (np.bool_(True),))])

@pytest.mark.parametrize("n_qubits", [3.0, 2.5, True, "3", None, float("nan"), float("inf"), 0, -1, [3]])
def test_the_number_of_qubits_is_a_whole_number_or_refused(n_qubits):
    # 3.0 was taken as 3, and infinity ended in OverflowError
    with pytest.raises(ValueError):
        Q.encode_state(0, n_qubits=n_qubits)
    with pytest.raises(ValueError):
        Q.verify_equivalence([], [], n_qubits=n_qubits)

def test_a_refusal_names_a_long_value_briefly():
    cases = [
        lambda: Q.normalize_operations([("x" * 10_000_000, (0,))]),   # the message was ten million characters
        lambda: Q.normalize_operations([(10**5000, (0,))]),
        lambda: Q.apply_gate(0, ("x", (10**5000,)), n_qubits=3),         # Python cannot print this number
        lambda: Q.normalize_operations([("x", list(range(1_000_000)))]),
        lambda: Q.normalize_operations(["x" * 10_000_000]),
        lambda: Q.encode_state(0, n_qubits="3" * 10_000_000),
    ]
    for case in cases:
        with pytest.raises(ValueError) as refusal:
            case()
        assert len(str(refusal.value)) <= 200
