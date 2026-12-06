"""Variable-width QPhase semantics and independent bit-vector referee."""
from __future__ import annotations
from dataclasses import dataclass
import random
from typing import Any, Iterable

SUPPORTED = {"x", "cx", "t", "tdg"}

def normalize_operations(operations: Iterable):
    normalized = []
    for operation in operations:
        if isinstance(operation, dict):
            name, targets = str(operation["name"]).lower(), tuple(int(v) for v in operation["targets"])
        else:
            name, targets = operation
            name, targets = str(name).lower(), tuple(int(v) for v in targets)
        if name not in SUPPORTED:
            raise ValueError(f"unsupported QPhase-N gate: {name!r}")
        expected = 2 if name == "cx" else 1
        if len(targets) != expected or any(q < 0 for q in targets):
            raise ValueError(f"invalid qubit indices for {name}")
        if name == "cx" and targets[0] == targets[1]:
            raise ValueError("CX control and target must differ")
        normalized.append((name, targets))
    return tuple(normalized)

def _validate_n(n_qubits: int) -> int:
    if isinstance(n_qubits, bool) or int(n_qubits) != n_qubits or n_qubits < 1:
        raise ValueError("n_qubits must be a positive integer")
    return int(n_qubits)

def _validate_targets(operations, n):
    for name, targets in operations:
        if any(q >= n for q in targets):
            raise ValueError(f"{name}{targets} is outside a {n}-qubit register")

def encode_state(basis: int, phase: int = 0, *, n_qubits: int) -> int:
    n = _validate_n(n_qubits)
    if isinstance(basis, bool) or not isinstance(basis, int) or not 0 <= basis < (1 << n):
        raise ValueError("basis must be an integer fitting the register")
    if isinstance(phase, bool) or not isinstance(phase, int) or not 0 <= phase < 8:
        raise ValueError("phase exponent must be an integer in [0, 7]")
    return (phase << n) | basis

def decode_state(state: int, *, n_qubits: int):
    n = _validate_n(n_qubits)
    if isinstance(state, bool) or not isinstance(state, int) or not 0 <= state < (1 << (n + 3)):
        raise ValueError(f"packed state must fit {n + 3} bits")
    return state & ((1 << n) - 1), (state >> n) & 7

def apply_gate(state: int, operation, *, n_qubits: int) -> int:
    n = _validate_n(n_qubits)
    ops = normalize_operations([operation])
    _validate_targets(ops, n)
    basis, phase = decode_state(state, n_qubits=n)
    name, targets = ops[0]
    if name == "x":
        basis ^= 1 << targets[0]
    elif name == "cx":
        control, target = targets
        if (basis >> control) & 1:
            basis ^= 1 << target
    elif name == "t":
        phase = (phase + ((basis >> targets[0]) & 1)) & 7
    else:
        phase = (phase - ((basis >> targets[0]) & 1)) & 7
    return encode_state(basis, phase, n_qubits=n)

def apply_sequence(state: int, operations: Iterable, *, n_qubits: int) -> int:
    n = _validate_n(n_qubits)
    ops = normalize_operations(operations)
    _validate_targets(ops, n)
    value = state
    decode_state(value, n_qubits=n)
    for operation in ops:
        value = apply_gate(value, operation, n_qubits=n)
    return value

def inverse_operations(operations: Iterable):
    ops = normalize_operations(operations)
    result = []
    for name, targets in reversed(ops):
        result.append(("tdg" if name == "t" else "t", targets) if name in {"t", "tdg"} else (name, targets))
    return tuple(result)

