"""Circuit-level gauge-extraction compiler and single-fault audit for BBS QEC.

This independent module turns a binary inner-product BBS matrix into repeated
weight-two gauge measurements, verifies each measurement circuit by Heisenberg
pullback, and enumerates every single Pauli/measurement fault in a Pauli-frame
model. It reports whether a single fault is distinguishable by the resulting
centre-syndrome time history and final perfect syndrome.

The model is deliberately explicit: no coherent noise, leakage, crosstalk,
non-Markovian drift, or hardware calibration. It is a fault-location audit,
not a threshold or hardware claim.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import product
from typing import Any, Sequence

from constructive_qec import _algebra, _parity, _reduce


def _raw_gauge_pairs(matrix: Sequence[Sequence[int]]) -> tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]:
    rows, cols = len(matrix), len(matrix[0])
    positions = {(i, j): q for q, (i, j) in enumerate(
        ( (i, j) for i in range(rows) for j in range(cols) if int(matrix[i][j]) )
    )}
    x_pairs: list[tuple[int, int]] = []
    z_pairs: list[tuple[int, int]] = []
    for i in range(rows):
        cells = [positions[(i, j)] for j in range(cols) if (i, j) in positions]
        x_pairs.extend(zip(cells, cells[1:]))
    for j in range(cols):
        cells = [positions[(i, j)] for i in range(rows) if (i, j) in positions]
        z_pairs.extend(zip(cells, cells[1:]))
    return tuple(x_pairs), tuple(z_pairs)


def _pair_masks(pairs: Sequence[tuple[int, int]]) -> tuple[int, ...]:
    return tuple((1 << a) | (1 << b) for a, b in pairs)


def _xor_selected(basis: Sequence[int], coefficients: int) -> int:
    result = 0
    for index, value in enumerate(basis):
        if (coefficients >> index) & 1:
            result ^= value
    return result


def _coordinates_in_generators(target: int, generators: Sequence[int]) -> int:
    """Return coefficient bits expressing target as XOR of independent generators."""
    echelon: dict[int, tuple[int, int]] = {}
    for index, generator in enumerate(generators):
        value, coefficients = int(generator), 1 << index
        for pivot in sorted(echelon, reverse=True):
            if (value >> pivot) & 1:
                row, row_coefficients = echelon[pivot]
                value ^= row
                coefficients ^= row_coefficients
        if value:
            pivot = value.bit_length() - 1
            if pivot in echelon:
                raise ArithmeticError("coordinate elimination produced a duplicate pivot")
            echelon[pivot] = (value, coefficients)
    value, coefficients = int(target), 0
    for pivot in sorted(echelon, reverse=True):
        if (value >> pivot) & 1:
            row, row_coefficients = echelon[pivot]
            value ^= row
            coefficients ^= row_coefficients
    if value:
        raise ArithmeticError("centre generator is outside the raw measurement-generator span")
    return coefficients


def _center_coefficients(matrix: Sequence[Sequence[int]], x_pairs, z_pairs):
    """Express independently derived centre generators in the raw gauge-measurement basis."""
    gx, gz = _pair_masks(x_pairs), _pair_masks(z_pairs)
    algebra = _algebra(matrix)
    # The algebra referee derives the centre from independent bases of the gauge
    # spaces. Convert those centre operators into combinations of the actual
    # measured weight-two generators. This is an exact GF(2) coordinate solve,
    # not a numerical rank comparison.
    x_centres = tuple(algebra["sx"])
    z_centres = tuple(algebra["sz"])
    x_combos = tuple(_coordinates_in_generators(center, gx) for center in x_centres)
    z_combos = tuple(_coordinates_in_generators(center, gz) for center in z_centres)
    if tuple(_xor_selected(gx, combo) for combo in x_combos) != x_centres:
        raise ArithmeticError("X centre-to-measurement coordinate certificate failed")
    if tuple(_xor_selected(gz, combo) for combo in z_combos) != z_centres:
        raise ArithmeticError("Z centre-to-measurement coordinate certificate failed")
    return x_combos, z_combos, x_centres, z_centres


def _append(ops: list[dict], kind: str, qubits: Sequence[int], **fields) -> None:
    ops.append({"kind": kind, "qubits": tuple(int(q) for q in qubits), **fields})


def compile_gauge_schedule(
    matrix: Sequence[Sequence[int]],
    *,
    rounds: int = 2,
    x_direction: str = "ancilla_control",
    ancilla_budget: int | None = None,
) -> dict[str, Any]:
    """Compile repeated X/Z weight-two gauge measurements.

    The ancilla pool is configurable from one up to max(n_X,n_Z). Gauge checks
    are measured in sequential batches, reusing ancillas between batches. With
    a full pool, each axis needs two CNOT layers; smaller pools trade ancillas
    for extra batches and idle exposure. X checks support either an ancilla-
    control |+> measurement or an H-conjugated data-control |0> measurement;
    Z checks use data-control/ancilla-target with |0> preparation and Z readout.

    IDLE fault locations are inserted for every inactive data and ancilla
    qubit in each schedule slot, including preparation, CNOT, basis-rotation
    and readout slots. This makes ancilla waiting time part of the fault model.
    """
    if isinstance(rounds, bool) or not isinstance(rounds, int) or rounds < 1:
        raise ValueError("rounds must be a positive integer")
    if x_direction not in ("ancilla_control", "data_control"):
        raise ValueError("x_direction must be 'ancilla_control' or 'data_control'")
    x_pairs, z_pairs = _raw_gauge_pairs(matrix)
    x_combos, z_combos, x_centres, z_centres = _center_coefficients(matrix, x_pairs, z_pairs)
    alg = _algebra(matrix)
    n = alg["n"]
    maximum_ancillas = max(len(x_pairs), len(z_pairs))
    if ancilla_budget is None:
        n_ancillas = maximum_ancillas
    elif isinstance(ancilla_budget, bool) or not isinstance(ancilla_budget, int) or not 1 <= ancilla_budget <= maximum_ancillas:
        raise ValueError(f"ancilla_budget must be in [1, {maximum_ancillas}]")
    else:
        n_ancillas = ancilla_budget
    ops: list[dict] = []
    measurement_records: list[dict] = []
    slot = 0

    def idle_slot(
        active_data: set[int],
        name: str,
        active_ancillas: set[int] | None = None,
    ) -> None:
        """Insert explicit idle locations for every inactive data and ancilla qubit."""
        nonlocal slot
        active_ancillas = active_ancillas or set()
        for q in range(n):
            if q not in active_data:
                _append(ops, "IDLE", (q,), slot=slot, slot_name=name, qubit_role="data")
        for ancilla_index in range(n_ancillas):
            if ancilla_index not in active_ancillas:
                _append(
                    ops, "IDLE", (n + ancilla_index,), slot=slot,
                    slot_name=name, qubit_role="ancilla",
                )
        slot += 1

    def phase(axis: str, pairs: Sequence[tuple[int, int]], round_index: int) -> None:
        nonlocal slot
        batch_size = n_ancillas
        batches = [list(range(begin, min(begin + batch_size, len(pairs))))
                   for begin in range(0, len(pairs), batch_size)]

        if axis == "X" and x_direction == "data_control":
            # H^{⊗n} maps the desired XX checks to ZZ. The |0> ancillas,
            # data->ancilla CNOTs and Z readout then measure original XX.
            for q in range(n):
                _append(ops, "H", (q,), round=round_index, axis=axis,
                        basis_change="X_to_Z", slot=slot)
            idle_slot(set(range(n)), f"r{round_index}-X-data-basis-in", active_ancillas=set())

        for batch_index, gauge_indices in enumerate(batches):
            # A bounded ancilla pool is reused across batches. All checks in
            # one batch receive distinct ancillas; the next batch begins only
            # after their measurements, so reset is explicit.
            for gauge_index in gauge_indices:
                local_ancilla = gauge_index % batch_size
                anc = n + local_ancilla
                prep = "RESET_PLUS" if axis == "X" and x_direction == "ancilla_control" else "RESET_ZERO"
                _append(ops, prep, (anc,), round=round_index, axis=axis,
                        gauge_index=gauge_index, batch_index=batch_index, slot=slot)
            idle_slot(set(), f"r{round_index}-{axis}-b{batch_index}-prep", active_ancillas={gauge_index % batch_size for gauge_index in gauge_indices})

            for endpoint in (0, 1):
                active: set[int] = set()
                cnot_ops: list[dict] = []
                for gauge_index in gauge_indices:
                    a, b = pairs[gauge_index]
                    data_q = (a, b)[endpoint]
                    local_ancilla = gauge_index % batch_size
                    anc = n + local_ancilla
                    active.add(data_q)
                    if axis == "X" and x_direction == "ancilla_control":
                        control, target = anc, data_q
                    else:
                        # Standard Z-parity measurement, or an X check after
                        # conjugating every data qubit by H.
                        control, target = data_q, anc
                    cnot_ops.append({
                        "kind": "CX", "qubits": (control, target),
                        "round": round_index, "axis": axis, "gauge_index": gauge_index,
                        "batch_index": batch_index, "slot": slot,
                        "slot_name": f"r{round_index}-{axis}-b{batch_index}-cx{endpoint}",
                    })
                # Within a path, each endpoint is unique in its layer. Batching
                # also prevents two checks from sharing the same reused ancilla.
                touched = [q for op in cnot_ops for q in op["qubits"]]
                if len(touched) != len(set(touched)):
                    raise ArithmeticError(f"{axis} gauge batch {batch_index} layer {endpoint} has a qubit conflict")
                ops.extend(cnot_ops)
                idle_slot(active, f"r{round_index}-{axis}-b{batch_index}-cx{endpoint}", active_ancillas={q - n for op in cnot_ops for q in op["qubits"] if q >= n})

            if axis == "X" and x_direction == "ancilla_control":
                for gauge_index in gauge_indices:
                    anc = n + (gauge_index % batch_size)
                    _append(ops, "H", (anc,), round=round_index, axis=axis,
                            gauge_index=gauge_index, batch_index=batch_index, slot=slot)
                idle_slot(set(), f"r{round_index}-{axis}-b{batch_index}-basis-rotation", active_ancillas={gauge_index % batch_size for gauge_index in gauge_indices})

            for gauge_index in gauge_indices:
                anc = n + (gauge_index % batch_size)
                measurement_id = len(measurement_records)
                _append(
                    ops, "MEASURE_Z", (anc,), round=round_index, axis=axis,
                    gauge_index=gauge_index, batch_index=batch_index,
                    measurement_id=measurement_id, slot=slot,
                )
                measurement_records.append({
                    "measurement_id": measurement_id, "round": round_index,
                    "axis": axis, "gauge_index": gauge_index, "ancilla": anc,
                    "batch_index": batch_index,
                })
            idle_slot(set(), f"r{round_index}-{axis}-b{batch_index}-readout", active_ancillas={gauge_index % batch_size for gauge_index in gauge_indices})

        if axis == "X" and x_direction == "data_control":
            for q in range(n):
                _append(ops, "H", (q,), round=round_index, axis=axis,
                        basis_change="Z_to_X", slot=slot)
            idle_slot(set(range(n)), f"r{round_index}-X-data-basis-out", active_ancillas=set())

    for round_index in range(rounds):
        phase("X", x_pairs, round_index)
        phase("Z", z_pairs, round_index)

    return {
        "status": "COMPILED",
        "matrix": [list(map(int, row)) for row in matrix],
        "n_data": n,
        "n_ancillas": n_ancillas,
        "n_total_qubits": n + n_ancillas,
        "rounds": rounds,
        "x_direction": x_direction,
        "ancilla_budget": n_ancillas,
        "x_gauge_pairs": [list(pair) for pair in x_pairs],
        "z_gauge_pairs": [list(pair) for pair in z_pairs],
        "x_center_combinations": list(x_combos),
        "z_center_combinations": list(z_combos),
        "x_center_masks": list(x_centres),
        "z_center_masks": list(z_centres),
        "center_bits_per_round": len(x_centres) + len(z_centres),
        "measurement_records": measurement_records,
        "operations": ops,
        "gate_counts": {
            "cx": sum(op["kind"] == "CX" for op in ops),
            "h": sum(op["kind"] == "H" for op in ops),
            "reset": sum(op["kind"] in ("RESET_PLUS", "RESET_ZERO") for op in ops),
            "measurement": sum(op["kind"] == "MEASURE_Z" for op in ops),
            "idle_data_locations": sum(op["kind"] == "IDLE" and op["qubits"][0] < n for op in ops),
            "idle_ancilla_locations": sum(op["kind"] == "IDLE" and op["qubits"][0] >= n for op in ops),
            "idle_locations": sum(op["kind"] == "IDLE" for op in ops),
        },
        "cnot_layers_per_round": 2 * (
            (len(x_pairs) + n_ancillas - 1) // n_ancillas
            + (len(z_pairs) + n_ancillas - 1) // n_ancillas
        ),
        "scope": "Pauli gauge measurements, ideal encoded initial state and perfect final centre readout; explicit data/ancilla idle locations, no non-Pauli noise",
    }


def _conjugate_cx(x: int, z: int, control: int, target: int) -> tuple[int, int]:
    if (x >> control) & 1:
        x ^= 1 << target
    if (z >> target) & 1:
        z ^= 1 << control
    return x, z


def _heisenberg_measurement(schedule: dict, measurement_id: int) -> dict[str, Any]:
    """Pull MZ on the ancilla backwards to the reset-prepared state."""
    ops = schedule["operations"]
    index = next(i for i, op in enumerate(ops)
                 if op["kind"] == "MEASURE_Z" and op["measurement_id"] == measurement_id)
    record = schedule["measurement_records"][measurement_id]
    anc = record["ancilla"]
    x, z = 0, 1 << anc
    reset_index = max(
        i for i, op in enumerate(ops[:index])
        if op["kind"] in ("RESET_PLUS", "RESET_ZERO") and op["qubits"] == (anc,)
    )
    for op in reversed(ops[reset_index + 1:index]):
        kind, qubits = op["kind"], op["qubits"]
        if kind == "H":
            q = qubits[0]
            xb, zb = (x >> q) & 1, (z >> q) & 1
            if xb != zb:
                x ^= 1 << q
                z ^= 1 << q
        elif kind == "CX":
            x, z = _conjugate_cx(x, z, qubits[0], qubits[1])
    data_mask_x = x & ((1 << schedule["n_data"]) - 1)
    data_mask_z = z & ((1 << schedule["n_data"]) - 1)
    anc_x, anc_z = (x >> schedule["n_data"]) & ((1 << schedule["n_ancillas"]) - 1), (z >> schedule["n_data"]) & ((1 << schedule["n_ancillas"]) - 1)
    expected_axis = record["axis"]
    if expected_axis == "X" and schedule["x_direction"] == "data_control":
        # The pullback above reaches the state after the global H^{⊗n}
        # pre-rotation (which precedes the ancilla reset). Translate it back
        # to the original data basis by swapping every data X/Z component.
        data_mask_x, data_mask_z = data_mask_z, data_mask_x
    expected_x = _pair_masks((tuple(schedule["x_gauge_pairs"][record["gauge_index"]]),))[0] if expected_axis == "X" else 0
    expected_z = _pair_masks((tuple(schedule["z_gauge_pairs"][record["gauge_index"]]),))[0] if expected_axis == "Z" else 0
    gauge_bit = 1 << (anc - schedule["n_data"])
    expected_ancilla = (
        "X" if expected_axis == "X" and schedule["x_direction"] == "ancilla_control"
        else "Z"
    )
    if expected_ancilla == "X":
        allowed_prepared = (1 << schedule["n_ancillas"]) - 1
        ancilla_valid = bool(anc_x & gauge_bit) and (anc_x & ~allowed_prepared) == 0 and anc_z == 0
    else:
        allowed_prepared = (1 << schedule["n_ancillas"]) - 1
        ancilla_valid = bool(anc_z & gauge_bit) and (anc_z & ~allowed_prepared) == 0 and anc_x == 0
    expected_ok = data_mask_x == expected_x and data_mask_z == expected_z and ancilla_valid
    return {
        "measurement_id": measurement_id,
        "axis": expected_axis,
        "data_x_mask": data_mask_x,
        "data_z_mask": data_mask_z,
        "ancilla_x_mask": anc_x,
        "ancilla_z_mask": anc_z,
        "expected_data_x_mask": expected_x,
        "expected_data_z_mask": expected_z,
        "expected_ancilla_stabilizer": expected_ancilla,
        "valid": bool(expected_ok),
    }


def verify_gauge_schedule(schedule: dict) -> dict[str, Any]:
    """Verify every gauge measurement and layer's qubit exclusivity."""
    operations = schedule["operations"]
    measurements = [
        _heisenberg_measurement(schedule, rec["measurement_id"])
        for rec in schedule["measurement_records"]
    ]
    layer_groups: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for op in operations:
        if op["kind"] == "CX":
            layer_groups[(op["slot"], op["slot_name"])].append(op)
    conflicts = []
    for layer, gates in layer_groups.items():
        qubits = [q for op in gates for q in op["qubits"]]
        if len(qubits) != len(set(qubits)):
            conflicts.append({"layer": layer, "qubits": qubits})
    return {
        "status": "VALID" if all(m["valid"] for m in measurements) and not conflicts else "INVALID",
        "measurements_checked": len(measurements),
        "invalid_measurements": [m for m in measurements if not m["valid"]],
        "layer_conflicts": conflicts,
    }


