"""C/Python/Z3 parity and CEGIS tests for the reversible qphase domain."""

import random

import pytest

import voc_qphase as V
from qphase_superopt import QPhaseSuperoptimizer, extract_program_sequence


def test_c_python_z3_agree_for_every_gate():
    import xe
    import z3

    engine = xe.Engine(V)
    operations = V.z3_ops()
    rng = random.Random(20261206)
    states = [0, 1, 2, 3, 7, 8, 16, 24, 32, 48, 63, -1, -(1 << 63)]
    states += [V.s64(rng.getrandbits(64)) for _ in range(120)]
    for index, name in enumerate(V.NAMES):
        for state in states:
            py = V.apply(index, [state])
            c = engine.apply(index, [state])
            z = z3.simplify(operations[name](z3.BitVecVal(state, 64))).as_long()
            assert c == py, (name, state, c, py)
            assert V.s64(z) == py, (name, state, z, py)


def test_all_primitive_gates_are_reversible_with_their_inverses():
    inverse = {
        ("x", (0,)): ("x", (0,)),
        ("x", (1,)): ("x", (1,)),
        ("x", (2,)): ("x", (2,)),
        **{("cx", pair): ("cx", pair) for pair in ((0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1))},
        ("t", (0,)): ("tdg", (0,)),
        ("t", (1,)): ("tdg", (1,)),
        ("t", (2,)): ("tdg", (2,)),
        ("tdg", (0,)): ("t", (0,)),
        ("tdg", (1,)): ("t", (1,)),
        ("tdg", (2,)): ("t", (2,)),
    }
    rng = random.Random(11)
    states = list(range(64)) + [V.s64(rng.getrandbits(64)) for _ in range(32)]
    for gate, reverse in inverse.items():
        assert all(V.apply_sequence(state, (gate, reverse)) == state for state in states)


def test_program_extractor_keeps_only_the_final_output_dependency_chain():
    program = [
        (0, (0,)),   # X0 from input
        (9, (1,)),   # T0 from X0
        (1, (0,)),   # dead X1 from input
        (12, (2,)),  # Tdg0 from T0
    ]
    assert extract_program_sequence(program) == (
        ("x", (0,)),
        ("t", (0,)),
        ("tdg", (0,)),
    )


def test_cegis_proves_one_gate_candidate():
    result = QPhaseSuperoptimizer(max_values=100_000).synthesize(
        [("x", (0,))],
        time_limit=8.0,
        max_lines=1,
        initial_examples=12,
        seed=3,
    )
    assert result.status == "proved", result.to_dict()
    assert result.proof is not None
    assert result.proof["method"] == "z3-unsat"
    assert result.proof["input_bits"] == 64
    assert result.to_dict()["operations"]


def test_unsupported_gate_is_refused():
    with pytest.raises(ValueError):
        QPhaseSuperoptimizer().synthesize([("h", (0,))], time_limit=1.0)


def test_identity_cancellation_is_proved_without_search():
    result = QPhaseSuperoptimizer(max_values=100_000).synthesize(
        [("x", (0,)), ("x", (0,))],
        time_limit=5.0,
    )
    assert result.status == "proved"
    assert result.operations == ()
    assert result.proof["method"] == "z3-unsat"

def test_vocabulary_matches_nnps_engine_contract():
    assert len(V.FUNCS) == len(V.GATE_SPECS) == 15
    assert V.NAMES == [function[0] for function in V.FUNCS]
    assert all(
        arguments == (V.I,) and result_type == V.I
        for _name, arguments, result_type, _implementation in V.FUNCS
    )
    for index, (kind, targets) in enumerate(V.GATE_SPECS):
        assert V.apply(index, [V.encode_state(5, 3)]) == V._apply_gate(
            V.encode_state(5, 3), kind, targets
        )


# ---- operations are read as written (7 December 2026); the shared reader is qphase_n.read_operation
LOOSE_OPERATIONS = [
    {"name": "x", "targets": [1.9]},                    # was X on qubit 1
    {"name": "x", "targets": ["1"]},                    # was X on qubit 1
    {"name": "cx", "targets": "01"},                    # was CX on qubits 0 and 1
    {"name": "t", "targets": [True]},                   # was T on qubit 1
    {"name": "x", "targets": [0], "condition": "c0"},   # the condition was dropped
    "x0",                                               # was X on qubit 0
    ("x", "0"),
    ("x", (0.5,)),
    ("x", (False,)),
    {"name": "x", "targets": {0}},
    {"name": "x"},
    None,
]


@pytest.mark.parametrize("operation", LOOSE_OPERATIONS, ids=[str(index) for index in range(len(LOOSE_OPERATIONS))])
def test_a_loosely_typed_operation_is_refused_by_both_three_qubit_readers(operation):
    from qphase_superopt import normalize_operations, verify_equivalence

    with pytest.raises(ValueError):
        normalize_operations([operation])
    with pytest.raises(ValueError):
        V.apply_sequence(0, [operation])
    with pytest.raises(ValueError):
        verify_equivalence([operation], [("x", (0,))])
    with pytest.raises(ValueError):
        QPhaseSuperoptimizer().synthesize([operation], time_limit=1.0)


def test_the_scalar_semantics_apply_only_operations_of_the_vocabulary():
    # X on "qubit" 5 of three flipped a phase bit: state 0 became basis 0 with phase 4
    for operation in (("x", (5,)), ("x", (-1,)), ("cx", (0, 3)), ("cx", (1, 1)), ("h", (0,)), ("x", ())):
        with pytest.raises(ValueError):
            V.apply_sequence(0, [operation])
    for index, specification in enumerate(V.GATE_SPECS):
        kind, targets = specification
        as_written = [specification, [kind.upper(), list(targets)], {"name": kind, "targets": list(targets)}]
        for operation in as_written:
            assert V.apply_sequence(V.encode_state(5, 3), [operation]) == V.apply(index, [V.encode_state(5, 3)])