def _z3_apply(state, operation, n, z3):
    name, targets = operation
    width = n + 3
    basis = state & z3.BitVecVal((1 << n) - 1, width)
    phase = z3.LShR(state, n) & z3.BitVecVal(7, width)
    if name == "x":
        basis = basis ^ z3.BitVecVal(1 << targets[0], width)
    elif name == "cx":
        control, target = targets
        enabled = (z3.LShR(basis, control) & 1) == 1
        basis = z3.If(enabled, basis ^ z3.BitVecVal(1 << target, width), basis)
    else:
        bit = z3.LShR(basis, targets[0]) & 1
        phase = (phase + bit if name == "t" else phase - bit) & z3.BitVecVal(7, width)
    return (phase << n) | basis

def circuit_expression(operations: Iterable, state, *, n_qubits: int):
    import z3
    n = _validate_n(n_qubits)
    ops = normalize_operations(operations)
    _validate_targets(ops, n)
    expression = state
    for operation in ops:
        expression = _z3_apply(expression, operation, n, z3)
    return expression

def verify_equivalence(reference_operations: Iterable, candidate_operations: Iterable, *,
                       n_qubits: int, timeout_ms: int = 10_000) -> dict[str, Any]:
    import z3
    n = _validate_n(n_qubits)
    if timeout_ms <= 0:
        raise ValueError("timeout_ms must be positive")
    reference, candidate = normalize_operations(reference_operations), normalize_operations(candidate_operations)
    _validate_targets(reference, n)
    _validate_targets(candidate, n)
    width = n + 3
    state = z3.BitVec("qphase_n_state", width)
    solver = z3.Solver()
    solver.set(timeout=int(timeout_ms))
    solver.add(circuit_expression(reference, state, n_qubits=n) !=
               circuit_expression(candidate, state, n_qubits=n))
    verdict = solver.check()
    common = {
        "schema_version": 1, "method": "z3-bitvector-miter", "num_qubits": n,
        "input_bits": width,
        "domain": f"all {width}-bit packed states ({n} basis bits and 3 phase bits)",
        "reference_operations": [{"name": k, "targets": list(t)} for k, t in reference],
        "candidate_operations": [{"name": k, "targets": list(t)} for k, t in candidate],
    }
    if verdict == z3.unsat:
        return {**common, "status": "equivalent", "proof": "unsat", "counterexample": None}
    if verdict == z3.sat:
        witness = solver.model().eval(state, model_completion=True).as_long()
        return {**common, "status": "not-equivalent", "proof": None, "counterexample": witness}
    return {**common, "status": "unresolved", "proof": None, "counterexample": None,
            "reason": solver.reason_unknown()}

@dataclass(frozen=True)
class QPhaseNResult:
    status: str
    num_qubits: int
    operations: tuple
    proof: dict[str, Any] | None
    def to_dict(self):
        return {"schema_version": 1, "status": self.status, "num_qubits": self.num_qubits,
                "operations": [{"name": k, "targets": list(t)} for k, t in self.operations],
                "proof": self.proof, "proposer": "QPhase-N reference circuit"}

def verify_circuit(operations: Iterable, *, n_qubits: int, timeout_ms: int = 10_000):
    n = _validate_n(n_qubits)
    ops = normalize_operations(operations)
    _validate_targets(ops, n)
    result = verify_equivalence(ops, ops, n_qubits=n, timeout_ms=timeout_ms)
    proof = ({"method": result["method"], "input_bits": result["input_bits"], "domain": result["domain"]}
             if result["status"] == "equivalent" else None)
    return QPhaseNResult(result["status"], n, ops, proof)

def random_circuit(n_qubits: int, depth: int, *, seed: int = 0):
    n = _validate_n(n_qubits)
    if depth < 0:
        raise ValueError("depth must be non-negative")
    rng, gates = random.Random(seed), []
    for _ in range(depth):
        kind = rng.choice(("x", "cx", "t", "tdg"))
        if kind == "cx" and n > 1:
            control = rng.randrange(n)
            target = rng.randrange(n - 1)
            if target >= control:
                target += 1
            gates.append((kind, (control, target)))
        else:
            gates.append((kind if kind != "cx" else "x", (rng.randrange(n),)))
    return tuple(gates)