def _apply_pauli(x: int, z: int, qubit: int, pauli: str) -> tuple[int, int]:
    if pauli in ("X", "Y"):
        x ^= 1 << qubit
    if pauli in ("Z", "Y"):
        z ^= 1 << qubit
    return x, z


def _pauli_alternatives(two_qubit: bool):
    if not two_qubit:
        return ("X", "Y", "Z")
    return tuple(
        (a, b)
        for a, b in product(("I", "X", "Y", "Z"), repeat=2)
        if not (a == "I" and b == "I")
    )


def _run_fault(schedule: dict, fault: dict | None = None) -> dict[str, Any]:
    n_data = schedule["n_data"]
    x = z = 0
    raw = [0] * len(schedule["measurement_records"])
    for op_index, op in enumerate(schedule["operations"]):
        kind = op["kind"]
        qs = op["qubits"]
        if kind in ("RESET_PLUS", "RESET_ZERO"):
            q = qs[0]
            x &= ~(1 << q)
            z &= ~(1 << q)
        elif kind == "H":
            q = qs[0]
            xb, zb = (x >> q) & 1, (z >> q) & 1
            if xb != zb:
                x ^= 1 << q
                z ^= 1 << q
        elif kind == "CX":
            x, z = _conjugate_cx(x, z, qs[0], qs[1])
        elif kind == "MEASURE_Z":
            q = qs[0]
            raw[op["measurement_id"]] = (x >> q) & 1
            x &= ~(1 << q)
            z &= ~(1 << q)
        elif kind == "IDLE":
            pass
        else:
            raise ValueError(f"unsupported schedule operation {kind!r}")

        if fault is not None and fault["op_index"] == op_index:
            if fault["kind"] == "MEAS_FLIP":
                raw[op["measurement_id"]] ^= 1
            else:
                for q, pauli in zip(qs, fault["paulis"]):
                    x, z = _apply_pauli(x, z, q, pauli)

    x_results = [0] * schedule["rounds"]
    z_results = [0] * schedule["rounds"]
    for rec in schedule["measurement_records"]:
        if rec["axis"] == "X":
            x_results[rec["round"]] |= raw[rec["measurement_id"]] << rec["gauge_index"]
        else:
            z_results[rec["round"]] |= raw[rec["measurement_id"]] << rec["gauge_index"]

    round_syndromes = []
    for round_index in range(schedule["rounds"]):
        sx = [_parity(x_results[round_index] & combo) for combo in schedule["x_center_combinations"]]
        sz = [_parity(z_results[round_index] & combo) for combo in schedule["z_center_combinations"]]
        round_syndromes.append(tuple(sx + sz))

    final_x_data = x & ((1 << n_data) - 1)
    final_z_data = z & ((1 << n_data) - 1)
    final_syndrome = tuple(
        [_parity(final_z_data & check) for check in schedule["x_center_masks"]]
        + [_parity(final_x_data & check) for check in schedule["z_center_masks"]]
    )
    detectors: list[int] = []
    previous = tuple(0 for _ in range(schedule["center_bits_per_round"]))
    for syndrome in round_syndromes:
        detectors.extend(a ^ b for a, b in zip(syndrome, previous))
        previous = syndrome
    detectors.extend(a ^ b for a, b in zip(final_syndrome, previous))

    algebra = _algebra(schedule["matrix"])
    logical_class = (
        _reduce(final_x_data, algebra["gx_basis"]),
        _reduce(final_z_data, algebra["gz_basis"]),
    )
    return {
        "detector_signature": tuple(detectors),
        "logical_class": logical_class,
        "final_x_error": final_x_data,
        "final_z_error": final_z_data,
        "round_syndromes": round_syndromes,
        "final_syndrome": final_syndrome,
    }


