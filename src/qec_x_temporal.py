"""Repeated-round subsystem extraction and circuit-derived detector decoding.

Version 0.2.0 (7 December 2026) repairs four faults of 0.1.0, recorded in
docs/check_6bbdc0d.md:

* 0.1.0 mixed X-type and Z-type checks in the same layers. For every bounded
  Bacon-Shor size except 2x2 the resulting circuit did not measure its checks:
  noiseless outcomes were random. Checks are now extracted in two blocks (all
  X-type, then all Z-type) and every circuit is verified by pulling each
  measured operator back through it; an invalid circuit raises.
* Each check now visits its data qubits in an order that keeps the error left
  by one helper-qubit fault as light as possible modulo the gauge group.
* Scoring uses an ideal final stabilizer readout and the commutation of the
  remaining data error with the bare logical operators. 0.1.0 counted every
  error that was not exactly a gauge operator, including errors a next round
  would have corrected.
* The decoder works on a merged detector model, ranks by the fault priors,
  and searches every explanation of at most two faults exactly. An exact
  maximum-likelihood table decoder is available for small models.
"""
from __future__ import annotations

from dataclasses import asdict
from itertools import combinations
import hashlib
import json
import math
import time
from typing import Mapping, Sequence

from qec_x import _parse_pauli_string, _rref, _stabilizer_vector, _symplectic_product
from qec_x_categorical import exact_categorical_ml_decoder_table
from qec_x_advanced import (
    CircuitNoiseModel, _nullspace, _operator_string, _phase_aware_center, decode_graphlike_mwpm,
    simulate_circuit_level_noise, verify_subsystem_code, wilson_interval,
)
from scientific_search import ScientificBudget, ScientificCandidate, StageEvidence

TEMPORAL_VALIDATOR_VERSION = "qec-x-temporal-detector-loop-0.2.0"
_MAX_HOOK_GROUP_RANK = 16


def subsystem_center_generators(gauge_generators: Sequence[str], *, n_qubits: int) -> list[str]:
    """Derive a deterministic +1 centre basis from +1 Pauli gauge generators."""
    parsed = [_parse_pauli_string(str(row).upper(), n_qubits) for row in gauge_generators]
    basis, error = _phase_aware_center(parsed, n_qubits)
    if error:
        raise ValueError(error)
    centre = []
    for pivot in sorted(basis):
        x_mask, z_mask, phase = basis[pivot]
        if phase != 0:
            raise ValueError("the derived centre contains a non-+1 Hermitian generator")
        symbols = []
        for qubit in range(n_qubits):
            x_bit, z_bit = (x_mask >> qubit) & 1, (z_mask >> qubit) & 1
            symbols.append("Y" if x_bit and z_bit else "X" if x_bit else "Z" if z_bit else "I")
        centre.append("".join(symbols))
    return centre


def subsystem_bare_logical_operators(gauge_generators: Sequence[str], *, n_qubits: int) -> list[str]:
    """Representatives of the bare logical operators: C(G) modulo the centre.

    Every returned Pauli commutes with all gauge generators and is not a centre
    element; there are 2k of them for k logical qubits. A Pauli that commutes
    with the centre is a gauge operator (acts trivially on the logical qubits)
    exactly when it commutes with all of these. Their commutation bits are the
    logical observables used for scoring.
    """
    parsed = [_parse_pauli_string(str(row).upper(), n_qubits) for row in gauge_generators]
    constraint_rows = [gz | (gx << n_qubits) for gx, gz in parsed]
    centraliser = _nullspace(constraint_rows, 2 * n_qubits)
    basis, error = _phase_aware_center(parsed, n_qubits)
    if error:
        raise ValueError(error)
    chosen = [_stabilizer_vector((op[0], op[1]), n_qubits) for op in basis.values()]
    logicals = []
    for vector in centraliser:
        reduced, pivots = _rref(chosen, 2 * n_qubits)
        remainder = vector
        for row, pivot in zip(reduced, pivots):
            if (remainder >> pivot) & 1:
                remainder ^= row
        if remainder:
            chosen.append(vector)
            mask = (1 << n_qubits) - 1
            logicals.append(_operator_string(vector & mask, vector >> n_qubits, n_qubits))
    return logicals


def _observable_mask(pauli_string: str, logical_masks: Sequence[tuple[int, int]]) -> int:
    x_mask, z_mask = _frame_masks(pauli_string)
    value = 0
    for index, logical in enumerate(logical_masks):
        if _symplectic_product((x_mask, z_mask), logical):
            value |= 1 << index
    return value


def _support(pauli: str) -> list[int]:
    return [q for q, symbol in enumerate(pauli) if symbol != "I"]


def _append_layer(circuit: list[dict], gates: Sequence[dict], idle_qubits: Sequence[int]) -> None:
    occupied = set()
    for gate in gates:
        qubits = tuple(gate["qubits"])
        if any(q in occupied for q in qubits):
            raise ValueError("extraction schedule has overlapping gates in one layer")
        occupied.update(qubits)
    circuit.extend(dict(gate) for gate in gates)
    for qubit in sorted(idle_qubits):
        if qubit not in occupied:
            circuit.append({"op": "IDLE", "qubits": [qubit]})


def _pure_axis_gauge_elements(parsed: Sequence[tuple[int, int]], axis: str) -> list[int] | None:
    """All gauge-group elements that are products of `axis` Paulis only, as data-qubit masks.

    Returns None when the subgroup has more than 2**16 elements; the caller
    then keeps the natural qubit order and reports that it is not hook-aware.
    """
    basis: list[tuple[int, int]] = []     # (other-axis part, own-axis part), reduced on the first
    pure: list[int] = []
    for x_mask, z_mask in parsed:
        other, own = (z_mask, x_mask) if axis == "X" else (x_mask, z_mask)
        for basis_other, basis_own in basis:
            pivot = basis_other & -basis_other
            if other & pivot:
                other ^= basis_other
                own ^= basis_own
        if other:
            basis.append((other, own))
        elif own:
            pure.append(own)
    independent: list[int] = []
    for mask in pure:
        for row in independent:
            pivot = row & -row
            if mask & pivot:
                mask ^= row
        if mask:
            independent.append(mask)
    if len(independent) > _MAX_HOOK_GROUP_RANK:
        return None
    elements = [0]
    for row in independent:
        elements += [value ^ row for value in elements]
    return elements


def _reduced_weight(mask: int, group_elements: Sequence[int]) -> int:
    return min((mask ^ element).bit_count() for element in group_elements)


def _hook_aware_order(support: Sequence[int], group_elements: Sequence[int] | None):
    """Minimize the worst partial-check hook weight modulo same-axis gauges.

    Small checks use an exact subset dynamic program: minimize maximum reduced
    prefix weight, then total reduced prefix weight, then lexicographic order.
    Large check/group spaces use a deterministic greedy fallback.
    """
    support = tuple(int(qubit) for qubit in support)
    if group_elements is None:
        return list(support), None
    count = len(support)
    if count <= 1:
        return list(support), 0

    subset_count = 1 << count
    if count <= 12 and len(group_elements) * subset_count <= 1_000_000:
        prefix_weights = [0] * subset_count
        for subset in range(1, subset_count):
            mask = 0
            for index, qubit in enumerate(support):
                if (subset >> index) & 1:
                    mask |= 1 << qubit
            prefix_weights[subset] = _reduced_weight(mask, group_elements)

        # The full set is the completed check, not a hook prefix.
        best: dict[int, tuple[int, int, tuple[int, ...]]] = {0: (0, 0, ())}
        full = subset_count - 1
        for subset in range(1, subset_count):
            chosen = None
            for index, qubit in enumerate(support):
                bit = 1 << index
                if not (subset & bit):
                    continue
                previous_score = best[subset ^ bit]
                if subset == full:
                    score = (
                        previous_score[0],
                        previous_score[1],
                        previous_score[2] + (qubit,),
                    )
                else:
                    weight = prefix_weights[subset]
                    score = (
                        max(previous_score[0], weight),
                        previous_score[1] + weight,
                        previous_score[2] + (qubit,),
                    )
                if chosen is None or score < chosen:
                    chosen = score
            if chosen is None:
                raise ArithmeticError("hook-order dynamic program produced no predecessor")
            best[subset] = chosen
        worst, _total, path = best[full]
        return list(path), worst

    order, prefix, remaining = [], 0, list(support)
    worst = 0
    while remaining:
        next_qubit = min(
            remaining,
            key=lambda qubit: (
                _reduced_weight(prefix | (1 << qubit), group_elements),
                qubit,
            ),
        )
        order.append(next_qubit)
        remaining.remove(next_qubit)
        prefix |= 1 << next_qubit
        if remaining:
            worst = max(worst, _reduced_weight(prefix, group_elements))
    return order, worst


