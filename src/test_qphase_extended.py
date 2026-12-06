"""Extended QPhase validation: exhaustive packed states, long chains and independent proofs."""

import random

import pytest

import voc_qphase as V
from qphase_superopt import QPhaseSuperoptimizer, verify_equivalence


def _independent_reference(state, operation):
    """Independent scalar oracle for the 3-bit basis/phase encoding."""
    raw = int(state) & ((1 << 64) - 1)
    name, targets = operation
    basis = raw % 8
    phase = (raw // 8) % 8
    high = raw - (raw % 64)
    if name == "x":
        basis ^= 1 << targets[0]
    elif name == "cx":
        control, target = targets
        if (basis // (1 << control)) % 2:
            basis ^= 1 << target
    elif name == "t":
        phase = (phase + ((basis // (1 << targets[0])) % 2)) % 8
    elif name == "tdg":
        phase = (phase - ((basis // (1 << targets[0])) % 2)) % 8
    else:
        raise AssertionError(name)
    result = high + phase * 8 + basis
    return result - (1 << 64) if result >= (1 << 63) else result


def _inverse(operation):
    name, targets = operation
    if name in ("x", "cx"):
        return operation
    return ("tdg" if name == "t" else "t"), targets


def test_exhaustive_encoded_state_space_and_upper_bit_preservation():
    import xe

    engine = xe.Engine(V)
    upper_patterns = (0, 1 << 63, 1 << 40, 0x1555555555555500)
    for packed in range(64):
        for upper in upper_patterns:
            state = V.s64(upper | packed)
            for index, operation in enumerate(V.GATE_SPECS):
                expected = _independent_reference(state, operation)
                assert V.apply(index, [state]) == expected
                assert engine.apply(index, [state]) == expected
                assert (V.u(expected) & ~V.PACK_MASK) == upper


def test_long_random_compositions_match_native_and_independent_oracle():
    import xe

    engine = xe.Engine(V)
    rng = random.Random(2026120601)
    for case in range(100):
        state = V.s64(rng.getrandbits(64))
        sequence = [V.GATE_SPECS[rng.randrange(15)] for _ in range(200)]
        expected = state
        native = state
        for operation in sequence:
            expected = _independent_reference(expected, operation)
            native = engine.apply(V.GATE_INDEX[operation], [native])
        assert V.apply_sequence(state, sequence) == expected, case
        assert native == expected, case
        inverse_sequence = tuple(_inverse(op) for op in reversed(sequence))
        assert V.apply_sequence(expected, inverse_sequence) == state, case


def test_all_64_low_encodings_have_unique_reversible_gate_images():
    for operation in V.GATE_SPECS:
        images = {V.apply_sequence(value, (operation,)) for value in range(64)}
        assert len(images) == 64
        assert images == set(range(64))


def test_z3_proves_independent_bitvector_oracle_agreement_for_every_gate():
    import z3

    state = z3.BitVec("qphase_extended_state", 64)
    for index, (kind, targets) in enumerate(V.GATE_SPECS):
        basis = state & z3.BitVecVal(7, 64)
        phase = z3.LShR(state, 3) & z3.BitVecVal(7, 64)
        high = state & z3.BitVecVal(((1 << 64) - 1) ^ 63, 64)
        if kind == "x":
            next_basis, next_phase = basis ^ (1 << targets[0]), phase
        elif kind == "cx":
            control, target = targets
            condition = (z3.LShR(basis, control) & 1) == 1
            next_basis = z3.If(condition, basis ^ (1 << target), basis)
            next_phase = phase
        else:
            bit = z3.LShR(basis, targets[0]) & 1
            next_basis = basis
            next_phase = (phase + bit if kind == "t" else phase - bit) & 7
        oracle = high | (next_phase << 3) | next_basis
        solver = z3.Solver()
        solver.add(V.z3_ops()[V.NAMES[index]](state) != oracle)
        assert solver.check() == z3.unsat, (kind, targets)


def test_independent_referee_proves_equivalent_circuits():
    result = verify_equivalence([("x", (0,)), ("x", (0,))], [])
    assert result["status"] == "equivalent"
    assert result["proof"] == "unsat"
    assert result["input_bits"] == 64
    assert result["counterexample"] is None


def test_independent_referee_returns_counterexample_for_wrong_candidate():
    result = verify_equivalence([("x", (0,))], [("x", (1,))])
    assert result["status"] == "not-equivalent"
    assert result["proof"] is None
    witness = result["counterexample"]
    assert witness is not None
    assert V.apply_sequence(witness, [("x", (0,))]) != V.apply_sequence(
        witness, [("x", (1,))]
    )


def test_independent_referee_handles_nontrivial_composition():
    circuit = [
        ("cx", (0, 2)), ("t", (2,)), ("x", (1,)),
        ("tdg", (2,)), ("cx", (0, 2)),
    ]
    assert verify_equivalence(circuit, circuit)["status"] == "equivalent"
    assert verify_equivalence(circuit, circuit[:-1])["status"] == "not-equivalent"


@pytest.mark.parametrize(
    "target",
    [
        [("cx", (0, 1))],
        [("t", (2,))],
        [("tdg", (1,))],
    ],
)
def test_cegis_proves_non_x_primitives(target):
    result = QPhaseSuperoptimizer(max_values=150_000).synthesize(
        target, time_limit=8.0, max_lines=1, initial_examples=16, seed=19
    )
    assert result.status == "proved", result.to_dict()
    assert result.proof["method"] == "z3-unsat"
    assert result.proof["input_bits"] == 64


def test_cegis_discovers_and_proves_multi_gate_target():
    target = [("cx", (0, 2)), ("t", (2,))]
    result = QPhaseSuperoptimizer(max_values=250_000).synthesize(
        target, time_limit=12.0, max_lines=2, max_examples=24,
        initial_examples=12, seed=17,
    )
    assert result.status == "proved", result.to_dict()
    assert verify_equivalence(target, result.operations)["status"] == "equivalent"


def test_equivalence_referee_rejects_invalid_operations_and_timeout():
    with pytest.raises(ValueError):
        verify_equivalence([("h", (0,))], [])
    with pytest.raises(ValueError):
        verify_equivalence([], [], timeout_ms=0)


def test_exact_depth_baseline_finds_known_shortest_circuits():
    from qphase_benchmark import exact_depth_bfs

    identity = exact_depth_bfs([], max_depth=2)
    one_gate = exact_depth_bfs([("cx", (0, 1))], max_depth=2)
    two_gates = exact_depth_bfs([("cx", (0, 1)), ("t", (2,))], max_depth=2)
    assert identity["found"] and identity["minimum_depth"] == 0
    assert one_gate["found"] and one_gate["minimum_depth"] == 1
    assert two_gates["found"] and two_gates["minimum_depth"] == 2


def test_exact_depth_baseline_reports_bound_instead_of_claiming_global_optimality():
    from qphase_benchmark import exact_depth_bfs

    result = exact_depth_bfs(
        [("cx", (0, 1)), ("t", (2,)), ("x", (1,))],
        max_depth=1,
    )
    assert result["found"] is False
    assert result["minimum_depth"] is None
    assert result["bound"] == 1

def test_result_serialization_matches_the_apedp_nnps_proposer_contract():
    result = QPhaseSuperoptimizer(max_values=100_000).synthesize(
        [("cx", (0, 1))], time_limit=8.0, max_lines=1, seed=23
    )
    payload = result.to_dict()
    assert payload["schema_version"] == 1
    assert payload["status"] == "proved"
    assert payload["num_qubits"] == 3
    assert payload["proof"]["method"] == "z3-unsat"
    assert payload["proof"]["input_bits"] == 64
    assert payload["operations"]
    assert payload["proposer"] == "NNPS CNOT-dihedral CEGIS"
    assert isinstance(payload["search"], dict)
\n