def enumerate_single_faults(schedule: dict) -> list[dict[str, Any]]:
    """Enumerate all single reset, H, CNOT, data/ancilla-idle and measurement faults."""
    events = []
    for op_index, op in enumerate(schedule["operations"]):
        kind, qs = op["kind"], op["qubits"]
        if kind == "CX":
            alternatives = _pauli_alternatives(two_qubit=True)
            weight = 1.0 / len(alternatives)
            for pair in alternatives:
                fault = {
                    "op_index": op_index, "kind": "PAULI",
                    "paulis": pair, "category": "two_qubit", "weight": weight,
                }
                result = _run_fault(schedule, fault)
                events.append({**fault, **result})
        elif kind in ("RESET_PLUS", "RESET_ZERO", "H", "IDLE"):
            alternatives = _pauli_alternatives(two_qubit=False)
            weight = 1.0 / 3.0
            category = "reset" if kind.startswith("RESET") else "single_qubit" if kind == "H" else "idle"
            for pauli in alternatives:
                fault = {
                    "op_index": op_index, "kind": "PAULI",
                    "paulis": (pauli,), "category": category, "weight": weight,
                }
                result = _run_fault(schedule, fault)
                events.append({**fault, **result})
        elif kind == "MEASURE_Z":
            fault = {
                "op_index": op_index, "kind": "MEAS_FLIP",
                "paulis": (), "category": "measurement", "weight": 1.0,
            }
            result = _run_fault(schedule, fault)
            events.append({**fault, **result})
    return events