def verify_extraction_circuit(extraction: Mapping) -> dict:
    """Check that every measurement of an extraction circuit measures its declared check.

    Each measured single-qubit operator is pulled back through the circuit
    (Heisenberg picture). A valid extraction leaves exactly the declared check
    on the data qubits; whatever it leaves on a helper qubit must be absorbed
    by that helper's reset (Z for |0>, X for |+>). Any other operator on a
    reset means the outcome is random even without noise. A Pauli-frame
    simulation cannot see this, because it assumes noiseless outcomes are fixed.
    """
    circuit = extraction["circuit"]
    n_total, n_data = extraction["n_total_qubits"], extraction["n_data_qubits"]
    checks, measurements = extraction["stabilizer_generators"], extraction["measurements"]
    violations, checked = [], 0
    for index, operation in enumerate(circuit):
        if operation["op"] not in ("MZ", "MX"):
            continue
        checked += 1
        qubit = operation["qubits"][0]
        x_bits, z_bits = [0] * n_total, [0] * n_total
        (z_bits if operation["op"] == "MZ" else x_bits)[qubit] = 1
        problem = None
        for earlier in range(index - 1, -1, -1):
            gate = circuit[earlier]
            name = gate["op"]
            if name == "CX":
                control, target = gate["qubits"]
                x_bits[target] ^= x_bits[control]
                z_bits[control] ^= z_bits[target]
            elif name == "H":
                q = gate["qubits"][0]
                x_bits[q], z_bits[q] = z_bits[q], x_bits[q]
            elif name == "S":
                q = gate["qubits"][0]
                z_bits[q] ^= x_bits[q]
            elif name in ("R0", "R+"):
                q = gate["qubits"][0]
                found = (x_bits[q], z_bits[q])
                if found == (0, 0):
                    continue
                if found != ((0, 1) if name == "R0" else (1, 0)):
                    problem = {"at_operation": earlier, "reset": name, "qubit": q}
                    break
                x_bits[q] = z_bits[q] = 0
            elif name in ("MZ", "MX"):
                q = gate["qubits"][0]
                if x_bits[q] or z_bits[q]:
                    problem = {"at_operation": earlier, "measurement": name, "qubit": q}
                    break
        measurement_id = str(operation.get("measurement_id", index))
        metadata = measurements[measurement_id]
        if metadata.get("kind", "check") == "flag":
            declared = "I" * n_data
        else:
            declared = checks[metadata["check"]]
        pulled = _operator_string(sum(bit << q for q, bit in enumerate(x_bits[:n_data])),
                                  sum(bit << q for q, bit in enumerate(z_bits[:n_data])), n_data)
        if problem is None and (any(x_bits[n_data:]) or any(z_bits[n_data:])):
            problem = {"left_on_helper_qubits": True}
        if problem is None and pulled != declared:
            problem = {"pulled_back_data_operator": pulled}
        if problem is not None:
            violations.append({"measurement_id": measurement_id, "declared_check": declared, **problem})
    return {"status": "VALID" if not violations else "INVALID", "method": "operator pull-back",
            "measurements_checked": checked, "violations": violations}


