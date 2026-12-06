"""CNOT-dihedral reversible circuit synthesis through NNPS search + Z3 CEGIS.

This is a fixed three-qubit research adapter, not a general quantum compiler.
The NNPS engine proposes a straight-line chain of bijective transformations.
Z3 checks the complete 64-bit packed-state function; only UNSAT yields PROVED.
"""

from __future__ import annotations

from dataclasses import dataclass
import random
import time
from typing import Any

import voc_qphase as V


@dataclass(frozen=True)
class QPhaseResult:
    status: str
    num_qubits: int
    operations: tuple[tuple[str, tuple[int, ...]], ...]
    proof: dict[str, Any] | None
    search: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "status": self.status,
            "num_qubits": self.num_qubits,
            "operations": [
                {"name": name, "targets": list(targets)}
                for name, targets in self.operations
            ],
            "proof": self.proof,
            "search": dict(self.search),
            "proposer": "NNPS CNOT-dihedral CEGIS",
        }


def normalize_operations(operations) -> tuple[tuple[str, tuple[int, ...]], ...]:
    normalized = []
    for operation in operations:
        if isinstance(operation, dict):
            name = str(operation["name"]).lower()
            targets = tuple(int(value) for value in operation["targets"])
        else:
            name, targets = operation
            name = str(name).lower()
            targets = tuple(int(value) for value in targets)
        if (name, targets) not in V.GATE_INDEX:
            raise ValueError(f"unsupported three-qubit CNOT-dihedral operation: {(name, targets)!r}")
        normalized.append((name, targets))
    return tuple(normalized)


def extract_program_sequence(program) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """Recover only the output-dependent unary instruction chain, in execution order."""
    if not program:
        return ()
    variable = len(program)  # one initial input, followed by one variable per instruction
    reverse_indices = []
    while variable > 0:
        instruction_index = variable - 1
        if instruction_index >= len(program):
            raise ValueError(f"invalid program variable reference {variable}")
        function_index, arguments = program[instruction_index]
        if len(arguments) != 1:
            raise ValueError("qphase found a non-unary instruction in a reversible chain")
        previous = int(arguments[0])
        if previous < 0 or previous > instruction_index:
            raise ValueError("qphase program has a forward or invalid variable reference")
        reverse_indices.append(int(function_index))
        variable = previous
    return tuple(V.GATE_SPECS[index] for index in reversed(reverse_indices))


def _target_z3(operations, state, z3):
    operations_z3 = V.z3_ops()
    expression = state
    for name, targets in operations:
        expression = operations_z3[V.NAMES[V.GATE_INDEX[(name, targets)]]](expression)
    return expression