def audit_single_fault_tolerance(schedule: dict) -> dict[str, Any]:
    """Group single faults by detector history and logical class under uniform p.

    For a nonzero detector signature, the ideal decoder picks the largest
    single-fault mass among logical classes. For the zero signature, a unit
    no-fault prior is included in the identity class. The returned coefficient
    is the exact O(p) MAP logical-failure coefficient in this one-fault model.
    """
    events = enumerate_single_faults(schedule)
    grouped: dict[tuple[int, ...], dict[tuple[int, int], float]] = defaultdict(lambda: defaultdict(float))
    identity = (0, 0)
    zero_signature = tuple(0 for _ in range((schedule["rounds"] + 1) * schedule["center_bits_per_round"]))
    grouped[zero_signature][identity] += 1.0
    undetected = 0
    categories: dict[str, int] = defaultdict(int)
    for event in events:
        signature = event["detector_signature"]
        logical_class = event["logical_class"]
        grouped[signature][logical_class] += event["weight"]
        categories[event["category"]] += 1
        if signature == zero_signature and logical_class != identity:
            undetected += 1

    coefficient = 0.0
    ambiguous_signatures = 0
    for signature, classes in grouped.items():
        masses = list(classes.values())
        if signature == zero_signature:
            # At zero syndrome, the no-fault identity class has O(1) prior
            # probability. Every non-identity logical class is therefore an
            # undetected first-order failure; do not let an unscaled sum of
            # fault weights displace the no-fault prior.
            coefficient += sum(mass for logical_class, mass in classes.items()
                               if logical_class != identity)
        else:
            # Every class at a nonzero syndrome is O(p); an ML decoder picks
            # the class with the largest first-order coefficient.
            total = sum(masses)
            maximum = max(masses) if masses else 0.0
            coefficient += total - maximum
        if sum(mass > 0.0 for mass in masses) > 1:
            ambiguous_signatures += 1

    return {
        "status": "SINGLE_FAULT_AUDITED",
        "fault_event_count": len(events),
        "fault_events_by_category": dict(sorted(categories.items())),
        "zero_signature_undetected_nontrivial_fault_events": undetected,
        "ambiguous_detector_signatures": ambiguous_signatures,
        "single_fault_logical_failure_coefficient": coefficient,
        "detector_bits_per_round": schedule["center_bits_per_round"],
        "detector_bits_total": (schedule["rounds"] + 1) * schedule["center_bits_per_round"],
        "scope": "exact single-fault enumeration including data and ancilla idles; uniform fault-location rate p; perfect final centre readout; no multi-fault combinations",
    }


__all__ = [
    "compile_gauge_schedule", "verify_gauge_schedule",
    "enumerate_single_faults", "audit_single_fault_tolerance",
]
