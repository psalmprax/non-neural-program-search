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
    coupling_map: tuple[tuple[int, int], ...] | None = None
    max_routing_swaps: int | None = None
    max_routed_two_qubit_gates: int | None = None

    def __post_init__(self):
        numeric = (
            "max_qubits", "max_gates", "max_two_qubit_gates", "max_depth",
            "max_t_depth", "max_ancilla_qubits", "max_routing_swaps",
            "max_routed_two_qubit_gates",
        )
        for name in numeric:
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or int(value) != value or value < 0
            ):
                raise ValueError(f"{name} must be a non-negative integer or None")
        if self.max_qubits == 0:
            raise ValueError("max_qubits must be at least one")
        if self.coupling_map is not None:
            normalized = []
            seen = set()
            for edge in self.coupling_map:
                if len(edge) != 2:
                    raise ValueError("each coupling_map edge must contain two qubit indices")
                left, right = edge
                if (isinstance(left, bool) or isinstance(right, bool) or
                        int(left) != left or int(right) != right or
                        left < 0 or right < 0 or left == right):
                    raise ValueError("coupling_map edges need distinct non-negative integer indices")
                normalized_edge = tuple(sorted((int(left), int(right))))
                if normalized_edge in seen:
                    raise ValueError("coupling_map contains a duplicate undirected edge")
                seen.add(normalized_edge)
                normalized.append(normalized_edge)
            object.__setattr__(self, "coupling_map", tuple(normalized))
        elif self.max_routing_swaps is not None or self.max_routed_two_qubit_gates is not None:
            raise ValueError("routing budgets require a coupling_map")

    @classmethod
    def from_value(cls, value):
        if value is None:
            return cls()
        if isinstance(value, cls):
            return value
        if isinstance(value, dict):
            return cls(**value)
        raise TypeError("resource_budget must be QuantumResourceBudget or a dictionary")


def _shortest_path_length(adjacency, start, goal):
    if start == goal:
        return 0
    queue = [(start, 0)]
    visited = {start}
    for node, distance in queue:
        for neighbor in adjacency.get(node, ()):
            if neighbor == goal:
                return distance + 1
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, distance + 1))
    return None


def _routing_estimate(operations, n_qubits, coupling_map):
    adjacency = {q: set() for q in range(n_qubits)}
    for left, right in coupling_map:
        if left >= n_qubits or right >= n_qubits:
            raise ValueError("coupling_map contains a qubit outside n_qubits")
        adjacency[left].add(right)
        adjacency[right].add(left)

    swaps = 0
    unreachable = []
    for index, (name, targets) in enumerate(operations):
        if name != "cx":
            continue
        control, target = targets
        distance = _shortest_path_length(adjacency, control, target)
        if distance is None:
            unreachable.append({"gate_index": index, "control": control, "target": target})
        elif distance > 1:
            # Route one endpoint next to the other, execute CX, then restore
            # the original logical-to-physical placement. Each SWAP is three CXs.
            swaps += 2 * (distance - 1)

    feasible = not unreachable
    return {
        "routing_feasible": feasible,
        "unroutable_cx_gates": unreachable,
        "routing_swap_estimate": swaps if feasible else None,
        "routed_two_qubit_gate_estimate": (
            sum(name == "cx" for name, _ in operations) + 3 * swaps
            if feasible else None
        ),
        "routing_model": "per-CX shortest-path route-and-restore; undirected coupling; SWAP=3 CX",
    }


def estimate_resources(operations: Iterable, *, n_qubits: int,
                       ancilla_qubits: int = 0, coupling_map=None) -> dict:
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

    active_indices = sorted({qubit for _, targets in ops for qubit in targets})
    active = set(active_indices)
    active_map = {original: compact for compact, original in enumerate(active_indices)}
    gate_count = len(ops)
    two_qubit = sum(name == "cx" for name, _ in ops)
    t_count = sum(name in {"t", "tdg"} for name, _ in ops)
    resources = {
        "allocated_qubits": n,
        "logical_qubits": n - ancilla_qubits,
        "ancilla_qubits": ancilla_qubits,
        "active_qubits": len(active),
        "active_qubit_indices": active_indices,
        "active_qubit_map": active_map,
        "inactive_qubits": n - len(active),
        "active_subcircuit_width": len(active),
        "gate_count": gate_count,
        "single_qubit_gates": gate_count - two_qubit,
        "two_qubit_gates": two_qubit,
        "t_count": t_count,
        "depth_estimate": max(availability, default=0),
        "t_depth_estimate": len(t_layers),
    }
    if coupling_map is not None:
        resources.update(_routing_estimate(ops, n, coupling_map))
    else:
        resources.update({
            "routing_feasible": None,
            "unroutable_cx_gates": [],
            "routing_swap_estimate": None,
            "routed_two_qubit_gate_estimate": None,
            "routing_model": None,
        })
    return resources


def budget_violations(resources: dict, budget: QuantumResourceBudget) -> list[str]:
    comparisons = (
        ("allocated_qubits", "max_qubits"),
        ("gate_count", "max_gates"),
        ("two_qubit_gates", "max_two_qubit_gates"),
        ("depth_estimate", "max_depth"),
        ("t_depth_estimate", "max_t_depth"),
        ("ancilla_qubits", "max_ancilla_qubits"),
        ("routing_swap_estimate", "max_routing_swaps"),
        ("routed_two_qubit_gate_estimate", "max_routed_two_qubit_gates"),
    )
    failures = []
    if budget.coupling_map is not None and resources["routing_feasible"] is False:
        failures.append("circuit contains CX gates unreachable on the configured coupling_map")
    for metric, limit_name in comparisons:
        limit = getattr(budget, limit_name)
        if limit is None:
            continue
        value = resources.get(metric)
        if value is None:
            failures.append(f"{metric} cannot be estimated under the configured resource policy")
        elif value > limit:
            failures.append(f"{metric}={value} exceeds {limit_name}={limit}")
    return failures



def compact_active_subcircuit(operations: Iterable, *, n_qubits: int) -> dict:
    """Return a compact renumbering of touched wires plus explicit pass-throughs.

    This compacts only the active subcircuit. Untouched logical wires are
    returned separately as identity/pass-through wires; they are not discarded
    from the semantics of the original n-qubit operation.
    """
    n = Q._validate_n(n_qubits)
    ops = Q.normalize_operations(operations)
    Q._validate_targets(ops, n)
    active = sorted({q for _, targets in ops for q in targets})
    mapping = {original: compact for compact, original in enumerate(active)}
    compact_ops = tuple(
        (name, tuple(mapping[q] for q in targets))
        for name, targets in ops
    )
    active_set = set(active)
    return {
        "active_subcircuit_width": len(active),
        "active_original_qubits": active,
        "wire_map_original_to_compact": mapping,
        "operations": [
            {"name": name, "targets": list(targets)}
            for name, targets in compact_ops
        ],
        "pass_through_qubits": [q for q in range(n) if q not in active_set],
        "pass_through_semantics": "untouched wires remain identity/pass-through; not removed from the full-register contract",
    }
