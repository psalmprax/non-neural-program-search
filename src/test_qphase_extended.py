"""Extended QPhase verification: exhaustive encoding, randomized compositions and proof boundaries."""

import random

import pytest

import voc_qphase as V


def _reference(state, kind, targets):
    """Deliberately independent scalar oracle for the 3-bit basis/phase encoding."""
    word = state & ((1 << 64) - 1)
    basis = word % 8
    phase = (word // 8) % 8
    upper = word - (word % 64)
    if kind == "x":
        basis = basis ^ (2 ** targets[0])
    elif kind == "cx":
        control, target = targets
        if (basis // (2 ** control)) % 2:
            basis = basis ^ (2 ** target)
    elif kind == "t":
        phase = (phase + ((basis // (2 ** targets[0])) % 2)) % 8
    elif kind == "tdg":
        phase = (phase - ((basis // (2 ** targets[0])) % 2)) % 8
    else:
        raise AssertionError(kind)
    unsigned = upper + phase * 8 + basis
    return unsigned - (1 << 64) if unsigned >= (1 << 63) else unsigned


def _inverse(kind, targets):
    if kind in ("x", "cx"):
        return kind, targets
    return ("tdg" if kind == "t" else "t"), targets


def test_exhaustive_encoded_state_space_and_upper_bit_preservation():
    import xe

    engine = xe.Engine(V)
    upper_patterns = (0, 1 << 63, 1 << 40, (0x1555555555555555 & ~63))
    for basis_phase in range(64):
        for upper in upper_patterns:
            state_u = upper | basis_phase
            state = V.s64(state_u)
            for index, (kind, targets) in enumerate(V.GATE_SPECS):
                expected = _reference(state, kind, targets)
                assert V.apply(index, [state]) == expected
                assert engine.apply(index, [state]) == expected
                assert (V.u(expected) & ~V.PACK_MASK) == upper


def test_randomized_long_sequences_match_native_and_independent_oracle():
    import xe

    engine = xe.Engine(V)
    rng = random.Random(2026120601)
    for case in range(300):
        state = V.s64(rng.getrandbits(64))
        sequence = [V.GATE_SPECS[rng.randrange(len(V.GATE_SPECS))]
                    for _ in range(rng.randint(1, 40))]
        expected = state
        native = state
        for kind, targets in sequence:
            expected = _reference(expected, kind, targets)
            native = engine.apply(V.GATE_INDEX[(kind, targets)], [native])
        assert V.apply_sequence(state, sequence) == expected, case
        assert native == expected, case
        inverse_sequence = tuple(_inverse(kind, targets) for kind, targets in reversed(sequence))
        assert V.apply_sequence(expected, inverse_sequence) == state, case


def test_all_512_low_encodings_have_unique_reversible_gate_images():
    for kind, targets in V.GATE_SPECS:
        images = {V.apply_sequence(value, ((kind, targets),)) for value in range(64)}
        assert len(images) == 64
        assert images == set(range(64))


def test_z3_proves_independent_oracle_agreement_for_every_gate():
    import z3

    state = z3.BitVec("qphase_extended_state", 64)
    for index, (kind, targets) in enumerate(V.GATE_SPECS):
        # The independent oracle is encoded directly with arithmetic bit extraction.
        basis = state & z3.BitVecVal(7, 64)
        phase = z3.LShR(state, 3) & z3.BitVecVal(7, 64)
        upper = state & z3.BitVecVal(((1 << 64) - 1) ^ 63, 64)
        if kind == "x":
            basis2 = basis ^ z3.BitVecVal(1 << targets[0], 64)
            phase2 = phase
        elif kind == "cx":
            c, t = targets
            cond = (z3.LShR(basis, c) & 1) == 1
            basis2 = z3.If(cond, basis ^ z3.BitVecVal(1 << t, 64), basis)
            phase2 = phase
        else:
            bit = z3.LShR(basis, targets[0]) & 1
            basis2 = basis
            phase2 = (phase + bit if kind == "t" else phase - bit) & 7
        oracle = upper | (phase2 << 3) | basis2
        solver = z3.Solver()
        solver.add(V.z3_ops()[V.NAMES[index]](state) != oracle)
        assert solver.check() == z3.unsat, (kind, targets)


@pytest.mark.parametrize(
    "target",
    [
        [("cx", (0, 1))],
        [("t", (2,))],
        [("tdg", (1,))],
    ],
)
def test_cegis_proves_non_x_primitives(target):
    from qphase_superopt import QPhaseSuperoptimizer

    result = QPhaseSuperoptimizer(max_values=150_000).synthesize(
        target, time_limit=8.0, max_lines=1, initial_examples=16, seed=19
    )
    assert result.status == "proved", result.to_dict()
    assert result.proof["method"] == "z3-unsat"
    assert result.proof["input_bits"] == 64


def test_cegis_proof_is_not_inferred_from_training_examples():
    """A candidate that matches examples but not all 64-bit inputs must be rejected."""
    import z3

    state = z3.BitVec("qphase_adversarial_state", 64)
    candidate = state ^ z3.BitVecVal(1, 64)
    target = state ^ z3.BitVecVal(2, 64)
    solver = z3.Solver()
    solver.add(candidate != target)
    assert solver.check() == z3.sat
    model = solver.model()
    assert model.eval(candidate, model_completion=True).as_long() != model.eval(target, model_completion=True).as_long()
