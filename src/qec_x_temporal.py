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
    ideal_circuit = [({**operation, "probability": 0.0}
                      if operation.get("op") == "CORRELATED_PAULI" else dict(operation))
                     for operation in circuit]
    ideal = simulate_circuit_level_noise(ideal_circuit, n_qubits=n_total,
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
) -> dict:
    """Decode a time-resolved detector record with heterogeneous BP+OSD priors."""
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
        total = 0.0
        for variable, probability in enumerate(fault_probabilities):
            probability = min(1 - eps, max(eps, probability))
            total -= math.log(probability if (candidate >> variable) & 1 else 1 - probability)
        return total

    columns = [sum(((row >> variable) & 1) << check for check, row in enumerate(rows))
               for variable in range(m)]
    basis_variables, basis_columns = [], []
    for variable in sorted(range(m), key=lambda v: (-abs(posterior[v]), v)):
        if len(_rref(basis_columns + [columns[variable]], len(rows))[0]) > len(basis_columns):
            basis_variables.append(variable)
            basis_columns.append(columns[variable])
    rank = len(basis_variables)
    nonbasis = sorted((v for v in range(m) if v not in set(basis_variables)),
                      key=lambda v: (abs(posterior[v]), v))
    window = nonbasis[:min(len(nonbasis), osd_window)]
    check_rows_for_basis = [
        sum(((row >> variable) & 1) << index for index, variable in enumerate(basis_variables))
        for row in rows
    ]
    best = bp_candidate
    best_cost = score(bp_candidate) if bp_candidate is not None else float("inf")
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
            candidate_cost = score(candidate)
            if candidate_cost < best_cost:
                best, best_cost = candidate, candidate_cost
    if best is None:
        return {"status": "NO_SOLUTION", "reason": "BP+OSD could not satisfy the detector record",
                "iterations": iterations, "osd_patterns_tested": patterns_tested}
    return {
        "status": "DECODED",
        "method": "heterogeneous sum-product BP with bounded reliability-ordered OSD",
        "correction_event_indices": [v for v in range(m) if (best >> v) & 1],
        "correction_mask": best, "iterations": iterations,
        "bp_converged": bp_candidate is not None, "osd_patterns_tested": patterns_tested,
        "osd_window": window, "negative_log_likelihood": best_cost,
        "model": "independent circuit-location fault variables with circuit-derived detector signatures",
    }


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
) -> dict:
    """Extract noisy subsystem syndromes over multiple rounds, decode, and score logical failures.

    Success means the residual data Pauli belongs to the full gauge group and
    therefore acts trivially on the protected logical subsystem. Leakage is
    explicitly unresolved until a leakage-aware detector decoder is available.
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
    if decoder not in ("BP_OSD", "MWPM"):
        raise ValueError("decoder must be BP_OSD or MWPM")
    if noise.leakage_rate or noise.leakage_spread_probability:
        return {"status": "UNRESOLVED", "reason": "temporal detector decoder does not yet decode leakage flags"}
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be a positive integer")

    n = candidate["n_qubits"]
    extraction = build_subsystem_extraction_circuit(
        candidate["gauge_generators"], n_data_qubits=n, rounds=rounds
    )
    dem = build_temporal_detector_error_model(extraction, noise=noise,
                                               max_fault_events=max_fault_events)
    if dem["status"] != "BUILT":
        return {"status": "UNRESOLVED", "reason": dem.get("reason", "detector error model unavailable"),
                "detector_error_model": dem}
    events = dem["fault_events"]
    probabilities, matrix = [event["probability"] for event in events], dem["detector_matrix"]
    detector_ids = dem["detector_ids"]
    graph_edges = None
    if decoder == "MWPM":
        graph_edges = []
        for event in events:
            signature = [index for index, bit in enumerate(event["detector_signature"]) if bit]
            probability = event["probability"]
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
                                "qubit_id": event["event_index"]})

    cache, failures, total_faults = {}, 0, 0
    start = time.monotonic()
    event_by_key = {event["fault_key"]: event for event in events}
    for shot_index in range(shots):
        shot_seed = (int(seed) + 0x9E3779B9 * (shot_index + 1)) & 0xFFFFFFFF
        sampled = simulate_circuit_level_noise(
            extraction["circuit"], n_qubits=extraction["n_total_qubits"],
            noise=noise, seed=shot_seed, detectors=extraction["detectors"],
        )
        detector_bits = [sampled["detector_events"][detector_id] for detector_id in detector_ids]
        syndrome_mask = sum(bit << index for index, bit in enumerate(detector_bits))
        if decoder == "BP_OSD":
            if syndrome_mask not in cache:
                cache[syndrome_mask] = decode_temporal_detector_bp_osd(
                    matrix, detector_bits, probabilities, osd_order=osd_order, osd_window=osd_window
                )
            decoded = cache[syndrome_mask]
            correction_indices = decoded.get("correction_event_indices", [])
        else:
            decoded = decode_graphlike_mwpm(detector_bits, graph_edges,
                                             detector_count=len(detector_ids))
            correction_indices = decoded.get("correction_qubits", []) if decoded.get("status") == "DECODED" else []

        data_frame = sampled["final_pauli_frame"][:n]
        x_mask, z_mask = _frame_masks(data_frame)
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
        if decoded.get("status") != "DECODED":
            failures += 1
            continue
        for event_index in correction_indices:
            if isinstance(event_index, bool) or not isinstance(event_index, int) or not 0 <= event_index < len(events):
                return {"status": "UNRESOLVED", "reason": "decoder returned a correction outside the detector error model"}
            ex, ez = _frame_masks(events[event_index]["data_pauli"])
            x_mask ^= ex
            z_mask ^= ez
        residual = "".join(
            "Y" if (x_mask >> q) & 1 and (z_mask >> q) & 1
            else "X" if (x_mask >> q) & 1
            else "Z" if (z_mask >> q) & 1 else "I"
            for q in range(n)
        )
        if not _is_gauge_equivalent(residual, candidate["gauge_generators"]):
            failures += 1

    lower, upper = wilson_interval(failures, shots)
    return {
        "status": "COMPLETED", "validator": TEMPORAL_VALIDATOR_VERSION,
        "code": {"n": n, "rounds": rounds,
                 "stabilizer_generators": len(extraction["stabilizer_generators"]),
                 "ancillas": extraction["n_ancilla_qubits"]},
        "decoder": decoder, "shots": shots, "logical_failures": failures,
        "logical_failure_rate": failures / shots, "wilson_95_interval": [lower, upper],
        "seed": seed, "sampled_fault_events": total_faults,
        "detector_error_model": {"fault_variables": len(events),
                                 "detectors": len(detector_ids), "matrix_rows": matrix},
        "circuit_resources": {
            "total_operations": len(extraction["circuit"]),
            "cnot_gates": sum(op["op"] == "CX" for op in extraction["circuit"]),
            "idle_locations": sum(op["op"] == "IDLE" for op in extraction["circuit"]),
            "reset_locations": sum(op["op"] in ("R0", "R+") for op in extraction["circuit"]),
            "measurement_locations": sum(op["op"] in ("MZ", "MX") for op in extraction["circuit"]),
        },
        "decoder_cache_entries": len(cache), "elapsed_seconds": time.monotonic() - start,
        "assumptions": extraction["assumptions"],
        "limits": [
            "finite number of shots and rounds; rate is not an asymptotic threshold",
            "initial state is assumed to be in the +1 code space",
            "logical equivalence is evaluated modulo the full gauge group",
            "leakage noise is not decoded in this milestone",
            "independent marginal event variables approximate mutually exclusive depolarizing Pauli alternatives",
            "independent location faults are assumed except explicit correlated Pauli events",
        ],
    }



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
) -> str:
    """Hash every candidate, baseline, circuit, noise, decoder and sampling choice."""
    payload = {
        "schema_version": 1, "validator": TEMPORAL_VALIDATOR_VERSION,
        "case_id": str(case_id), "baseline_reference": str(baseline_reference),
        "candidate": {"candidate_id": candidate["candidate_id"], "n_qubits": candidate["n_qubits"],
                      "gauge_generators": sorted(candidate["gauge_generators"])},
        "baseline_candidate": {"candidate_id": baseline_candidate["candidate_id"],
                               "n_qubits": baseline_candidate["n_qubits"],
                               "gauge_generators": sorted(baseline_candidate["gauge_generators"])},
        "rounds": rounds, "shots": shots, "noise": asdict(noise),
        "decoder": decoder, "seed": seed, "osd_order": osd_order, "osd_window": osd_window,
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
) -> dict:
    """Compare same-n,k subsystem codes under one digest-frozen circuit case."""
    if not case_id or not baseline_reference:
        raise ValueError("case_id and baseline_reference must be non-empty")
    digest = subsystem_case_manifest_digest(
        candidate, baseline_candidate, case_id=case_id, baseline_reference=baseline_reference,
        rounds=rounds, shots=shots, noise=noise, decoder=decoder, seed=seed,
        osd_order=osd_order, osd_window=osd_window,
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
        decoder=decoder, osd_order=osd_order, osd_window=osd_window,
    )
    baseline_result = run_subsystem_circuit_monte_carlo(
        baseline_candidate, rounds=rounds, shots=shots, noise=noise, seed=seed,
        decoder=decoder, osd_order=osd_order, osd_window=osd_window,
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