def build_subsystem_extraction_circuit(
    gauge_generators: Sequence[str], *, n_data_qubits: int, rounds: int = 3,
    flag_mode: str = "none", final_readout_mode: str = "ideal_stabilizer",
) -> dict:
    """Compile repeated direct extraction of CSS subsystem stabilizer-centre checks.

    One round is: reset the X-check helpers in |+>; all CNOT gates of the
    X-type checks (helper controls); measure those helpers in X and reset the
    Z-check helpers in |0>; all CNOT gates of the Z-type checks (data
    controls); measure those helpers in Z. X-type and Z-type checks are never
    mixed in one block, which is what makes the circuit measure commuting
    checks correctly. Inside a block, gates are layered greedily; a check
    waits when its next data qubit is busy, so its qubit order is kept.

    Detectors compare consecutive measurements. The default adds an ideal
    terminal stabilizer readout. The optional noisy_stabilizer_round mode
    appends one additional full noisy syndrome-extraction round instead; it
    does not perform direct data-qubit logical-basis readout.
    """
    if isinstance(n_data_qubits, bool) or not isinstance(n_data_qubits, int) or n_data_qubits < 1:
        raise ValueError("n_data_qubits must be a positive integer")
    if isinstance(rounds, bool) or not isinstance(rounds, int) or rounds < 2:
        raise ValueError("rounds must be an integer >= 2 for temporal detectors")
    if flag_mode not in ("none", "staggered"):
        raise ValueError("flag_mode must be none or staggered")
    if final_readout_mode not in ("ideal_stabilizer", "noisy_stabilizer_round"):
        raise ValueError("invalid final_readout_mode")
    syndrome_rounds_total = rounds + (1 if final_readout_mode == "noisy_stabilizer_round" else 0)
    generators = [str(row).upper() for row in gauge_generators]
    if not generators:
        raise ValueError("at least one gauge generator is required")
    for index, row in enumerate(generators):
        if len(row) != n_data_qubits or any(symbol not in "IXYZ" for symbol in row):
            raise ValueError(f"gauge_generators[{index}] is not a valid {n_data_qubits}-qubit Pauli string")

    checks = subsystem_center_generators(generators, n_qubits=n_data_qubits)
    if not checks:
        raise ValueError("supplied gauge group has no nontrivial centre")
    axes = []
    for index, check in enumerate(checks):
        found = set(check) - {"I"}
        if not found or len(found) != 1 or not found.issubset({"X", "Z"}):
            raise ValueError(f"centre generator {index} is not X-only or Z-only; mixed-Pauli extraction is not implemented")
        axes.append(next(iter(found)))

    parsed_gauge = [_parse_pauli_string(row, n_data_qubits) for row in generators]
    axis_groups = {axis: _pure_axis_gauge_elements(parsed_gauge, axis) for axis in ("X", "Z")}
    orders, hook_weights = [], []
    for check, axis in zip(checks, axes):
        order, worst = _hook_aware_order(_support(check), axis_groups[axis])
        orders.append(order)
        hook_weights.append(worst)

    n_checks = len(checks)
    n_total = n_data_qubits + n_checks
    data_qubits = list(range(n_data_qubits))
    ancillas = [n_data_qubits + i for i in range(n_checks)]
    by_axis = {axis: [i for i in range(n_checks) if axes[i] == axis] for axis in ("X", "Z")}
    if flag_mode == "staggered":
        # Overlapping flags: F_j and F_(j+1) bracket data CNOT j. F_(j+1)
        # is turned on just before the data CNOT; F_j is turned off and
        # measured just after it. The bank is reused between checks.
        #
        # This is an experimental candidate gadget, not the full
        # Chao-Reichardt t-FT protocol (initial flag rounds and its proven
        # correction procedure are not implemented here).
        max_check_weight = max(len(order) for order in orders)
        flag_count = max_check_weight + 1
        flag_ancillas = list(range(n_data_qubits + n_checks,
                                   n_data_qubits + n_checks + flag_count))
        n_total = n_data_qubits + n_checks + flag_count
        circuit, detectors, measurements = [], {}, {}
        layers_per_round, cx_slots_per_round = [], []
        layer_total = 0

        def append_slot(op: str, qubits: Sequence[int], **fields) -> None:
            nonlocal layer_total
            ordered_qubits = tuple(int(qubit) for qubit in qubits)
            active = set(ordered_qubits)
            circuit.append({"op": op, "qubits": list(ordered_qubits), **fields})
            for inactive in range(n_total):
                if inactive not in active:
                    circuit.append({
                        "op": "IDLE", "qubits": [inactive],
                        "slot": layer_total,
                        "slot_name": "flagged-" + op.lower() + "-idle",
                    })
            layer_total += 1

        for round_index in range(syndrome_rounds_total):
            round_start = layer_total
            cnot_count = 0
            for axis in ("X", "Z"):
                for check_index in by_axis[axis]:
                    syndrome_ancilla = ancillas[check_index]
                    check_flags = flag_ancillas[:len(orders[check_index]) + 1]
                    flag_reset = "R0" if axis == "X" else "R+"
                    flag_measurement = "MZ" if axis == "X" else "MX"

                    append_slot("R+" if axis == "X" else "R0",
                                (syndrome_ancilla,),
                                round=round_index, check=check_index, role="syndrome")
                    for flag_index, flag_ancilla in enumerate(check_flags):
                        append_slot(flag_reset, (flag_ancilla,),
                                    round=round_index, check=check_index,
                                    flag_index=flag_index, role="flag_reset")

                    first_flag = check_flags[0]
                    append_slot("CX",
                                (syndrome_ancilla, first_flag) if axis == "X" else (first_flag, syndrome_ancilla),
                                round=round_index, check=check_index, flag_index=0, role="flag_on")
                    cnot_count += 1

                    for gate_index, data_qubit in enumerate(orders[check_index]):
                        current_flag = check_flags[gate_index]
                        next_flag = check_flags[gate_index + 1]
                        append_slot("CX",
                                    (syndrome_ancilla, next_flag) if axis == "X" else (next_flag, syndrome_ancilla),
                                    round=round_index, check=check_index,
                                    flag_index=gate_index + 1, role="flag_on")
                        append_slot("CX",
                                    (syndrome_ancilla, data_qubit) if axis == "X" else (data_qubit, syndrome_ancilla),
                                    round=round_index, check=check_index,
                                    gate_index=gate_index, data_qubit=data_qubit, role="data")
                        append_slot("CX",
                                    (syndrome_ancilla, current_flag) if axis == "X" else (current_flag, syndrome_ancilla),
                                    round=round_index, check=check_index,
                                    flag_index=gate_index, role="flag_off")
                        cnot_count += 3

                        flag_id = f"f.r{round_index}.c{check_index}.g{gate_index}"
                        append_slot(flag_measurement, (current_flag,),
                                    measurement_id=flag_id, round=round_index,
                                    check=check_index, gate_index=gate_index,
                                    data_qubit=data_qubit, role="flag_readout")
                        measurements[flag_id] = {
                            "kind": "flag", "round": round_index, "check": check_index,
                            "axis": axis, "data_qubit": data_qubit, "expected": 0,
                        }
                        detectors[f"d.flag.r{round_index}.c{check_index}.g{gate_index}"] = [flag_id]

                    final_index = len(orders[check_index])
                    final_flag = check_flags[final_index]
                    append_slot("CX",
                                (syndrome_ancilla, final_flag) if axis == "X" else (final_flag, syndrome_ancilla),
                                round=round_index, check=check_index,
                                flag_index=final_index, role="flag_off")
                    cnot_count += 1
                    final_id = f"f.r{round_index}.c{check_index}.g{final_index}"
                    append_slot(flag_measurement, (final_flag,),
                                measurement_id=final_id, round=round_index,
                                check=check_index, gate_index=final_index,
                                role="flag_readout")
                    measurements[final_id] = {
                        "kind": "flag", "round": round_index, "check": check_index,
                        "axis": axis, "data_qubit": None, "expected": 0,
                    }
                    detectors[f"d.flag.r{round_index}.c{check_index}.g{final_index}"] = [final_id]

                    syndrome_id = f"r{round_index}.c{check_index}"
                    append_slot("MX" if axis == "X" else "MZ",
                                (syndrome_ancilla,), measurement_id=syndrome_id,
                                round=round_index, check=check_index, role="syndrome_readout")
                    measurements[syndrome_id] = {
                        "kind": "check", "round": round_index,
                        "check": check_index, "axis": axis,
                    }
                    detectors[f"d.r{round_index}.c{check_index}"] = (
                        [syndrome_id] if round_index == 0
                        else [f"r{round_index - 1}.c{check_index}", syndrome_id]
                    )
            layers_per_round.append(layer_total - round_start)
            cx_slots_per_round.append(cnot_count)

        detector_ids = list(detectors)
        final_detectors = (
            {
                f"d.final.c{i}": {
                    "last_measurement": f"r{syndrome_rounds_total - 1}.c{i}", "check": i
                }
                for i in range(n_checks)
            }
            if final_readout_mode == "ideal_stabilizer" else {}
        )
        logicals = subsystem_bare_logical_operators(generators, n_qubits=n_data_qubits)
        extraction = {
            "schema_version": 3, "validator": TEMPORAL_VALIDATOR_VERSION,
            "rounds": rounds, "syndrome_rounds_total": syndrome_rounds_total,
            "final_readout_mode": final_readout_mode,
            "n_data_qubits": n_data_qubits,
            "n_ancilla_qubits": n_checks + flag_count,
            "n_syndrome_ancilla_qubits": n_checks,
            "n_flag_ancilla_qubits": flag_count,
            "n_total_qubits": n_total,
            "stabilizer_generators": checks, "circuit": circuit,
            "measurements": measurements, "detectors": detectors,
            "final_detectors": final_detectors,
            "detector_ids": detector_ids + list(final_detectors),
            "logical_operators": logicals,
            "schedule": {
                "flag_mode": "staggered",
                "final_readout_mode": final_readout_mode,
                "syndrome_rounds_total": syndrome_rounds_total,
                "check_weights": [len(_support(row)) for row in checks],
                "check_axes": axes, "check_qubit_order": orders,
                "hook_weight_modulo_gauge": hook_weights,
                "blocks": ["X", "Z"], "layers_per_round": layers_per_round,
                "layers_total": layer_total,
                "cx_slots_per_round": cx_slots_per_round,
                "ancillas": ancillas, "flag_ancillas": flag_ancillas,
                "flag_measurements_per_round": sum(len(order) + 1 for order in orders),
            },
            "assumptions": [
                "initial data block is in the +1 eigenspace of every extracted stabilizer",
                "each centre generator is X-only or Z-only",
                "one syndrome ancilla is used per independent stabilizer generator",
                "a flag bank has one more ancilla than the maximum stabilizer weight",
                "each data CNOT is bracketed by an overlapping pair of flag couplings",
                "flags are measured only after their coupling pairs are closed",
                (
                    "the last stabilizer check uses an ideal readout"
                    if final_readout_mode == "ideal_stabilizer"
                    else "an extra noisy stabilizer-extraction round replaces the ideal final check"
                ),
                "leakage and non-Pauli noise are not modelled",
                "this is not the full Chao-Reichardt t-fault-tolerant protocol and has no general t-FT proof",
            ],
        }
        extraction["validity"] = verify_extraction_circuit(extraction)
        if extraction["validity"]["status"] != "VALID":
            raise RuntimeError(
                "staggered flagged extraction schedule is invalid: "
                f"{extraction['validity']['violations'][:2]}"
            )
        return extraction
    circuit, detectors, measurements = [], {}, {}
    layers_per_round, layer_total = [], 0

    def block_layers(axis: str) -> list[list[dict]]:
        queues = {i: list(orders[i]) for i in by_axis[axis]}
        layers = []
        while any(queues.values()):
            busy, layer = set(), []
            for i in by_axis[axis]:
                if not queues[i] or queues[i][0] in busy:
                    continue                      # wait: the check keeps its qubit order
                data_qubit = queues[i].pop(0)
                busy.add(data_qubit)
                pair = [ancillas[i], data_qubit] if axis == "X" else [data_qubit, ancillas[i]]
                layer.append({"op": "CX", "qubits": pair})
            if not layer:
                raise RuntimeError("could not construct a conflict-free extraction layer")
            layers.append(layer)
        return layers

    def measure(axis: str, round_index: int) -> list[dict]:
        operations = []
        for i in by_axis[axis]:
            measurement_id = f"r{round_index}.c{i}"
            operations.append({"op": "MX" if axis == "X" else "MZ", "qubits": [ancillas[i]],
                               "measurement_id": measurement_id})
            measurements[measurement_id] = {"round": round_index, "check": i, "axis": axis}
            detectors[f"d.r{round_index}.c{i}"] = (
                [measurement_id] if round_index == 0 else [f"r{round_index - 1}.c{i}", measurement_id])
        return operations

    x_helpers = [ancillas[i] for i in by_axis["X"]]
    z_helpers = [ancillas[i] for i in by_axis["Z"]]
    for round_index in range(syndrome_rounds_total):
        layers_here = 0
        if by_axis["X"]:
            _append_layer(circuit, [{"op": "R+", "qubits": [a]} for a in x_helpers], data_qubits)
            layers_here += 1
            for layer in block_layers("X"):
                _append_layer(circuit, layer, data_qubits + x_helpers)
                layers_here += 1
        middle = measure("X", round_index) + [{"op": "R0", "qubits": [a]} for a in z_helpers]
        if middle:
            _append_layer(circuit, middle, data_qubits)
            layers_here += 1
        if by_axis["Z"]:
            for layer in block_layers("Z"):
                _append_layer(circuit, layer, data_qubits + z_helpers)
                layers_here += 1
            _append_layer(circuit, measure("Z", round_index), data_qubits)
            layers_here += 1
        layers_per_round.append(layers_here)
        layer_total += layers_here

    detector_ids = [
        f"d.r{r}.c{i}" for r in range(syndrome_rounds_total) for i in range(n_checks)
    ]
    final_detectors = (
        {
            f"d.final.c{i}": {
                "last_measurement": f"r{syndrome_rounds_total - 1}.c{i}", "check": i
            }
            for i in range(n_checks)
        }
        if final_readout_mode == "ideal_stabilizer" else {}
    )
    logicals = subsystem_bare_logical_operators(generators, n_qubits=n_data_qubits)
    extraction = {
        "schema_version": 2, "validator": TEMPORAL_VALIDATOR_VERSION,
        "rounds": rounds, "syndrome_rounds_total": syndrome_rounds_total,
        "final_readout_mode": final_readout_mode,
        "n_data_qubits": n_data_qubits,
        "n_ancilla_qubits": n_checks, "n_total_qubits": n_total,
        "stabilizer_generators": checks, "circuit": circuit,
        "measurements": measurements, "detectors": {key: detectors[key] for key in detector_ids},
        "final_detectors": final_detectors,
        "detector_ids": detector_ids + list(final_detectors),
        "logical_operators": logicals,
        "schedule": {"check_weights": [len(_support(row)) for row in checks],
                     "check_axes": axes, "check_qubit_order": orders,
                     "hook_weight_modulo_gauge": hook_weights,
                     "blocks": [axis for axis in ("X", "Z") if by_axis[axis]],
                     "layers_per_round": layers_per_round, "layers_total": layer_total,
                     "cx_layers_per_round": [count - (1 if by_axis["X"] else 0) - (1 if by_axis["Z"] else 0)
                                             - (1 if (by_axis["X"] or by_axis["Z"]) else 0)
                                             for count in layers_per_round],
                     "ancilla_qubits": ancillas, "flag_mode": "none",
                     "final_readout_mode": final_readout_mode,
                     "syndrome_rounds_total": syndrome_rounds_total},
        "assumptions": [
            "initial data block is in the +1 eigenspace of every extracted stabilizer",
            "each centre generator is X-only or Z-only",
            "one dedicated ancilla is used per independent stabilizer generator",
            "reset, measurement and idle operations are explicit circuit locations",
            "X-type and Z-type checks are extracted in separate blocks",
            (
                "the final detector of each check uses an ideal stabilizer readout"
                if final_readout_mode == "ideal_stabilizer"
                else "an extra noisy stabilizer-extraction round replaces the ideal terminal readout"
            ),
        ],
    }
    extraction["validity"] = verify_extraction_circuit(extraction)
    if extraction["validity"]["status"] != "VALID":
        raise RuntimeError("extraction schedule does not measure the declared checks: "
                           f"{extraction['validity']['violations'][:2]}")
    return extraction


