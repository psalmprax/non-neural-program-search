"""Resource accounting and hard budgets for the QPhase-N circuit backend.

The production-facing default is at most 61 allocated qubits. The lower-level
semantic/referee module remains variable-width so it can test wider encodings.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

import qphase_n as Q


@dataclass(frozen=True)
class QuantumResourceBudget:
    max_qubits: int | None = 61
    max_gates: int | None = None
    max_two_qubit_gates: int | None = None
    max_depth: int | None = None
    max_t_depth: int | None = None
    max_ancilla_qubits: int | None = None

    def __post_init__(self):
        for name, value in asdict(self).items():
            if value is not None and (isinstance(value, bool) or int(value) != value or value < 0):
                raise ValueError(f"{name} must be a non-negative integer or None")
        if self.max_qubits == 0:
            raise ValueError("max_qubits must be at least one")

    @classmethod
    def from_value(cls, value):
        if value is None:
            return cls()
        if isinstance(value, cls):
            return value
        if isinstance(value, dict):
            return cls(**value)
        raise TypeError("resource_budget must be QuantumResourceBudget or a dictionary")


def estimate_resources(operations: Iterable, *, n_qubits: int,
                       ancilla_qubits: int = 0) -> dict:
    n = Q._validate_n(n_qubits)
    ops = Q.normalize_operations(operations)
    Q._validate_targets(ops, n)
    if isinstance(ancilla_qubits, bool) or int(ancilla_qubits) != ancilla_qubits:
        raise ValueError("ancilla_qubits must be an integer")
    if ancilla_qubits < 0 or ancilla_qubits > n:
        raise ValueError("ancilla_qubits must be between zero and n_qubits")

    availability = [0] * n
    t_layers = set()
    for name, targets in ops:
        layer = max((availability[q] for q in targets), default=0) + 1
        for qubit in targets:
            availability[qubit] = layer
        if name in {"t", "tdg"}:
            t_layers.add(layer)

    active = {qubit for _, targets in ops for qubit in targets}
    gate_count = len(ops)
    two_qubit = sum(name == "cx" for name, _ in ops)
    t_count = sum(name in {"t", "tdg"} for name, _ in ops)
    return {
        "allocated_qubits": n,
        "logical_qubits": n - ancilla_qubits,
        "ancilla_qubits": ancilla_qubits,
        "active_qubits": len(active),
        "gate_count": gate_count,
        "single_qubit_gates": gate_count - two_qubit,
        "two_qubit_gates": two_qubit,
        "t_count": t_count,
        "depth_estimate": max(availability, default=0),
        "t_depth_estimate": len(t_layers),
    }


def budget_violations(resources: dict, budget: QuantumResourceBudget) -> list[str]:
    comparisons = (
        ("allocated_qubits", "max_qubits"),
        ("gate_count", "max_gates"),
        ("two_qubit_gates", "max_two_qubit_gates"),
        ("depth_estimate", "max_depth"),
        ("t_depth_estimate", "max_t_depth"),
        ("ancilla_qubits", "max_ancilla_qubits"),
    )
    failures = []
    for metric, limit_name in comparisons:
        limit = getattr(budget, limit_name)
        if limit is not None and resources[metric] > limit:
            failures.append(f"{metric}={resources[metric]} exceeds {limit_name}={limit}")
    return failures
