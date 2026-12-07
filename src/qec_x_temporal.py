"""Repeated-round subsystem extraction and circuit-derived detector decoding."""
from __future__ import annotations

from dataclasses import asdict
from itertools import combinations
import hashlib
import json
import math
import random
import time
from typing import Mapping, Sequence

from qec_x import _parse_pauli_string, _rref, _stabilizer_vector
from qec_x_advanced import (
    CircuitNoiseModel, _phase_aware_center, decode_graphlike_mwpm,
    simulate_circuit_level_noise, verify_subsystem_code, wilson_interval,
)
from scientific_search import ScientificBudget, ScientificCandidate, StageEvidence

TEMPORAL_VALIDATOR_VERSION = "qec-x-temporal-detector-loop-0.1.0"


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


def _support(pauli: str) -> list[int]:
    return [q for q, symbol in enumerate(pauli) if symbol != "I"]


def _append_layer(circuit: list[dict], gates: Sequence[dict], total_qubits: int) -> None:
    occupied = set()
    for gate in gates:
        qubits = tuple(gate["qubits"])
        if any(q in occupied for q in qubits):
            raise ValueError("extraction schedule has overlapping gates in one layer")
        occupied.update(qubits)
    circuit.extend(dict(gate) for gate in gates)
    for qubit in range(total_qubits):
        if qubit not in occupied:
            circuit.append({"op": "IDLE", "qubits": [qubit]})


def build_subsystem_extraction_circuit(
    gauge_generators: Sequence[str], *, n_data_qubits: int, rounds: int = 3
) -> dict:
    """Compile repeated direct extraction of CSS subsystem stabilizer-centre checks.

    X checks use |+>, ancilla-to-data CNOTs and X-basis measurement; Z checks
    use |0>, data-to-ancilla CNOTs and Z-basis measurement. CNOT gates are
    greedily edge-coloured; idle, reset, and measurement locations are explicit.
    """
    if isinstance(n_data_qubits, bool) or not isinstance(n_data_qubits, int) or n_data_qubits < 1:
        raise ValueError("n_data_qubits must be a positive integer")
    if isinstance(rounds, bool) or not isinstance(rounds, int) or rounds < 2:
        raise ValueError("rounds must be an integer >= 2 for temporal detectors")
    generators = [str(row).upper() for row in gauge_generators]
    if not generators:
        raise ValueError("at least one gauge generator is required")
    for index, row in enumerate(generators):
        if len(row) != n_data_qubits or any(symbol not in "IXYZ" for symbol in row):
            raise ValueError(f"gauge_generators[{index}] is not a valid {n_data_qubits}-qubit Pauli string")

    checks = subsystem_center_generators(generators, n_qubits=n_data_qubits)
    if not checks:
        raise ValueError("supplied gauge group has no nontrivial centre")
    for index, check in enumerate(checks):
        axes = set(check) - {"I"}
        if not axes or len(axes) != 1 or not axes.issubset({"X", "Z"}):
            raise ValueError(f"centre generator {index} is not X-only or Z-only; mixed-Pauli extraction is not implemented")

    n_checks = len(checks)
    n_total = n_data_qubits + n_checks
    ancillas = [n_data_qubits + i for i in range(n_checks)]
    circuit, detectors, measurements = [], {}, {}
    layers_per_round = []
    for round_index in range(rounds):
        resets = []
        for check_index, check in enumerate(checks):
            axis = next(symbol for symbol in check if symbol != "I")
            resets.append({"op": "R+" if axis == "X" else "R0", "qubits": [ancillas[check_index]]})
        _append_layer(circuit, resets, n_total)

        remaining = [(check_index, data_qubit)
                     for check_index, check in enumerate(checks)
                     for data_qubit in _support(check)]
        layer_count = 0
        while remaining:
            occupied, layer, deferred = set(), [], []
            for check_index, data_qubit in remaining:
                ancilla = ancillas[check_index]
                if ancilla in occupied or data_qubit in occupied:
                    deferred.append((check_index, data_qubit))
                    continue
                axis = next(symbol for symbol in checks[check_index] if symbol != "I")
                pair = [ancilla, data_qubit] if axis == "X" else [data_qubit, ancilla]
                layer.append({"op": "CX", "qubits": pair})
                occupied.update(pair)
            if not layer:
                raise RuntimeError("could not construct a conflict-free extraction layer")
            _append_layer(circuit, layer, n_total)
            remaining = deferred
            layer_count += 1
        layers_per_round.append(layer_count)

        measure_ops = []
        for check_index, check in enumerate(checks):
            axis = next(symbol for symbol in check if symbol != "I")
            measurement_id = f"r{round_index}.c{check_index}"
            measure_ops.append({"op": "MX" if axis == "X" else "MZ",
                                "qubits": [ancillas[check_index]],
                                "measurement_id": measurement_id})
            measurements[measurement_id] = {"round": round_index, "check": check_index, "axis": axis}
            detector_id = f"d.r{round_index}.c{check_index}"
            detectors[detector_id] = ([measurement_id] if round_index == 0 else
                                      [f"r{round_index - 1}.c{check_index}", measurement_id])
        _append_layer(circuit, measure_ops, n_total)

    return {
        "schema_version": 1, "rounds": rounds, "n_data_qubits": n_data_qubits,
        "n_ancilla_qubits": n_checks, "n_total_qubits": n_total,
        "stabilizer_generators": checks, "circuit": circuit,
        "measurements": measurements, "detectors": detectors,
        "schedule": {"check_weights": [len(_support(row)) for row in checks],
                     "cx_layers_per_round": layers_per_round, "ancilla_qubits": ancillas},
        "assumptions": [
            "initial data block is in the +1 eigenspace of every extracted stabilizer",
            "each centre generator is X-only or Z-only",
            "one dedicated ancilla is used per independent stabilizer generator",
            "reset, measurement and idle operations are explicit circuit locations",
        ],
    }