def _fault_key(location: int, fault_type: str, pauli: str | None) -> tuple:
    return int(location), str(fault_type), pauli


def _enumerate_fault_events(circuit: Sequence[Mapping], noise: CircuitNoiseModel) -> list[dict]:
    events = []
    one_paulis = ("X", "Y", "Z")
    two_paulis = tuple(a + b for a in "IXYZ" for b in "IXYZ" if a + b != "II")

    def add(location, fault_type, qubits, pauli, probability, placement):
        if probability > 0:
            events.append({"event_index": len(events), "location": location,
                           "event_group": f"location-{location}",
                           "fault_type": fault_type, "qubits": list(qubits),
                           "pauli": pauli, "probability": float(probability),
                           "placement": placement,
                           "fault_key": _fault_key(location, fault_type, pauli)})

    for location, raw in enumerate(circuit):
        op, qubits = str(raw["op"]).upper(), list(raw["qubits"])
        if op in ("H", "S"):
            for pauli in one_paulis:
                add(location, "one_qubit_depolarizing", qubits, pauli,
                    noise.one_qubit_depolarizing / 3, "after")
        elif op == "CX":
            for pauli in two_paulis:
                add(location, "two_qubit_depolarizing", qubits, pauli,
                    noise.two_qubit_depolarizing / 15, "after")
        elif op == "IDLE":
            for pauli in one_paulis:
                add(location, "idle_depolarizing", qubits, pauli,
                    noise.idle_depolarizing / 3, "after")
        elif op in ("R0", "R+"):
            for pauli in one_paulis:
                add(location, "reset_pauli", qubits, pauli, noise.reset_error / 3, "after")
        elif op in ("MZ", "MX"):
            add(location, "measurement_flip", qubits, None, noise.measurement_flip, "before")
        elif op == "CORRELATED_PAULI":
            add(location, "correlated_pauli", qubits, str(raw.get("pauli", "")).upper(),
                raw.get("probability", 1.0), "explicit")
    return events


def _circuit_with_single_fault(circuit: Sequence[Mapping], event: Mapping) -> list[dict]:
    augmented = []
    location, placement = int(event["location"]), event["placement"]
    for index, raw in enumerate(circuit):
        operation = dict(raw)
        if operation["op"] == "CORRELATED_PAULI":
            operation["probability"] = 0.0
        if index == location and placement == "before":
            anti_commuting = "X" if operation["op"] == "MZ" else "Z"
            augmented.append({"op": "CORRELATED_PAULI", "qubits": event["qubits"],
                              "pauli": anti_commuting, "probability": 1.0})
        if index == location and placement == "explicit":
            operation["probability"] = 1.0
        augmented.append(operation)
        if index == location and placement == "after":
            augmented.append({"op": "CORRELATED_PAULI", "qubits": event["qubits"],
                              "pauli": event["pauli"], "probability": 1.0})
    return augmented


def _frame_masks(pauli_string: str) -> tuple[int, int]:
    x_mask = z_mask = 0
    for qubit, symbol in enumerate(pauli_string):
        if symbol in ("X", "Y"):
            x_mask |= 1 << qubit
        if symbol in ("Z", "Y"):
            z_mask |= 1 << qubit
    return x_mask, z_mask


def _is_gauge_equivalent(pauli_string: str, gauge_generators: Sequence[str]) -> bool:
    n = len(pauli_string)
    x_mask, z_mask = _frame_masks(pauli_string)
    residual = _stabilizer_vector((x_mask, z_mask), n)
    gauge_vectors = []
    for generator in gauge_generators:
        gx, gz = _parse_pauli_string(generator, n)
        gauge_vectors.append(_stabilizer_vector((gx, gz), n))
    reduced, pivots = _rref(gauge_vectors, 2 * n)
    for row, pivot in zip(reduced, pivots):
        if (residual >> pivot) & 1:
            residual ^= row
    return residual == 0


def _all_detector_bits(extraction: Mapping, sampled: Mapping) -> list[int]:
    """Circuit detectors followed by the final detectors, in ``detector_ids`` order.

    The final detector of a check is its last measured value XOR the value an
    ideal readout of that check would give on the final data error, which is
    whether the data error anticommutes with the check.
    """
    n = extraction["n_data_qubits"]
    bits = [sampled["detector_events"][key] for key in extraction["detectors"]]
    frame = _frame_masks(sampled["final_pauli_frame"][:n])
    for final in extraction["final_detectors"].values():
        check = _parse_pauli_string(extraction["stabilizer_generators"][final["check"]], n)
        ideal = _symplectic_product(frame, check)
        bits.append(sampled["measurements"][final["last_measurement"]] ^ ideal)
    return bits


def _fault_event_audit_descriptor(event: Mapping) -> dict:
    """Return bounded, reviewable physical provenance for one fault alternative."""
    return {
        "fault_event_index": int(event["event_index"]),
        "location": int(event["location"]),
        "event_group": str(event["event_group"]),
        "fault_type": str(event["fault_type"]),
        "qubits": [int(qubit) for qubit in event["qubits"]],
        "pauli": event.get("pauli"),
        "probability": float(event["probability"]),
        "placement": str(event["placement"]),
        "data_pauli": event.get("data_pauli"),
    }


def _single_fault_audit(
    events: Sequence[Mapping],
    merged: Sequence[Mapping],
    detector_ids: Sequence[str],
    *,
    max_signature_examples: int = 32,
    max_events_per_variable: int = 8,
) -> dict:
    """Summarize undetected/ambiguous first-order faults with physical provenance.

    Counts and probability-floor semantics are unchanged. Examples are
    bounded and point back to original event indexes so the complete unmerged
    detector model remains the source of truth.
    """
    if isinstance(max_signature_examples, bool) or not isinstance(max_signature_examples, int) or max_signature_examples < 0:
        raise ValueError("max_signature_examples must be a non-negative integer")
    if isinstance(max_events_per_variable, bool) or not isinstance(max_events_per_variable, int) or max_events_per_variable < 1:
        raise ValueError("max_events_per_variable must be a positive integer")

    event_by_index = {int(event["event_index"]): event for event in events}

    def member_details(variable):
        indexes = [int(index) for index in variable["member_events"]]
        samples = [
            _fault_event_audit_descriptor(event_by_index[index])
            for index in indexes[:max_events_per_variable]
            if index in event_by_index
        ]
        return {
            "variable_index": int(variable["variable_index"]),
            "observable_mask": int(variable["observable_mask"]),
            "merged_independent_marginal_probability": float(variable["probability"]),
            "member_event_count": len(indexes),
            "member_events_truncated": len(indexes) > max_events_per_variable,
            "member_event_examples": samples,
        }

    by_signature: dict[int, list[Mapping]] = {}
    for variable in merged:
        by_signature.setdefault(int(variable["detector_signature_mask"]), []).append(variable)

    undetected_events = 0
    undetected_mass = 0.0
    ambiguous_events = 0
    ambiguous_mass = 0.0
    undetected_examples = []
    ambiguous_examples = []
    undetected_truncated = False
    ambiguous_truncated = False
    ambiguous_signature_groups = 0

    for signature_mask, variables in sorted(by_signature.items()):
        ordered = sorted(
            variables,
            key=lambda variable: (
                -float(variable["probability"]),
                int(variable["observable_mask"]),
                int(variable["variable_index"]),
            ),
        )
        if signature_mask == 0:
            logical_variables = [
                variable for variable in ordered if int(variable["observable_mask"]) != 0
            ]
            undetected_events += sum(len(variable["member_events"]) for variable in logical_variables)
            undetected_mass += sum(float(variable["probability"]) for variable in logical_variables)
            for variable in logical_variables:
                if len(undetected_examples) < max_signature_examples:
                    example = member_details(variable)
                    undetected_examples.append(example)
                    undetected_truncated = undetected_truncated or example["member_events_truncated"]
                else:
                    undetected_truncated = True
            continue

        if len(ordered) <= 1:
            continue
        preferred, *alternatives = ordered
        ambiguous_signature_groups += 1
        ambiguous_events += sum(len(variable["member_events"]) for variable in alternatives)
        ambiguous_mass += sum(float(variable["probability"]) for variable in alternatives)
        if len(ambiguous_examples) >= max_signature_examples:
            ambiguous_truncated = True
            continue

        detector_indices = [
            index for index in range(len(detector_ids))
            if (signature_mask >> index) & 1
        ]
        preferred_details = member_details(preferred)
        alternative_details = [member_details(variable) for variable in alternatives]
        ambiguous_truncated = ambiguous_truncated or preferred_details["member_events_truncated"]
        ambiguous_truncated = ambiguous_truncated or any(
            item["member_events_truncated"] for item in alternative_details
        )
        ambiguous_examples.append({
            "detector_signature_mask": signature_mask,
            "detector_indices": detector_indices,
            "detector_ids": [str(detector_ids[index]) for index in detector_indices],
            "preferred_logical_explanation": preferred_details,
            "ambiguous_alternatives": alternative_details,
        })

    return {
        "undetected_logical_single_faults": undetected_events,
        "undetected_logical_probability": undetected_mass,
        "undetected_examples": undetected_examples,
        "undetected_examples_truncated": undetected_truncated,
        "ambiguous_single_faults": ambiguous_events,
        "ambiguous_probability": ambiguous_mass,
        "ambiguous_signature_groups": ambiguous_signature_groups,
        "ambiguous_examples": ambiguous_examples,
        "ambiguous_examples_truncated": ambiguous_truncated,
        "first_order_failure_floor": undetected_mass + ambiguous_mass,
        "audit_example_limits": {
            "max_signature_examples": max_signature_examples,
            "max_events_per_variable": max_events_per_variable,
        },
        "meaning": (
            "single faults that no decoder can get right under the supplied "
            "single-fault detector model; zero means this circuit tolerates "
            "any one fault of this noise model"
        ),
    }


