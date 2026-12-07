"""Fixed-width CNOT-dihedral circuit vocabulary for the NNPS enumerative engine.

A state is a packed 64-bit permutation state:
    low NQ bits: computational basis word x
    next 3 bits: phase exponent p modulo 8, for omega**p with omega = exp(i*pi/4)
    remaining bits: unchanged pass-through bits

Each primitive is a bijection on all 64-bit words. The three-qubit subset contains
X, CX, T and T-dagger; the Python, C and Z3 meanings are kept in lockstep.
"""

import ctypes
import random

from qphase_n import read_operation, shown

NAME = "qphase"
ELEM = ctypes.c_int64
MAXLEN = 1
N_EX = 8
MIN_OUT = 0
DOM_SETUP = (0, 0)
I = "I"
SIGS = [((I,), 1.0)]

NQ = 3
Q_MASK = (1 << NQ) - 1
PHASE_MASK = 0b111
PACK_BITS = NQ + 3
PACK_MASK = (1 << PACK_BITS) - 1
WORD_MASK = (1 << 64) - 1


def s64(value: int) -> int:
    value &= WORD_MASK
    return value - (1 << 64) if value >> 63 else value


def u(value: int) -> int:
    return value & WORD_MASK


def encode_state(basis: int, phase: int = 0) -> int:
    if not 0 <= basis <= Q_MASK:
        raise ValueError(f"basis word must fit {NQ} bits")
    if not 0 <= phase <= PHASE_MASK:
        raise ValueError("phase exponent must be in [0, 7]")
    return (phase << NQ) | basis


def decode_state(state: int) -> tuple[int, int]:
    raw = u(state)
    if raw & ~PACK_MASK:
        raise ValueError("state has non-zero pass-through bits")
    return raw & Q_MASK, (raw >> NQ) & PHASE_MASK


def _apply_gate(state: int, kind: str, targets: tuple[int, ...]) -> int:
    raw = u(state)
    basis = raw & Q_MASK
    phase = (raw >> NQ) & PHASE_MASK
    high = raw & (WORD_MASK ^ PACK_MASK)

    if kind == "x":
        basis ^= 1 << targets[0]
    elif kind == "cx":
        control, target = targets
        if basis & (1 << control):
            basis ^= 1 << target
    elif kind == "t":
        phase = (phase + ((basis >> targets[0]) & 1)) & PHASE_MASK
    elif kind == "tdg":
        phase = (phase - ((basis >> targets[0]) & 1)) & PHASE_MASK
    else:
        raise ValueError(f"unsupported CNOT-dihedral gate {kind!r}")

    return s64(high | (phase << NQ) | basis)


GATE_SPECS = [
    ("x", (0,)),
    ("x", (1,)),
    ("x", (2,)),
    ("cx", (0, 1)),
    ("cx", (0, 2)),
    ("cx", (1, 0)),
    ("cx", (1, 2)),
    ("cx", (2, 0)),
    ("cx", (2, 1)),
    ("t", (0,)),
    ("t", (1,)),
    ("t", (2,)),
    ("tdg", (0,)),
    ("tdg", (1,)),
    ("tdg", (2,)),
]
NAMES = [
    f"X{targets[0]}" if kind == "x"
    else f"CX{targets[0]}_{targets[1]}" if kind == "cx"
    else f"T{targets[0]}" if kind == "t"
    else f"TDG{targets[0]}"
    for kind, targets in GATE_SPECS
]
FUNCS = [
    (name, (I,), I,
     lambda state, kind=kind, targets=targets: _apply_gate(state, kind, targets))
    for name, (kind, targets) in zip(NAMES, GATE_SPECS)
]
GATE_INDEX = {spec: index for index, spec in enumerate(GATE_SPECS)}


def apply(f: int, args: list[int] | tuple[int, ...]) -> int:
    if len(args) != 1:
        raise ValueError("qphase primitives are unary state transformations")
    return FUNCS[f][3](*args)


def apply_sequence(state: int, operations: list[tuple[str, tuple[int, ...]]] | tuple) -> int:
    """Apply operations of this vocabulary in order; anything else is refused with ``ValueError``.

    Each operation is read as written (``qphase_n.read_operation``) and must be one of ``GATE_SPECS``.
    A target outside the three qubits used to be applied all the same: X on "qubit" 5 flipped a
    phase bit.
    """
    value = s64(state)
    for operation in operations:
        kind, targets = read_operation(operation)
        if (kind, targets) not in GATE_INDEX:
            raise ValueError(f"not an operation of the three-qubit vocabulary: {shown(kind)}")
        value = _apply_gate(value, kind, targets)
    return value


def z3_ops():
    """Return one unary Z3 BitVec transformation per primitive."""
    import z3

    def transform(kind: str, targets: tuple[int, ...]):
        def operation(state):
            qmask = z3.BitVecVal(Q_MASK, 64)
            pmask = z3.BitVecVal(PHASE_MASK, 64)
            pack_mask = z3.BitVecVal(PACK_MASK, 64)
            high = state & ~pack_mask
            basis = state & qmask
            phase = z3.LShR(state, NQ) & pmask

            if kind == "x":
                basis = basis ^ z3.BitVecVal(1 << targets[0], 64)
            elif kind == "cx":
                control, target = targets
                control_on = (z3.LShR(basis, control) & z3.BitVecVal(1, 64)) == 1
                basis = z3.If(
                    control_on,
                    basis ^ z3.BitVecVal(1 << target, 64),
                    basis,
                )
            elif kind == "t":
                bit = z3.LShR(basis, targets[0]) & z3.BitVecVal(1, 64)
                phase = (phase + bit) & pmask
            elif kind == "tdg":
                bit = z3.LShR(basis, targets[0]) & z3.BitVecVal(1, 64)
                phase = (phase - bit) & pmask
            else:
                raise ValueError(kind)

            return high | (phase << NQ) | basis
        return operation

    return {
        name: transform(kind, targets)
        for name, (kind, targets) in zip(NAMES, GATE_SPECS)
    }


def _number(rng: random.Random) -> int:
    return s64(rng.getrandbits(64))


def sample_inputs(rng: random.Random, sig) -> list[int]:
    if len(sig) != 1 or sig[0] != I:
        raise ValueError("qphase accepts exactly one packed integer state")
    return [_number(rng)]


def to_codes(_value):
    raise TypeError("qphase has no sequence values")


def from_codes(_codes):
    raise TypeError("qphase has no sequence values")