class QPhaseSuperoptimizer:
    def __init__(self, *, max_values: int = 500_000):
        import xe

        self.engine = xe.Engine(V)
        self.engine.lib.xe_set_max_values(int(max_values))

    def synthesize(
        self,
        target_operations,
        *,
        time_limit: float = 10.0,
        seed: int = 0,
        max_lines: int = 7,
        max_examples: int = 24,
        initial_examples: int = 12,
        z3_timeout_ms: int = 10_000,
    ) -> QPhaseResult:
        import z3

        target = normalize_operations(target_operations)
        if time_limit <= 0 or max_lines < 0:
            raise ValueError("time_limit must be positive and max_lines non-negative")
        if not 1 <= max_examples <= 24:
            raise ValueError("max_examples must be between 1 and the NNPS engine limit (24)")
        if not 1 <= initial_examples <= max_examples:
            raise ValueError("initial_examples must be between 1 and max_examples")

        state = z3.BitVec("qphase_state", 64)
        specification = _target_z3(target, state, z3)
        identity_solver = z3.Solver()
        identity_solver.set("timeout", int(z3_timeout_ms))
        identity_solver.add(specification != state)
        identity_result = identity_solver.check()
        if identity_result == z3.unsat:
            return QPhaseResult(
                "proved",
                V.NQ,
                (),
                {
                    "method": "z3-unsat",
                    "input_bits": 64,
                    "domain": "all 64-bit packed states; upper 58 bits are preserved",
                },
                {"rounds": 0, "examples": 0, "counterexamples": 0, "engine_cpu_seconds": 0.0},
            )
        if identity_result == z3.unknown:
            return QPhaseResult(
                "unresolved-z3-unknown", V.NQ, (), None,
                {"rounds": 0, "examples": 0, "counterexamples": 0, "engine_cpu_seconds": 0.0},
            )

        rng = random.Random(seed)
        seeds = [0, 1, 2, 3, 4, 5, 6, 7, 8, 16, 24, 32, 40, 48, 56]
        examples = []
        for value in seeds:
            signed = V.s64(value)
            if signed not in examples:
                examples.append(signed)
            if len(examples) >= initial_examples:
                break
        while len(examples) < initial_examples:
            value = V._number(rng)
            if value not in examples:
                examples.append(value)

        spent = 0.0
        engine_cpu = 0.0
        counterexamples = 0
        rounds = 0
        last_program = None
        last_candidate = ()

        while spent < time_limit and len(examples) <= max_examples:
            rounds += 1
            outputs = [V.apply_sequence(value, target) for value in examples]
            task = {
                "sig": ["I"],
                "ins": [[value] for value in examples],
                "outs": outputs,
                "out_type": "I",
            }
            started = time.monotonic()
            result = self.engine.search(
                task,
                maxl=max_lines,
                max_exec=0,
                time_limit=max(0.001, time_limit - spent),
            )
            wall = time.monotonic() - started
            engine_cpu += float(result.get("cpu", 0.0))
            spent += max(wall, float(result.get("cpu", 0.0)))
            if result.get("error"):
                return QPhaseResult(
                    "unresolved-engine-error", V.NQ, (), None,
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu, "error": result["error"]},
                )
            program = result.get("prog")
            if program is None:
                status = (
                    "unresolved-value-cap" if result.get("value_cap_hit")
                    else "unresolved-timeout" if result.get("stopped") or spent >= time_limit
                    else "no-program-within-line-limit"
                )
                return QPhaseResult(
                    status, V.NQ, (), None,
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu, "values": result.get("values"),
                     "executed": result.get("exec")},
                )

            try:
                candidate = extract_program_sequence(program)
            except (IndexError, ValueError) as error:
                return QPhaseResult(
                    "unresolved-invalid-engine-program", V.NQ, (), None,
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu, "error": str(error)},
                )
            if any(
                V.apply_sequence(value, candidate) != expected
                for value, expected in zip(examples, outputs)
            ):
                return QPhaseResult(
                    "unresolved-python-candidate-mismatch", V.NQ, (), None,
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu},
                )

            candidate_z3 = state
            z3_ops = V.z3_ops()
            for name, targets in candidate:
                candidate_z3 = z3_ops[V.NAMES[V.GATE_INDEX[(name, targets)]]](candidate_z3)
            solver = z3.Solver()
            solver.set("timeout", int(z3_timeout_ms))
            solver.add(candidate_z3 != specification)
            z3_started = time.monotonic()
            verdict = solver.check()
            spent += time.monotonic() - z3_started
            last_program, last_candidate = program, candidate

            if verdict == z3.unsat:
                return QPhaseResult(
                    "proved",
                    V.NQ,
                    candidate,
                    {
                        "method": "z3-unsat",
                        "input_bits": 64,
                        "domain": "all 64-bit packed states; upper 58 bits are preserved",
                    },
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu, "lines": len(candidate),
                     "values": result.get("values"), "executed": result.get("exec")},
                )
            if verdict == z3.unknown:
                return QPhaseResult(
                    "unresolved-z3-unknown", V.NQ, candidate, None,
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu, "reason": solver.reason_unknown()},
                )

            model = solver.model()
            counterexample = V.s64(model.eval(state, model_completion=True).as_long())
            if counterexample in examples or len(examples) >= max_examples:
                return QPhaseResult(
                    "unresolved-examples-exhausted", V.NQ, candidate, None,
                    {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
                     "engine_cpu_seconds": engine_cpu},
                )
            examples.append(counterexample)
            counterexamples += 1

        return QPhaseResult(
            "unresolved-timeout",
            V.NQ,
            last_candidate,
            None,
            {"rounds": rounds, "examples": len(examples), "counterexamples": counterexamples,
             "engine_cpu_seconds": engine_cpu,
             "last_program_lines": None if last_program is None else len(last_program)},
        )


def synthesize(target_operations, **kwargs) -> QPhaseResult:
    return QPhaseSuperoptimizer().synthesize(target_operations, **kwargs)

def verify_equivalence(reference_operations, candidate_operations, *, timeout_ms: int = 10_000) -> dict[str, Any]:
    """Independently adjudicate two supported circuits over every 64-bit input.

    A result is equivalent only when Z3 proves the miter UNSAT. SAT returns a
    concrete counterexample; UNKNOWN and timeout are explicitly unresolved.
    This API is suitable for a downstream referee and never treats timeout as
    evidence of equivalence.
    """
    import z3

    reference = normalize_operations(reference_operations)
    candidate = normalize_operations(candidate_operations)
    if timeout_ms <= 0:
        raise ValueError("timeout_ms must be positive")

    state = z3.BitVec("qphase_verify_state", 64)
    reference_expr = _target_z3(reference, state, z3)
    candidate_expr = _target_z3(candidate, state, z3)
    solver = z3.Solver()
    solver.set("timeout", int(timeout_ms))
    solver.add(reference_expr != candidate_expr)
    verdict = solver.check()

    common = {
        "schema_version": 1,
        "method": "z3-bitvector-miter",
        "input_bits": 64,
        "domain": "all 64-bit packed states; upper 58 bits are preserved",
        "reference_operations": [
            {"name": name, "targets": list(targets)} for name, targets in reference
        ],
        "candidate_operations": [
            {"name": name, "targets": list(targets)} for name, targets in candidate
        ],
    }
    if verdict == z3.unsat:
        return {**common, "status": "equivalent", "proof": "unsat", "counterexample": None}
    if verdict == z3.sat:
        model = solver.model()
        witness = V.s64(model.eval(state, model_completion=True).as_long())
        return {**common, "status": "not-equivalent", "proof": None, "counterexample": witness}
    return {
        **common, "status": "unresolved", "proof": None, "counterexample": None,
        "reason": solver.reason_unknown(),
    }