def build_temporal_detector_error_model(
    extraction: Mapping, *, noise: CircuitNoiseModel, max_fault_events: int = 20_000
) -> dict:
    """Fault-inject every Pauli location and record its detectors and logical effect.

    Each fault event gets a space-time detector signature (circuit detectors
    and final detectors), the data error it leaves, and the logical
    observables that error flips. Events with the same signature and the same
    observables are indistinguishable to any decoder and are merged into one
    variable; events that fire no detector and flip no observable are dropped
    from the merged model. ``single_fault_audit`` reports the single faults no
    decoder can get right: those that flip an observable with no detector
    firing, and those that share a signature with a likelier fault that has a
    different logical effect.
    """
    if not isinstance(noise, CircuitNoiseModel):
        raise TypeError("noise must be a CircuitNoiseModel")
    if noise.leakage_rate or noise.leakage_spread_probability:
        return {"status": "UNRESOLVED",
                "reason": "leakage is flagged by the sampler but is not yet a detector-model variable",
                "fault_events": [], "detector_matrix": []}
    circuit, detectors = extraction.get("circuit"), extraction.get("detectors")
    if not isinstance(circuit, list) or not isinstance(detectors, Mapping):
        raise ValueError("extraction must contain a circuit list and detector mapping")
    for key in ("final_detectors", "detector_ids", "logical_operators", "stabilizer_generators"):
        if key not in extraction:
            raise ValueError(f"extraction lacks {key!r}; rebuild it with build_subsystem_extraction_circuit")
    events = _enumerate_fault_events(circuit, noise)
    if len(events) > max_fault_events:
        return {"status": "UNRESOLVED",
                "reason": f"fault-event count {len(events)} exceeds cap {max_fault_events}",
                "fault_event_count": len(events), "fault_events": [], "detector_matrix": []}

    n_total, n_data = extraction["n_total_qubits"], extraction["n_data_qubits"]
    logical_masks = [_parse_pauli_string(row, n_data) for row in extraction["logical_operators"]]
    ideal_circuit = [({**operation, "probability": 0.0}
                      if operation.get("op") == "CORRELATED_PAULI" else dict(operation))
                     for operation in circuit]
    ideal = simulate_circuit_level_noise(ideal_circuit, n_qubits=n_total,
                                         noise=CircuitNoiseModel(), seed=0, detectors=detectors)
    detector_ids = list(extraction["detector_ids"])
    ideal_bits = _all_detector_bits(extraction, ideal)
    matrix = [0] * len(detector_ids)
    for event in events:
        augmented = _circuit_with_single_fault(circuit, event)
        injected = simulate_circuit_level_noise(
            augmented, n_qubits=n_total, noise=CircuitNoiseModel(), seed=0, detectors=detectors
        )
        signature = [bit ^ ideal_bits[i] for i, bit in enumerate(_all_detector_bits(extraction, injected))]
        event["detector_signature"] = signature
        event["detector_signature_mask"] = sum(bit << i for i, bit in enumerate(signature))
        event["data_pauli"] = injected["final_pauli_frame"][:n_data]
        event["observable_mask"] = _observable_mask(event["data_pauli"], logical_masks)
        for detector_index, bit in enumerate(signature):
            if bit:
                matrix[detector_index] |= 1 << event["event_index"]

    merged_index: dict[tuple[int, int], int] = {}
    merged: list[dict] = []
    for event in events:
        key = (event["detector_signature_mask"], event["observable_mask"])
        if key == (0, 0):
            continue
        if key not in merged_index:
            merged_index[key] = len(merged)
            merged.append({"variable_index": len(merged), "detector_signature_mask": key[0],
                           "observable_mask": key[1], "probability": 0.0, "member_events": []})
        variable = merged[merged_index[key]]
        p_old, p_new = variable["probability"], event["probability"]
        variable["probability"] = p_old * (1 - p_new) + p_new * (1 - p_old)
        variable["member_events"].append(event["event_index"])
    merged_matrix = [0] * len(detector_ids)
    for variable in merged:
        for detector_index in range(len(detector_ids)):
            if (variable["detector_signature_mask"] >> detector_index) & 1:
                merged_matrix[detector_index] |= 1 << variable["variable_index"]

    single_fault_audit = _single_fault_audit(events, merged, detector_ids)
    return {
        "status": "BUILT", "validator": TEMPORAL_VALIDATOR_VERSION,
        "detector_ids": detector_ids, "detector_count": len(detector_ids),
        "fault_event_count": len(events), "fault_events": events,
        "detector_matrix": matrix, "detector_matrix_encoding": "integer bitmask rows over fault variables",
        "merged_faults": merged, "merged_fault_count": len(merged),
        "merged_detector_matrix": merged_matrix,
        "merged_fault_probabilities": [variable["probability"] for variable in merged],
        "observables": list(extraction["logical_operators"]),
        "single_fault_audit": single_fault_audit,
        "ideal_detector_signature": ideal_bits, "noise_model": asdict(noise),
        "limitations": [
            "independent Pauli faults and explicit correlated Pauli events are modelled",
            "leakage is not decoded",
            "the final detectors assume an ideal stabilizer readout after the last round",
            "mutually exclusive Pauli alternatives at one depolarizing location are represented by independent marginal DEM variables",
        ],
    }


def _solve_gf2(rows: Sequence[int], rhs: Sequence[int], n_variables: int) -> list[int] | None:
    if len(rows) != len(rhs):
        raise ValueError("rows and rhs must have equal lengths")
    work = [int(row) | ((int(value) & 1) << n_variables) for row, value in zip(rows, rhs)]
    pivots, rank = [], 0
    for column in range(n_variables):
        pivot = next((i for i in range(rank, len(work)) if (work[i] >> column) & 1), None)
        if pivot is None:
            continue
        work[rank], work[pivot] = work[pivot], work[rank]
        for i in range(len(work)):
            if i != rank and ((work[i] >> column) & 1):
                work[i] ^= work[rank]
        pivots.append(column)
        rank += 1
    rhs_bit = 1 << n_variables
    if any((row & ((1 << n_variables) - 1)) == 0 and (row & rhs_bit) for row in work):
        return None
    solution = [0] * n_variables
    for row, pivot in zip(work[:rank], pivots):
        solution[pivot] = 1 if row & rhs_bit else 0
    return solution