def _fault_key(location: int, fault_type: str, pauli: str | None) -> tuple:
    return int(location), str(fault_type), pauli


def _enumerate_fault_events(circuit: Sequence[Mapping], noise: CircuitNoiseModel) -> list[dict]:
    events = []
    one_paulis = ("X", "Y", "Z")
    two_paulis = tuple(a + b for a in "IXYZ" for b in "IXYZ" if a + b != "II")

    def add(location, fault_type, qubits, pauli, probability, placement):
        if probability > 0:
            events.append({"event_index": len(events), "location": location,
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


def build_temporal_detector_error_model(
    extraction: Mapping, *, noise: CircuitNoiseModel, max_fault_events: int = 20_000
) -> dict:
    """Fault-inject every Pauli location and calculate its space-time detector column."""
    if not isinstance(noise, CircuitNoiseModel):
        raise TypeError("noise must be a CircuitNoiseModel")
    if noise.leakage_rate or noise.leakage_spread_probability:
        return {"status": "UNRESOLVED",
                "reason": "leakage is flagged by the sampler but is not yet a detector-model variable",
                "fault_events": [], "detector_matrix": []}
    circuit, detectors = extraction.get("circuit"), extraction.get("detectors")
    if not isinstance(circuit, list) or not isinstance(detectors, Mapping):
        raise ValueError("extraction must contain a circuit list and detector mapping")
    events = _enumerate_fault_events(circuit, noise)
    if len(events) > max_fault_events:
        return {"status": "UNRESOLVED",
                "reason": f"fault-event count {len(events)} exceeds cap {max_fault_events}",
                "fault_event_count": len(events), "fault_events": [], "detector_matrix": []}

    n_total, n_data = extraction["n_total_qubits"], extraction["n_data_qubits"]
    ideal = simulate_circuit_level_noise(circuit, n_qubits=n_total,
                                         noise=CircuitNoiseModel(), seed=0, detectors=detectors)
    detector_ids = list(detectors)
    ideal_bits = [ideal["detector_events"][key] for key in detector_ids]
    matrix = [0] * len(detector_ids)
    for event in events:
        augmented = _circuit_with_single_fault(circuit, event)
        injected = simulate_circuit_level_noise(
            augmented, n_qubits=n_total, noise=CircuitNoiseModel(), seed=0, detectors=detectors
        )
        signature = [injected["detector_events"][key] ^ ideal_bits[i]
                     for i, key in enumerate(detector_ids)]
        event["detector_signature"] = signature
        event["detector_signature_mask"] = sum(bit << i for i, bit in enumerate(signature))
        event["data_pauli"] = injected["final_pauli_frame"][:n_data]
        for detector_index, bit in enumerate(signature):
            if bit:
                matrix[detector_index] |= 1 << event["event_index"]
    return {
        "status": "BUILT", "validator": TEMPORAL_VALIDATOR_VERSION,
        "detector_ids": detector_ids, "detector_count": len(detector_ids),
        "fault_event_count": len(events), "fault_events": events,
        "detector_matrix": matrix, "detector_matrix_encoding": "integer bitmask rows over fault variables",
        "ideal_detector_signature": ideal_bits, "noise_model": asdict(noise),
        "limitations": [
            "independent Pauli faults and explicit correlated Pauli events are modelled",
            "leakage is not decoded",
            "the caller-supplied circuit and detector definitions are assumed correct",
        ],
    }