def decode_temporal_detector_bp_osd(
    detector_matrix: Sequence[int],
    syndrome: Sequence[int],
    fault_probabilities: Sequence[float],
    *,
    max_iterations: int = 40,
    osd_order: int = 2,
    osd_window: int = 20,
    flag_mode: str = "none",
) -> dict:
    """Decode a time-resolved detector record with heterogeneous BP+OSD priors.

    Candidates come from three sources: the belief-propagation hard decision
    when it reproduces the detector record, every explanation by at most two
    fault variables (exact search), and ordered-statistics solutions built
    from the variables belief propagation rates most likely to have fired.
    The candidate with the largest prior probability wins. The result is
    therefore the likeliest explanation whenever one of at most two variables
    exists; beyond that it is a heuristic.
    """
    rows, m = [int(row) for row in detector_matrix], len(fault_probabilities)
    if len(rows) != len(syndrome):
        raise ValueError("one syndrome bit is required per detector row")
    if any(row < 0 or row >> m for row in rows):
        raise ValueError("detector matrix contains variables outside the declared fault register")
    if any(bit not in (0, 1) for bit in syndrome):
        raise ValueError("syndrome must contain binary detector events")
    if any(isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1
           for p in fault_probabilities):
        raise ValueError("fault probabilities must be finite values in [0,1]")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise ValueError("max_iterations must be positive")
    if isinstance(osd_order, bool) or not isinstance(osd_order, int) or not 0 <= osd_order <= 4:
        raise ValueError("osd_order must be in [0,4]")
    if isinstance(osd_window, bool) or not isinstance(osd_window, int) or osd_window < 1:
        raise ValueError("osd_window must be positive")

    check_neighbours = [[v for v in range(m) if (row >> v) & 1] for row in rows]
    variable_neighbours = [[] for _ in range(m)]
    for check, neighbours in enumerate(check_neighbours):
        for variable in neighbours:
            variable_neighbours[variable].append(check)
    for check, neighbours in enumerate(check_neighbours):
        if not neighbours and syndrome[check]:
            return {"status": "NO_SOLUTION", "reason": "nonzero detector event on an empty DEM row"}
    if m == 0:
        if any(syndrome):
            return {"status": "NO_SOLUTION", "reason": "no fault variables can explain nonzero detector events"}
        return {"status": "DECODED", "method": "temporal detector BP+OSD",
                "correction_event_indices": [], "iterations": 0, "osd_patterns_tested": 1}

    eps = 1e-12
    priors = []
    for probability in fault_probabilities:
        clipped = min(1 - eps, max(eps, probability))
        priors.append(max(-60.0, min(60.0, math.log((1 - clipped) / clipped))))
    q_messages = {(c, v): priors[v] for c, ns in enumerate(check_neighbours) for v in ns}
    r_messages = {(c, v): 0.0 for c, ns in enumerate(check_neighbours) for v in ns}
    posterior = priors[:]
    target_mask = sum(bit << index for index, bit in enumerate(syndrome))
    bp_candidate, iterations = None, 0

    def syndrome_mask(error):
        return sum(((error & row).bit_count() & 1) << index for index, row in enumerate(rows))

    for iteration in range(1, max_iterations + 1):
        for check, neighbours in enumerate(check_neighbours):
            sign = -1.0 if syndrome[check] else 1.0
            for variable in neighbours:
                value = sign
                for other in neighbours:
                    if other != variable:
                        value *= math.tanh(q_messages[(check, other)] / 2.0)
                value = max(-0.999999999, min(0.999999999, value))
                r_messages[(check, variable)] = 2 * math.atanh(value)
        for variable, neighbours in enumerate(variable_neighbours):
            posterior[variable] = priors[variable] + sum(r_messages[(check, variable)] for check in neighbours)
        for check, neighbours in enumerate(check_neighbours):
            for variable in neighbours:
                q_messages[(check, variable)] = priors[variable] + sum(
                    r_messages[(other, variable)] for other in variable_neighbours[variable] if other != check
                )
        hard = sum((1 << variable) for variable, value in enumerate(posterior) if value < 0)
        iterations = iteration
        if syndrome_mask(hard) == target_mask:
            bp_candidate = hard
            break

    def score(candidate):
        # Cost relative to "no fault": the sum of log((1-p)/p) over the chosen variables.
        return sum(priors[variable] for variable in range(m) if (candidate >> variable) & 1)

    columns = [sum(((row >> variable) & 1) << check for check, row in enumerate(rows))
               for variable in range(m)]
    best, best_key = None, None

    def consider(candidate):
        nonlocal best, best_key
        key = (score(candidate), candidate.bit_count(), candidate)
        if best_key is None or key < best_key:
            best, best_key = candidate, key

    if bp_candidate is not None:
        consider(bp_candidate)

    # Exact search over every explanation by at most two variables.
    low_weight = 0
    if target_mask == 0:
        consider(0)
        low_weight += 1
    likeliest_with_column: dict[int, int] = {}
    for variable, column in enumerate(columns):
        current = likeliest_with_column.get(column)
        if current is None or priors[variable] < priors[current]:
            likeliest_with_column[column] = variable
    if target_mask and target_mask in likeliest_with_column:
        consider(1 << likeliest_with_column[target_mask])
        low_weight += 1
    for variable, column in enumerate(columns):
        partner = likeliest_with_column.get(column ^ target_mask)
        if partner is not None and partner != variable:
            consider((1 << variable) | (1 << partner))
            low_weight += 1

    # Ordered statistics: solve on the variables most likely to have fired.
    by_fault_likelihood = sorted(range(m), key=lambda v: (posterior[v], v))
    basis_variables, basis_columns = [], []
    for variable in by_fault_likelihood:
        if len(basis_variables) == len(rows):
            break
        if len(_rref(basis_columns + [columns[variable]], len(rows))[0]) > len(basis_columns):
            basis_variables.append(variable)
            basis_columns.append(columns[variable])
    rank = len(basis_variables)
    basis_set = set(basis_variables)
    nonbasis = [v for v in by_fault_likelihood if v not in basis_set]
    window = nonbasis[:min(len(nonbasis), osd_window)]
    check_rows_for_basis = [
        sum(((row >> variable) & 1) << index for index, variable in enumerate(basis_variables))
        for row in rows
    ]
    patterns_tested = 0
    for order in range(min(osd_order, len(window)) + 1):
        for subset in combinations(window, order):
            patterns_tested += 1
            residual = target_mask
            pattern_mask = 0
            for variable in subset:
                pattern_mask |= 1 << variable
                residual ^= columns[variable]
            rhs = [(residual >> check) & 1 for check in range(len(rows))]
            solution = _solve_gf2(check_rows_for_basis, rhs, rank)
            if solution is None:
                continue
            candidate = pattern_mask
            for index, bit in enumerate(solution):
                if bit:
                    candidate |= 1 << basis_variables[index]
            if syndrome_mask(candidate) != target_mask:
                continue
            consider(candidate)
    if best is None:
        return {"status": "NO_SOLUTION", "reason": "BP+OSD could not satisfy the detector record",
                "iterations": iterations, "osd_patterns_tested": patterns_tested}
    return {
        "status": "DECODED",
        "method": "heterogeneous sum-product BP with exact two-fault search and bounded reliability-ordered OSD",
        "correction_event_indices": [v for v in range(m) if (best >> v) & 1],
        "correction_mask": best, "iterations": iterations,
        "bp_converged": bp_candidate is not None, "osd_patterns_tested": patterns_tested,
        "exact_low_weight_candidates": low_weight,
        "osd_window": window, "negative_log_likelihood": best_key[0],
        "candidate_ranking": "prior probability of the fault set under independent fault variables",
        "model": "independent circuit-location fault variables with circuit-derived detector signatures",
    }


def exact_ml_decoder_table(dem: Mapping, *, max_states: int = 1 << 22) -> dict:
    """Exact maximum-likelihood decoding table for a small merged detector model.

    The joint distribution of (detector record, logical observables) under
    independent fault variables is built by one XOR-convolution per variable.
    For each detector record the table holds the likeliest observable value,
    and ``logical_failure_probability`` is the exact failure probability of
    that decoder under the detector model. It is exact for the model, which
    itself treats exclusive Pauli alternatives at one location as independent
    (an error of second order in the fault rate per location). The state count
    2**(detectors + observables) is capped; larger models return UNRESOLVED.
    """
    if dem.get("status") != "BUILT":
        return {"status": "UNRESOLVED", "reason": "detector error model is not built"}
    n_detectors, n_observables = dem["detector_count"], len(dem["observables"])
    states = 1 << (n_detectors + n_observables)
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if states > max_states:
        return {"status": "UNRESOLVED", "required_states": states,
                "reason": "exact table needs more states than max_states"}
    import numpy as np
    distribution = np.zeros(states, dtype=np.float64)
    distribution[0] = 1.0
    indices = np.arange(states)
    for variable in dem["merged_faults"]:
        shift = variable["detector_signature_mask"] | (variable["observable_mask"] << n_detectors)
        p = variable["probability"]
        distribution = (1.0 - p) * distribution + p * distribution[indices ^ shift]
    table = distribution.reshape(1 << n_observables, 1 << n_detectors)
    best = table.argmax(axis=0)
    success = float(table.max(axis=0).sum())
    return {
        "status": "BUILT", "method": "exact maximum likelihood over the merged detector model",
        "detectors": n_detectors, "observables": n_observables, "states": states,
        "observable_for_detector_record": best,
        "logical_failure_probability": max(0.0, 1.0 - success),
        "probability_of_no_detection": float(table[:, 0].sum()),
    }


def run_subsystem_circuit_monte_carlo(
    candidate: Mapping,
    *,
    rounds: int,
    shots: int,
    noise: CircuitNoiseModel,
    seed: int = 0,
    decoder: str = "BP_OSD",
    max_fault_events: int = 20_000,
    osd_order: int = 2,
    osd_window: int = 20,
    flag_mode: str = "none",
    final_readout_mode: str = "ideal_stabilizer",
) -> dict:
    """Extract noisy subsystem syndromes over multiple rounds, decode, and score logical failures.

    The default closes the detector record with an ideal terminal stabilizer
    readout. noisy_stabilizer_round appends one additional full noisy syndrome
    extraction round instead and does not use ideal final-check detectors.
    This is not direct data-qubit logical-basis readout. Leakage remains
    unresolved until a leakage-aware detector decoder is available.

    ``decoder`` is "BP_OSD", "MWPM" (graphlike models only), "ML" (legacy
    independent-marginal exact table), or "ML_CATEGORICAL" (exact table with
    mutually exclusive alternatives per circuit location).
    """
    if not isinstance(candidate, Mapping) or candidate.get("code_type") != "subsystem":
        raise ValueError("candidate must be a qec_x_advanced subsystem candidate")
    proof = verify_subsystem_code(
        candidate["gauge_generators"], n_qubits=candidate["n_qubits"],
        max_states=2_000_000, time_limit_seconds=10,
    )
    if proof.get("status") != "VALID":
        return {"status": "UNRESOLVED",
                "reason": "subsystem candidate did not receive an exact VALID mathematical referee result",
                "referee": proof}
    if not isinstance(noise, CircuitNoiseModel):
        raise TypeError("noise must be a CircuitNoiseModel")
    if decoder not in ("BP_OSD", "MWPM", "ML", "ML_CATEGORICAL"):
        raise ValueError("decoder must be BP_OSD, MWPM, ML or ML_CATEGORICAL")
    if flag_mode not in ("none", "staggered"):
        raise ValueError("flag_mode must be none or staggered")
    if final_readout_mode not in ("ideal_stabilizer", "noisy_stabilizer_round"):
        raise ValueError("invalid final_readout_mode")
    if noise.leakage_rate or noise.leakage_spread_probability:
        return {"status": "UNRESOLVED", "reason": "temporal detector decoder does not yet decode leakage flags"}
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be a positive integer")

    n = candidate["n_qubits"]
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=n, rounds=rounds,
        flag_mode=flag_mode, final_readout_mode=final_readout_mode,
    )
    dem = build_temporal_detector_error_model(extraction, noise=noise,
                                               max_fault_events=max_fault_events)
    if dem["status"] != "BUILT":
        return {"status": "UNRESOLVED", "reason": dem.get("reason", "detector error model unavailable"),
                "detector_error_model": dem}
    events, merged = dem["fault_events"], dem["merged_faults"]
    probabilities, matrix = dem["merged_fault_probabilities"], dem["merged_detector_matrix"]
    detector_ids = dem["detector_ids"]
    logical_masks = [_parse_pauli_string(row, n) for row in extraction["logical_operators"]]
    graph_edges, ml_table, categorical_ml_table = None, None, None
    if decoder == "MWPM":
        graph_edges = []
        for variable in merged:
            signature = [index for index in range(len(detector_ids))
                         if (variable["detector_signature_mask"] >> index) & 1]
            probability = variable["probability"]
            if len(signature) > 2:
                return {"status": "UNRESOLVED",
                        "reason": "circuit-derived detector model contains hyperedges; MWPM supports graphlike faults only"}
            if not 0 < probability < 0.5:
                return {"status": "UNRESOLVED", "reason": "MWPM requires event probabilities strictly between 0 and 0.5"}
            if len(signature) == 1:
                u, v = signature[0], None
            elif len(signature) == 2:
                u, v = signature
            else:
                continue
            graph_edges.append({"u": u, "v": v,
                                "weight": math.log((1 - probability) / probability),
                                "qubit_id": variable["variable_index"]})
    elif decoder == "ML":
        ml_table = exact_ml_decoder_table(dem)
        if ml_table["status"] != "BUILT":
            return {"status": "UNRESOLVED", "reason": ml_table.get("reason", "exact table unavailable"),
                    "exact_table": {key: value for key, value in ml_table.items()
                                    if key != "observable_for_detector_record"}}
    elif decoder == "ML_CATEGORICAL":
        categorical_ml_table = exact_categorical_ml_decoder_table(dem)
        if categorical_ml_table["status"] != "BUILT":
            return {"status": "UNRESOLVED", "reason": categorical_ml_table.get("reason", "categorical exact table unavailable"),
                    "categorical_exact_table": {key: value for key, value in categorical_ml_table.items()
                                                if key != "observable_for_detector_record"}}

    cache, failures, total_faults, no_solution = {}, 0, 0, 0
    start = time.monotonic()
    event_by_key = {event["fault_key"]: event for event in events}
    for shot_index in range(shots):
        shot_seed = (int(seed) + 0x9E3779B9 * (shot_index + 1)) & 0xFFFFFFFF
        sampled = simulate_circuit_level_noise(
            extraction["circuit"], n_qubits=extraction["n_total_qubits"],
            noise=noise, seed=shot_seed, detectors=extraction["detectors"],
        )
        unmapped = []
        for fault in sampled["faults"]:
            key = _fault_key(fault["location"], fault["type"], fault.get("pauli"))
            if key not in event_by_key:
                unmapped.append(fault)
            else:
                total_faults += 1
        if unmapped:
            return {"status": "UNRESOLVED",
                    "reason": "sampled physical fault did not map to the precomputed detector model",
                    "unmapped_faults": unmapped[:10]}
        detector_bits = _all_detector_bits(extraction, sampled)
        syndrome_mask = sum(bit << index for index, bit in enumerate(detector_bits))
        actual = _observable_mask(sampled["final_pauli_frame"][:n], logical_masks)
        if decoder in ("ML", "ML_CATEGORICAL"):
            table = ml_table if decoder == "ML" else categorical_ml_table
            predicted = int(table["observable_for_detector_record"][syndrome_mask])
        else:
            if decoder == "BP_OSD":
                if syndrome_mask not in cache:
                    cache[syndrome_mask] = decode_temporal_detector_bp_osd(
                        matrix, detector_bits, probabilities, osd_order=osd_order, osd_window=osd_window
                    )
                decoded = cache[syndrome_mask]
                correction = decoded.get("correction_event_indices", [])
            else:
                decoded = decode_graphlike_mwpm(detector_bits, graph_edges,
                                                 detector_count=len(detector_ids))
                correction = decoded.get("correction_qubits", []) if decoded.get("status") == "DECODED" else []
            if decoded.get("status") != "DECODED":
                failures += 1
                no_solution += 1
                continue
            predicted = 0
            for variable_index in correction:
                if (isinstance(variable_index, bool) or not isinstance(variable_index, int)
                        or not 0 <= variable_index < len(merged)):
                    return {"status": "UNRESOLVED",
                            "reason": "decoder returned a correction outside the detector error model"}
                predicted ^= merged[variable_index]["observable_mask"]
        if predicted != actual:
            failures += 1

    lower, upper = wilson_interval(failures, shots)
    layers = extraction["schedule"]["layers_total"]
    result = {
        "status": "COMPLETED", "validator": TEMPORAL_VALIDATOR_VERSION,
        "code": {
            "n": n,
            "rounds": rounds,
            "syndrome_rounds_total": extraction["syndrome_rounds_total"],
            "stabilizer_generators": len(extraction["stabilizer_generators"]),
            "ancillas": extraction["n_ancilla_qubits"],
            "syndrome_ancillas": extraction.get(
                "n_syndrome_ancilla_qubits", extraction["n_ancilla_qubits"]
            ),
            "flag_ancillas": extraction.get("n_flag_ancilla_qubits", 0),
            "total_register_qubits": extraction["n_total_qubits"],
        },
        "decoder": decoder, "shots": shots, "logical_failures": failures,
        "logical_failure_rate": failures / shots, "wilson_95_interval": [lower, upper],
        "decoder_no_solution": no_solution,
        "seed": seed, "sampled_fault_events": total_faults,
        "final_readout_mode": final_readout_mode,
        "scoring": (
            "ideal final stabilizer readout; a shot fails when the decoder mispredicts a bare-logical observable"
            if final_readout_mode == "ideal_stabilizer"
            else "an extra noisy stabilizer-extraction round closes the detector record; no ideal final check is used"
        ),
        "logical_operators": list(extraction["logical_operators"]),
        "detector_error_model": {"fault_variables": len(events), "merged_fault_variables": len(merged),
                                 "detectors": len(detector_ids), "matrix_rows": matrix,
                                 "single_fault_audit": dem["single_fault_audit"]},
        "unencoded_idle_reference": {
            "layers": layers,
            "failure_probability": 1.0 - (1.0 - noise.idle_depolarizing) ** layers,
            "meaning": "one bare qubit idling for the same number of layers at the same idle fault rate",
        },
        "circuit_resources": {
            "data_qubits": n,
            "syndrome_ancilla_qubits": extraction.get(
                "n_syndrome_ancilla_qubits", extraction["n_ancilla_qubits"]
            ),
            "flag_ancilla_qubits": extraction.get("n_flag_ancilla_qubits", 0),
            "total_register_qubits": extraction["n_total_qubits"],
            "total_operations": len(extraction["circuit"]),
            "layers": layers,
            "cnot_gates": sum(op["op"] == "CX" for op in extraction["circuit"]),
            "idle_locations": sum(op["op"] == "IDLE" for op in extraction["circuit"]),
            "reset_locations": sum(op["op"] in ("R0", "R+") for op in extraction["circuit"]),
            "measurement_locations": sum(op["op"] in ("MZ", "MX") for op in extraction["circuit"]),
        },
        "schedule": dict(extraction["schedule"]),
        "flag_mode": extraction["schedule"].get("flag_mode", "none"),
        "decoder_cache_entries": len(cache), "elapsed_seconds": time.monotonic() - start,
        "assumptions": extraction["assumptions"],
        "limits": [
            "finite number of shots and rounds; rate is not an asymptotic threshold",
            "initial state is assumed to be in the +1 code space",
            (
                "the last round is followed by an ideal stabilizer readout"
                if final_readout_mode == "ideal_stabilizer"
                else "one additional noisy stabilizer-extraction round replaces the ideal final readout"
            ),
            "leakage noise is not decoded in this milestone",
            "legacy ML and BP_OSD use independent marginal event variables; ML_CATEGORICAL uses per-location categorical outcomes",
            "independent location faults are assumed except explicit correlated Pauli events",
        ],
    }
    if ml_table is not None:
        result["exact_table"] = {key: value for key, value in ml_table.items()
                                 if key != "observable_for_detector_record"}
    if categorical_ml_table is not None:
        result["categorical_exact_table"] = {key: value for key, value in categorical_ml_table.items()
                                             if key != "observable_for_detector_record"}
    return result


def subsystem_case_manifest_digest(
    candidate: Mapping,
    baseline_candidate: Mapping,
    *,
    case_id: str,
    baseline_reference: str,
    rounds: int,
    shots: int,
    noise: CircuitNoiseModel,
    decoder: str,
    seed: int,
    osd_order: int = 2,
    osd_window: int = 20,
    flag_mode: str = "none",
    final_readout_mode: str = "ideal_stabilizer",
) -> str:
    """Hash every candidate, baseline, circuit, noise, decoder and sampling choice."""
    if flag_mode not in ("none", "staggered"):
        raise ValueError("flag_mode must be none or staggered")
    if final_readout_mode not in ("ideal_stabilizer", "noisy_stabilizer_round"):
        raise ValueError("invalid final_readout_mode")
    payload = {
        "schema_version": 3, "validator": TEMPORAL_VALIDATOR_VERSION,
        "case_id": str(case_id), "baseline_reference": str(baseline_reference),
        "candidate": {"candidate_id": candidate["candidate_id"], "n_qubits": candidate["n_qubits"],
                      "gauge_generators": sorted(candidate["gauge_generators"])},
        "baseline_candidate": {"candidate_id": baseline_candidate["candidate_id"],
                               "n_qubits": baseline_candidate["n_qubits"],
                               "gauge_generators": sorted(baseline_candidate["gauge_generators"])},
        "rounds": rounds, "shots": shots, "noise": asdict(noise),
        "decoder": decoder, "seed": seed, "osd_order": osd_order, "osd_window": osd_window,
        "flag_mode": flag_mode,
        "final_readout_mode": final_readout_mode,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run_frozen_subsystem_comparison(
    candidate: Mapping,
    baseline_candidate: Mapping,
    *,
    case_id: str,
    baseline_reference: str,
    rounds: int,
    shots: int,
    noise: CircuitNoiseModel,
    decoder: str,
    seed: int,
    frozen_manifest_sha256: str,
    osd_order: int = 2,
    osd_window: int = 20,
    flag_mode: str = "none",
    final_readout_mode: str = "ideal_stabilizer",
) -> dict:
    """Compare same-n,k subsystem codes under one digest-frozen circuit case."""
    if not case_id or not baseline_reference:
        raise ValueError("case_id and baseline_reference must be non-empty")
    digest = subsystem_case_manifest_digest(
        candidate, baseline_candidate, case_id=case_id, baseline_reference=baseline_reference,
        rounds=rounds, shots=shots, noise=noise, decoder=decoder, seed=seed,
        osd_order=osd_order, osd_window=osd_window, flag_mode=flag_mode,
        final_readout_mode=final_readout_mode,
    )
    if not isinstance(frozen_manifest_sha256, str) or frozen_manifest_sha256 != digest:
        return {"status": "UNRESOLVED",
                "reason": "frozen manifest digest does not match the supplied comparison configuration",
                "computed_manifest_sha256": digest}

    candidate_proof = verify_subsystem_code(
        candidate["gauge_generators"], n_qubits=candidate["n_qubits"],
        max_states=2_000_000, time_limit_seconds=10,
    )
    baseline_proof = verify_subsystem_code(
        baseline_candidate["gauge_generators"], n_qubits=baseline_candidate["n_qubits"],
        max_states=2_000_000, time_limit_seconds=10,
    )
    if candidate_proof["status"] != "VALID" or baseline_proof["status"] != "VALID":
        return {"status": "UNRESOLVED", "reason": "candidate or baseline subsystem referee is unresolved/invalid"}
    candidate_code, baseline_code = candidate_proof["code"], baseline_proof["code"]
    if (candidate_code["n"], candidate_code["k"]) != (baseline_code["n"], baseline_code["k"]):
        return {"status": "UNRESOLVED",
                "reason": "candidate and baseline do not match in physical and logical qubit counts",
                "candidate_code": candidate_code, "baseline_code": baseline_code}

    candidate_result = run_subsystem_circuit_monte_carlo(
        candidate, rounds=rounds, shots=shots, noise=noise, seed=seed,
        decoder=decoder, osd_order=osd_order, osd_window=osd_window, flag_mode=flag_mode,
        final_readout_mode=final_readout_mode,
    )
    baseline_result = run_subsystem_circuit_monte_carlo(
        baseline_candidate, rounds=rounds, shots=shots, noise=noise, seed=seed,
        decoder=decoder, osd_order=osd_order, osd_window=osd_window, flag_mode=flag_mode,
        final_readout_mode=final_readout_mode,
    )
    if candidate_result["status"] != "COMPLETED" or baseline_result["status"] != "COMPLETED":
        return {"status": "UNRESOLVED", "reason": "one or both circuit Monte Carlo evaluations were unresolved",
                "candidate": candidate_result, "baseline": baseline_result}
    candidate_low, candidate_high = candidate_result["wilson_95_interval"]
    baseline_low, baseline_high = baseline_result["wilson_95_interval"]
    if candidate_high < baseline_low:
        status = "PASSED"
        reason = "candidate logical-failure interval is strictly below the frozen matched baseline interval"
    elif candidate_low > baseline_high:
        status = "FAILED"
        reason = "candidate logical-failure interval is strictly above the frozen matched baseline interval"
    else:
        status = "UNRESOLVED"
        reason = "finite-shot uncertainty intervals overlap; superiority is not established"
    return {
        "status": status, "case_id": case_id, "baseline_reference": baseline_reference,
        "frozen_manifest_sha256": digest,
        "code_parameters": {"candidate": candidate_code, "baseline": baseline_code},
        "candidate": candidate_result, "baseline": baseline_result,
        "interval_rule": "strict non-overlap of two-sided 95% Wilson score intervals",
        "reason": reason,
        "scope": "matched finite-round circuit simulation only; not an asymptotic threshold or hardware result",
    }


def _noise_from_case(value) -> CircuitNoiseModel:
    if isinstance(value, CircuitNoiseModel):
        return value
    if not isinstance(value, Mapping):
        raise ValueError("frozen case noise must be a CircuitNoiseModel or mapping")
    return CircuitNoiseModel(**dict(value))


def advanced_subsystem_forward_test(problem, candidate: ScientificCandidate) -> StageEvidence:
    """Adapter helper for manifest-frozen, matched subsystem circuit comparisons."""
    problem = problem if isinstance(problem, Mapping) else {}
    cases = problem.get("frozen_circuit_cases")
    if not isinstance(cases, list) or not cases:
        return StageEvidence("forward_test", "unresolved", "frozen-circuit-subsystem-comparison",
                             "no pre-registered frozen_circuit_cases were supplied")
    record = candidate.payload["candidate"]
    relevant = [case for case in cases if isinstance(case, Mapping)
                and case.get("candidate_id") in (candidate.candidate_id, record["candidate_id"])]
    if not relevant:
        return StageEvidence("forward_test", "unresolved", "frozen-circuit-subsystem-comparison",
                             "no frozen circuit case is bound to this subsystem candidate")
    results = []
    for case in relevant:
        required = ("case_id", "baseline_reference", "baseline_candidate", "rounds", "shots",
                    "noise", "decoder", "seed", "frozen_manifest_sha256")
        if any(key not in case for key in required):
            return StageEvidence("forward_test", "unresolved", "frozen-circuit-subsystem-comparison",
                                 "frozen subsystem case lacks required comparison fields")
        try:
            comparison = run_frozen_subsystem_comparison(
                record, case["baseline_candidate"], case_id=str(case["case_id"]),
                baseline_reference=str(case["baseline_reference"]),
                rounds=case["rounds"], shots=case["shots"], noise=_noise_from_case(case["noise"]),
                decoder=str(case["decoder"]), seed=case["seed"],
                frozen_manifest_sha256=case["frozen_manifest_sha256"],
                osd_order=case.get("osd_order", 2), osd_window=case.get("osd_window", 20),
                flag_mode=case.get("flag_mode", "none"),
                final_readout_mode=case.get("final_readout_mode", "ideal_stabilizer"),
            )
        except (ValueError, TypeError, KeyError) as exc:
            return StageEvidence("forward_test", "unresolved", "frozen-circuit-subsystem-comparison",
                                 f"frozen subsystem case is invalid: {exc}")
        results.append(comparison)
        if comparison["status"] == "FAILED":
            return StageEvidence("forward_test", "failed", "frozen-circuit-subsystem-comparison",
                                 "candidate failed at least one frozen matched circuit case",
                                 {"comparisons": results})
        if comparison["status"] != "PASSED":
            return StageEvidence("forward_test", "unresolved", "frozen-circuit-subsystem-comparison",
                                 "at least one frozen circuit comparison is unresolved",
                                 {"comparisons": results})
    return StageEvidence("forward_test", "passed", "frozen-circuit-subsystem-comparison",
                         "candidate outperformed matched same-n,k references on every frozen circuit case",
                         {"comparisons": results,
                          "scope": "finite-shot repeated-round simulation; independent replication and real-device validation still required"})


from qec_x_advanced import QECXAdvancedScientificAdapter


class QECXTemporalScientificAdapter(QECXAdvancedScientificAdapter):
    """QEC-X adapter whose subsystem forward stage runs frozen repeated-round experiments."""
    domain_id = "qec-x-temporal"

    def forward_test(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        if candidate.payload.get("code_type") == "SUBSYSTEM":
            return advanced_subsystem_forward_test(problem, candidate)
        return super().forward_test(problem, candidate, budget)
