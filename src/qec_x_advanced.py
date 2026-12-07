"""Advanced, still evidence-first QEC-X research primitives.

This module extends (but does not silently replace) the bounded CSS/general
stabilizer implementation in :mod:`qec_x`.  It provides subsystem-code
algebra, a sampled Clifford Pauli-frame circuit-noise model, small/medium
reference decoders, finite-size Monte Carlo statistics, and explicit hardware
resource estimates.  Leakage is currently an erasure-flag approximation, not
a qutrit leakage simulator.  Circuit simulations require user-supplied
syndrome-extraction circuits and do not imply device validation.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import combinations, product
import math
import random
import time
from typing import Callable, Iterable, Mapping, Sequence

from qec_x import (
    QECXScientificAdapter,
    _multiply_pauli_operators,
    _parse_pauli_string,
    _rref,
    _stabilizer_vector,
    _symplectic_product,
    _validate_n,
)
from scientific_search import Adjudication, ScientificBudget, ScientificCandidate, StageEvidence


ADVANCED_VALIDATOR_VERSION = "qec-x-advanced-subsystem-referee-0.1.0"
_CSS_CANDIDATE_RANKING = "fewest flips (the iid channel prior); ties by belief-propagation posterior"
_BOUNDARY = "__qecx_boundary__"
_PAULI_SYMBOLS = ("I", "X", "Y", "Z")


def _nullspace(rows: Sequence[int], n_columns: int) -> list[int]:
    """Return a deterministic GF(2) nullspace basis as integer bitmasks."""
    reduced, pivots = _rref(rows, n_columns)
    pivot_set = set(pivots)
    basis = []
    for free in (column for column in range(n_columns) if column not in pivot_set):
        vector = 1 << free
        for row, pivot in zip(reduced, pivots):
            if (row >> free) & 1:
                vector |= 1 << pivot
        basis.append(vector)
    return basis


def _operator_string(x_mask: int, z_mask: int, n_qubits: int) -> str:
    symbols = []
    for q in range(n_qubits):
        x, z = (x_mask >> q) & 1, (z_mask >> q) & 1
        symbols.append("Y" if x and z else "X" if x else "Z" if z else "I")
    return "".join(symbols)


def make_subsystem_candidate(
    gauge_generators: Iterable[str],
    *,
    n_qubits: int,
    family: str = "user-supplied subsystem code",
    description: str = "",
    metadata: Mapping | None = None,
) -> dict:
    """Build a +1-generator subsystem-code candidate from Pauli strings."""
    n = _validate_n(n_qubits)
    rows = [str(row).upper() for row in gauge_generators]
    if not rows:
        raise ValueError("at least one gauge generator is required")
    for index, row in enumerate(rows):
        if len(row) != n:
            raise ValueError(f"gauge_generators[{index}] must have length {n}")
        if any(symbol not in "IXYZ" for symbol in row):
            raise ValueError(f"gauge_generators[{index}] contains a non-Pauli symbol")
        if set(row) == {"I"}:
            raise ValueError("identity is not an admissible gauge generator")
    # The digest is presentation-independent at the level of the binary row
    # space, while the full generator list remains in the payload for audits.
    parsed = [_parse_pauli_string(row, n) for row in rows]
    vectors = [_stabilizer_vector(pair, n) for pair in parsed]
    canonical, _pivots = _rref(vectors, 2 * n)
    payload = {
        "n_qubits": n,
        "gauge_row_space": list(canonical),
        "canonical_supplied_generators": sorted(set(rows)),
        "pauli_convention": "P(x,z), x bits low and z bits high; all supplied generators have +1 sign",
    }
    import hashlib, json
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {
        "schema_version": 1,
        "candidate_id": digest,
        "code_type": "subsystem",
        "family": str(family),
        "description": str(description),
        "n_qubits": n,
        "gauge_generators": rows,
        "metadata": dict(metadata or {}),
    }


def bacon_shor_subsystem(rows: int, columns: int) -> dict:
    """Construct an ``rows x columns`` Bacon-Shor subsystem-code hypothesis."""
    if isinstance(rows, bool) or not isinstance(rows, int) or rows < 2:
        raise ValueError("rows must be an integer >= 2")
    if isinstance(columns, bool) or not isinstance(columns, int) or columns < 2:
        raise ValueError("columns must be an integer >= 2")
    n = rows * columns
    gauges = []
    for row in range(rows):
        for col in range(columns - 1):
            word = ["I"] * n
            word[row * columns + col] = "X"
            word[row * columns + col + 1] = "X"
            gauges.append("".join(word))
    for row in range(rows - 1):
        for col in range(columns):
            word = ["I"] * n
            word[row * columns + col] = "Z"
            word[(row + 1) * columns + col] = "Z"
            gauges.append("".join(word))
    expected = {
        "n": n, "k": 1, "gauge_qubits": (rows - 1) * (columns - 1),
        "stabilizer_rank": rows + columns - 2,
        "dressed_distance": min(rows, columns),
    }
    return make_subsystem_candidate(
        gauges,
        n_qubits=n,
        family="Bacon-Shor subsystem code",
        description=f"{rows}x{columns} Bacon-Shor gauge code with nearest-neighbour weight-two checks",
        metadata={"grid_shape": [rows, columns], "reference_parameters": expected},
    )


def bacon_shor_3x3() -> dict:
    """Return the standard 3x3 Bacon-Shor [[9,1,4,3]] subsystem code."""
    return bacon_shor_subsystem(3, 3)


def propose_bacon_shor_candidates(max_qubits: int = 18) -> list[dict]:
    """Enumerate rectangular Bacon-Shor grid constructions within a qubit cap."""
    maximum = _validate_n(max_qubits)
    proposals, seen = [], set()
    for rows in range(2, maximum + 1):
        for columns in range(2, maximum // rows + 1):
            candidate = bacon_shor_subsystem(rows, columns)
            if candidate["candidate_id"] not in seen:
                proposals.append(candidate)
                seen.add(candidate["candidate_id"])
    return proposals


def _phase_aware_center(parsed: Sequence[tuple[int, int]], n_qubits: int):
    """Compute centre generators including signs induced by gauge products."""
    count = len(parsed)
    commutation_rows = []
    for i, left in enumerate(parsed):
        mask = 0
        for j, right in enumerate(parsed):
            if _symplectic_product(left, right):
                mask |= 1 << j
        commutation_rows.append(mask)
    coefficient_basis = _nullspace(commutation_rows, count)

    center_basis: dict[int, tuple[int, int, int]] = {}
    for coefficient_mask in coefficient_basis:
        current = (0, 0, 0)
        for index, generator in enumerate(parsed):
            if (coefficient_mask >> index) & 1:
                current = _multiply_pauli_operators((current[0], current[1], current[2]), (generator[0], generator[1], 0))
        vector = _stabilizer_vector((current[0], current[1]), n_qubits)
        if vector == 0:
            # Scalar phases (including +/-i I) are not independent stabilizer
            # generators.  They arise naturally from products/commutators in
            # a non-abelian gauge group and are excluded from its Pauli-vector
            # centre basis.
            continue
        if current[2] & 1:
            return None, "a non-identity centre element is anti-Hermitian"
        for pivot in sorted(center_basis):
            if (vector >> pivot) & 1:
                current = _multiply_pauli_operators(current, center_basis[pivot])
                vector = _stabilizer_vector((current[0], current[1]), n_qubits)
        if vector == 0:
            continue
        pivot = (vector & -vector).bit_length() - 1
        center_basis[pivot] = current

    for pivot in sorted(center_basis, reverse=True):
        pivot_op = center_basis[pivot]
        for other_pivot in sorted(center_basis):
            if other_pivot >= pivot:
                continue
            other = center_basis[other_pivot]
            other_vec = _stabilizer_vector((other[0], other[1]), n_qubits)
            if (other_vec >> pivot) & 1:
                center_basis[other_pivot] = _multiply_pauli_operators(other, pivot_op)
    return center_basis, None


def _commutes_with(error: tuple[int, int], checks: Sequence[tuple[int, int]]) -> bool:
    x, z = error
    return all((((x & check_z).bit_count() + (z & check_x).bit_count()) & 1) == 0
               for check_x, check_z in checks)


def _subsystem_distance(
    checks: Sequence[tuple[int, int]],
    quotient_generators: Sequence[int],
    n_qubits: int,
    *,
    max_states: int,
    deadline: float,
) -> dict:
    reduced, pivots = _rref(quotient_generators, 2 * n_qubits)
    examined = 0
    for weight in range(1, n_qubits + 1):
        for positions in combinations(range(n_qubits), weight):
            for symbols in product(("X", "Y", "Z"), repeat=weight):
                if examined >= max_states:
                    return {"status": "UNRESOLVED", "distance": None, "witness": None,
                            "states_examined": examined, "reason": "exact subsystem-distance state budget exhausted"}
                if time.monotonic() >= deadline:
                    return {"status": "UNRESOLVED", "distance": None, "witness": None,
                            "states_examined": examined, "reason": "exact subsystem-distance wall-clock budget exhausted"}
                examined += 1
                x_mask = z_mask = 0
                for position, symbol in zip(positions, symbols):
                    if symbol in ("X", "Y"):
                        x_mask |= 1 << position
                    if symbol in ("Z", "Y"):
                        z_mask |= 1 << position
                error = (x_mask, z_mask)
                if not _commutes_with(error, checks):
                    continue
                vector = _stabilizer_vector(error, n_qubits)
                remainder = vector
                for row, pivot in zip(reduced, pivots):
                    if (remainder >> pivot) & 1:
                        remainder ^= row
                if remainder:
                    return {"status": "EXACT", "distance": weight,
                            "witness": _operator_string(x_mask, z_mask, n_qubits),
                            "states_examined": examined,
                            "reason": "all lower-weight Paulis were exhaustively excluded"}
    return {"status": "INVALID", "distance": None, "witness": None,
            "states_examined": examined, "reason": "no logical Pauli exists for a nonzero logical subsystem"}


def verify_subsystem_code(
    gauge_generators: Iterable[str],
    *,
    n_qubits: int,
    max_states: int = 2_000_000,
    time_limit_seconds: float = 10.0,
) -> dict:
    """Referee subsystem algebra, gauge/stabilizer ranks and exact bare/dressed distance.

    ``dressed_distance`` searches the stabilizer centralizer outside the gauge group;
    ``bare_distance`` searches the gauge centralizer outside the stabilizer group.
    The referee checks signs in the derived centre.  It assumes supplied gauge
    generators have +1 sign and makes no threshold or device-performance claim.
    """
    n = _validate_n(n_qubits)
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if isinstance(time_limit_seconds, bool) or not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be finite and positive")
    rows = [str(row).upper() for row in gauge_generators]
    if not rows:
        raise ValueError("at least one gauge generator is required")
    parsed = [_parse_pauli_string(row, n) for row in rows]
    if any(x == 0 and z == 0 for x, z in parsed):
        return {"schema_version": 1, "validator": ADVANCED_VALIDATOR_VERSION,
                "status": "INVALID", "reason": "identity is not an admissible gauge generator",
                "code": {"n": n, "k": None, "gauge_qubits": None}}
    center_basis, center_error = _phase_aware_center(parsed, n)
    if center_error:
        return {"schema_version": 1, "validator": ADVANCED_VALIDATOR_VERSION,
                "status": "INVALID", "reason": center_error,
                "code": {"n": n, "k": None, "gauge_qubits": None}}

    gauge_vectors = [_stabilizer_vector(pair, n) for pair in parsed]
    gauge_rref, _ = _rref(gauge_vectors, 2 * n)
    center_rows = [center_basis[pivot] for pivot in sorted(center_basis)]
    center_vectors = [_stabilizer_vector((op[0], op[1]), n) for op in center_rows]
    center_rref, _ = _rref(center_vectors, 2 * n)
    rank_g, rank_s = len(gauge_rref), len(center_rref)
    symplectic_rank = rank_g - rank_s
    if symplectic_rank < 0 or symplectic_rank % 2:
        return {"schema_version": 1, "validator": ADVANCED_VALIDATOR_VERSION,
                "status": "INVALID", "reason": "gauge rank minus centre rank must be a non-negative even integer",
                "checks": {"gauge_rank": rank_g, "stabilizer_rank": rank_s}}
    gauge_qubits = symplectic_rank // 2
    logical_qubits = n - rank_s - gauge_qubits
    if logical_qubits < 0:
        return {"schema_version": 1, "validator": ADVANCED_VALIDATOR_VERSION,
                "status": "INVALID", "reason": "subsystem dimension formula gives negative logical dimension",
                "checks": {"gauge_rank": rank_g, "stabilizer_rank": rank_s}}
    if logical_qubits == 0:
        return {"schema_version": 1, "validator": ADVANCED_VALIDATOR_VERSION,
                "status": "VALID", "code_type": "subsystem stabilizer code",
                "checks": {"gauge_generators": len(parsed), "gauge_rank": rank_g,
                           "stabilizer_rank": rank_s, "derived_center_generators": [
                               {"pauli": _operator_string(op[0], op[1], n), "phase_mod4": op[2]}
                               for op in center_rows],
                           "gauge_commutation_matrix_rank": symplectic_rank},
                "code": {"n": n, "k": 0, "gauge_qubits": gauge_qubits,
                         "stabilizer_rank": rank_s, "dressed_distance": None, "bare_distance": None},
                "distance": {"status": "NOT_APPLICABLE", "reason": "no logical qubits are encoded"}}

    center_checks = [(op[0], op[1]) for op in center_rows]
    deadline = time.monotonic() + time_limit_seconds
    dressed = _subsystem_distance(center_checks, gauge_vectors, n,
                                  max_states=max_states, deadline=deadline)
    bare = _subsystem_distance(parsed, center_vectors, n,
                               max_states=max_states, deadline=deadline)
    if dressed["status"] == "INVALID" or bare["status"] == "INVALID":
        distance_status = "INVALID"
    elif dressed["status"] == bare["status"] == "EXACT":
        distance_status = "EXACT"
    else:
        distance_status = "UNRESOLVED"
    result = {
        "schema_version": 1,
        "validator": ADVANCED_VALIDATOR_VERSION,
        "status": "VALID" if distance_status == "EXACT" else distance_status,
        "code_type": "subsystem stabilizer code",
        "checks": {
            "gauge_generators": len(parsed),
            "gauge_rank": rank_g,
            "stabilizer_rank": rank_s,
            "derived_center_generators": [
                {"pauli": _operator_string(op[0], op[1], n), "phase_mod4": op[2]}
                for op in center_rows
            ],
            "gauge_commutation_matrix_rank": symplectic_rank,
        },
        "code": {"n": n, "k": logical_qubits, "gauge_qubits": gauge_qubits,
                 "stabilizer_rank": rank_s, "dressed_distance": dressed.get("distance"),
                 "bare_distance": bare.get("distance")},
        "distance": {"status": distance_status, "dressed": dressed, "bare": bare},
        "evidence": {
            "method": "binary symplectic gauge-centre nullspace plus exhaustive increasing-weight Pauli enumeration",
            "max_states_per_distance": max_states,
            "time_limit_seconds": time_limit_seconds,
            "phase_convention": "all supplied gauge generators are +1 Hermitian Paulis; derived centre signs are tracked",
        },
    }
    if distance_status == "EXACT" and (dressed["distance"] is None or bare["distance"] is None):
        result["status"] = "INVALID"
        result["reason"] = "nonzero logical dimension but no dressed or bare logical operator was found"
    return result


@dataclass(frozen=True)
class CircuitNoiseModel:
    """Independent per-location noise probabilities for a sampled Pauli circuit."""
    one_qubit_depolarizing: float = 0.0
    two_qubit_depolarizing: float = 0.0
    idle_depolarizing: float = 0.0
    measurement_flip: float = 0.0
    reset_error: float = 0.0
    leakage_rate: float = 0.0
    leakage_spread_probability: float = 0.0

    def __post_init__(self):
        for field_name, value in self.__dict__.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{field_name} must be a finite probability in [0, 1]")


def _apply_pauli_frame(frame: list[list[int]], q: int, pauli: str) -> None:
    if pauli in ("X", "Y"):
        frame[q][0] ^= 1
    if pauli in ("Z", "Y"):
        frame[q][1] ^= 1


def _pauli_frame_string(frame: Sequence[Sequence[int]]) -> str:
    return _operator_string(sum(x << q for q, (x, _z) in enumerate(frame)),
                            sum(z << q for q, (_x, z) in enumerate(frame)), len(frame))


def simulate_circuit_level_noise(
    circuit: Sequence[Mapping],
    *,
    n_qubits: int,
    noise: CircuitNoiseModel | None = None,
    seed: int = 0,
    initial_paulis: Mapping[int, str] | None = None,
    detectors: Mapping[str, Sequence[str]] | None = None,
) -> dict:
    """Sample a user-supplied Clifford syndrome circuit with Pauli-frame faults.

    Supported operations: H, S, CX, IDLE, R0, R+, MZ, MX, and an explicit
    CORRELATED_PAULI fault location.  A leakage flag is absorbing until reset;
    leaked-qubit interactions can spread erasure flags according to the model.
    This is a transparent Pauli-frame / erasure approximation, not a qutrit
    simulator or a replacement for circuit-specific stabilizer simulation.
    """
    n = _validate_n(n_qubits)
    model = noise or CircuitNoiseModel()
    if not isinstance(model, CircuitNoiseModel):
        raise TypeError("noise must be a CircuitNoiseModel")
    rng = random.Random(seed)
    frame = [[0, 0] for _ in range(n)]
    for qubit, pauli in (initial_paulis or {}).items():
        if isinstance(qubit, bool) or not isinstance(qubit, int) or not 0 <= qubit < n:
            raise ValueError("initial_paulis contains an out-of-range qubit index")
        if not isinstance(pauli, str) or pauli.upper() not in ("X", "Y", "Z"):
            raise ValueError("initial_paulis values must be X, Y, or Z")
        _apply_pauli_frame(frame, qubit, pauli.upper())
    leaked: set[int] = set()
    measurements: dict[str, int] = {}
    faults = []
    allowed = {"H", "S", "CX", "IDLE", "R0", "R+", "MZ", "MX", "CORRELATED_PAULI"}

    for index, raw in enumerate(circuit):
        if not isinstance(raw, Mapping):
            raise ValueError(f"circuit[{index}] must be a mapping")
        op = str(raw.get("op", "")).upper()
        if op not in allowed:
            raise ValueError(f"circuit[{index}] has unsupported operation {op!r}")
        qubits = raw.get("qubits", [])
        if op == "CX":
            if not isinstance(qubits, Sequence) or isinstance(qubits, (str, bytes)) or len(qubits) != 2:
                raise ValueError(f"circuit[{index}] CX requires two qubits")
        elif op == "CORRELATED_PAULI":
            if not isinstance(qubits, Sequence) or isinstance(qubits, (str, bytes)) or not qubits:
                raise ValueError(f"circuit[{index}] correlated fault needs at least one qubit")
        else:
            if not isinstance(qubits, Sequence) or isinstance(qubits, (str, bytes)) or len(qubits) != 1:
                raise ValueError(f"circuit[{index}] {op} requires one qubit")
        if any(isinstance(q, bool) or not isinstance(q, int) or q < 0 or q >= n for q in qubits):
            raise ValueError(f"circuit[{index}] references a qubit outside [0,{n})")
        if len(set(qubits)) != len(qubits):
            raise ValueError(f"circuit[{index}] repeats a qubit")

        if op == "H":
            q = qubits[0]
            frame[q][0], frame[q][1] = frame[q][1], frame[q][0]
        elif op == "S":
            q = qubits[0]
            frame[q][1] ^= frame[q][0]
        elif op == "CX":
            control, target = qubits
            frame[target][0] ^= frame[control][0]
            frame[control][1] ^= frame[target][1]
        elif op in ("R0", "R+"):
            q = qubits[0]
            frame[q] = [0, 0]
            leaked.discard(q)
            if rng.random() < model.reset_error:
                error = rng.choice(("X", "Y", "Z"))
                _apply_pauli_frame(frame, q, error)
                faults.append({"location": index, "type": "reset_pauli", "qubits": [q], "pauli": error})
        elif op in ("MZ", "MX"):
            q = qubits[0]
            value = frame[q][0] if op == "MZ" else frame[q][1]
            if rng.random() < model.measurement_flip:
                value ^= 1
                faults.append({"location": index, "type": "measurement_flip", "qubits": [q]})
            measurement_id = str(raw.get("measurement_id", index))
            if measurement_id in measurements:
                raise ValueError(f"duplicate measurement_id {measurement_id!r}")
            measurements[measurement_id] = value
            frame[q] = [0, 0]
        elif op == "CORRELATED_PAULI":
            paulis = str(raw.get("pauli", "")).upper()
            probability = raw.get("probability", 1.0)
            if len(paulis) != len(qubits) or any(p not in "IXYZ" for p in paulis):
                raise ValueError(f"circuit[{index}] correlated pauli string must match qubits and use IXYZ")
            if isinstance(probability, bool) or not isinstance(probability, (int, float)) or not math.isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError(f"circuit[{index}] probability must be in [0,1]")
            if rng.random() < probability:
                for q, pauli in zip(qubits, paulis):
                    _apply_pauli_frame(frame, q, pauli)
                faults.append({"location": index, "type": "correlated_pauli", "qubits": list(qubits), "pauli": paulis})

        # Sample gate/idle depolarizing faults after the ideal Clifford action.
        if op in ("H", "S"):
            for q in qubits:
                if rng.random() < model.one_qubit_depolarizing:
                    error = rng.choice(("X", "Y", "Z"))
                    _apply_pauli_frame(frame, q, error)
                    faults.append({"location": index, "type": "one_qubit_depolarizing", "qubits": [q], "pauli": error})
        elif op == "CX":
            if rng.random() < model.two_qubit_depolarizing:
                code = rng.randrange(1, 16)
                symbols = ("I", "X", "Y", "Z")
                first, second = symbols[code // 4], symbols[code % 4]
                _apply_pauli_frame(frame, qubits[0], first)
                _apply_pauli_frame(frame, qubits[1], second)
                faults.append({"location": index, "type": "two_qubit_depolarizing", "qubits": list(qubits), "pauli": first + second})
        elif op == "IDLE":
            q = qubits[0]
            if rng.random() < model.idle_depolarizing:
                error = rng.choice(("X", "Y", "Z"))
                _apply_pauli_frame(frame, q, error)
                faults.append({"location": index, "type": "idle_depolarizing", "qubits": [q], "pauli": error})

        # First spread already-active leakage through this entangling gate,
        # then sample new leakage at the current location.  A reset remains the
        # only operation that clears an erasure flag.
        if op == "CX":
            for source, target in ((qubits[0], qubits[1]), (qubits[1], qubits[0])):
                if source in leaked and target not in leaked and rng.random() < model.leakage_spread_probability:
                    leaked.add(target)
                    faults.append({"location": index, "type": "leakage_spread_flag", "qubits": [source, target]})
        for q in qubits:
            if op not in ("MZ", "MX", "R0", "R+", "CORRELATED_PAULI") and q not in leaked and rng.random() < model.leakage_rate:
                leaked.add(q)
                faults.append({"location": index, "type": "leakage_flag", "qubits": [q]})

    detector_events = {}
    for detector_id, measurement_ids in (detectors or {}).items():
        missing = [key for key in measurement_ids if str(key) not in measurements]
        if missing:
            raise ValueError(f"detector {detector_id!r} references unknown measurements: {missing}")
        detector_events[str(detector_id)] = sum(measurements[str(key)] for key in measurement_ids) & 1

    return {
        "status": "SAMPLED",
        "seed": seed,
        "measurements": measurements,
        "detector_events": detector_events,
        "final_pauli_frame": _pauli_frame_string(frame),
        "final_leaked_qubits": sorted(leaked),
        "faults": faults,
        "noise_model": model.__dict__.copy(),
        "limitations": [
            "requires a user-supplied circuit and detector definition",
            "leakage is an erasure-flag approximation, not qutrit-level leakage dynamics",
            "no automatic logical-failure claim is made without a decoder and code-aware failure evaluator",
        ],
    }


def _syndrome_from_error(error: int, checks: Sequence[int]) -> int:
    syndrome = 0
    for i, row in enumerate(checks):
        if (error & row).bit_count() & 1:
            syndrome |= 1 << i
    return syndrome


def _solve_gf2(rows: Sequence[int], rhs: Sequence[int], n_variables: int) -> list[int] | None:
    """Solve A x=b over GF(2), setting all free variables to zero."""
    if len(rows) != len(rhs):
        raise ValueError("rows and rhs must have equal lengths")
    work = [int(row) | ((int(value) & 1) << n_variables) for row, value in zip(rows, rhs)]
    pivots = []
    rank = 0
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


def decode_css_bp_osd(
    checks: Iterable[int],
    syndrome: Sequence[int] | int,
    *,
    n_qubits: int,
    p: float,
    max_iterations: int = 50,
    osd_order: int = 2,
    osd_window: int = 16,
) -> dict:
    """Decode one binary CSS error component using sum-product BP + OSD.

    ``checks`` is the parity-check matrix as integer bitmasks.  This routine
    decodes X- or Z-component syndromes under an iid binary symmetric channel;
    invoke it separately for the two CSS components.

    Three sources of candidates are compared: the belief-propagation hard
    decision when it reproduces the syndrome, every correction of at most two
    flips (exact search), and ordered-statistics solutions built from the bits
    belief propagation rates most likely flipped, with a bounded search over
    the next-likeliest bits.  The candidate with the fewest flips wins, which
    is the likeliest error under the stated channel; beliefs only break ties.
    The result is therefore a minimum-weight correction whenever one of weight
    two or less exists.  Above that it is a heuristic, not a maximum-likelihood
    decoder, and it does not account for degeneracy.
    """
    n = _validate_n(n_qubits)
    matrix = [int(row) for row in checks]
    if any(row < 0 or row >> n for row in matrix):
        raise ValueError("check row contains bits outside the declared register")
    if not matrix:
        raise ValueError("at least one parity check is required")
    if isinstance(syndrome, bool):
        raise ValueError("syndrome must be a bitmask or a sequence of binary values")
    if isinstance(syndrome, int):
        target = [(syndrome >> i) & 1 for i in range(len(matrix))]
        if syndrome < 0 or syndrome >> len(matrix):
            raise ValueError("syndrome mask has bits outside the check register")
    else:
        target = list(syndrome)
        if len(target) != len(matrix) or any(value not in (0, 1) for value in target):
            raise ValueError("syndrome must contain one binary value per check")
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 < p < 0.5:
        raise ValueError("p must be strictly between 0 and 0.5")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")
    if isinstance(osd_order, bool) or not isinstance(osd_order, int) or not 0 <= osd_order <= 4:
        raise ValueError("osd_order must be an integer in [0,4]")
    if isinstance(osd_window, bool) or not isinstance(osd_window, int) or osd_window < 1:
        raise ValueError("osd_window must be a positive integer")

    check_neighbours = [[v for v in range(n) if (row >> v) & 1] for row in matrix]
    variable_neighbours = [[] for _ in range(n)]
    for c, neighbours in enumerate(check_neighbours):
        for v in neighbours:
            variable_neighbours[v].append(c)
    if any(not neighbours for neighbours in check_neighbours):
        if any(target[c] for c, neighbours in enumerate(check_neighbours) if not neighbours):
            return {"status": "NO_SOLUTION", "reason": "nonzero syndrome on an empty parity check"}

    prior = math.log((1.0 - p) / p)
    q_messages = {(c, v): prior for c, neighbours in enumerate(check_neighbours) for v in neighbours}
    r_messages = {(c, v): 0.0 for c, neighbours in enumerate(check_neighbours) for v in neighbours}
    posterior = [prior] * n
    bp_candidate = None
    iterations = 0
    for iteration in range(1, max_iterations + 1):
        for c, neighbours in enumerate(check_neighbours):
            sign = -1.0 if target[c] else 1.0
            for v in neighbours:
                product_value = sign
                for other in neighbours:
                    if other != v:
                        product_value *= math.tanh(q_messages[(c, other)] / 2.0)
                product_value = max(-0.999999999, min(0.999999999, product_value))
                r_messages[(c, v)] = 2.0 * math.atanh(product_value)
        for v, neighbours in enumerate(variable_neighbours):
            posterior[v] = prior + sum(r_messages[(c, v)] for c in neighbours)
        for c, neighbours in enumerate(check_neighbours):
            for v in neighbours:
                q_messages[(c, v)] = prior + sum(r_messages[(other, v)] for other in variable_neighbours[v] if other != c)
        hard = sum((1 << v) for v, llr in enumerate(posterior) if llr < 0)
        iterations = iteration
        if _syndrome_from_error(hard, matrix) == sum(bit << i for i, bit in enumerate(target)):
            bp_candidate = hard
            break

    # Ordered-statistics step. The information set is built from the bits that
    # belief propagation thinks are MOST LIKELY FLIPPED (smallest log-likelihood
    # ratio first), as in ordered-statistics decoding; the remaining bits are
    # set to zero except for a bounded search over the likeliest of them.
    target_mask = sum(bit << i for i, bit in enumerate(target))
    column_vectors = [sum(((row >> v) & 1) << c for c, row in enumerate(matrix)) for v in range(n)]
    by_flip_likelihood = sorted(range(n), key=lambda v: (posterior[v], v))
    basis_variables = []
    basis_vectors = []
    for variable in by_flip_likelihood:
        candidate_rank = len(_rref(basis_vectors + [column_vectors[variable]], len(matrix))[0])
        if candidate_rank > len(basis_vectors):
            basis_variables.append(variable)
            basis_vectors.append(column_vectors[variable])
    rank = len(basis_variables)
    if rank == 0:
        if any(target):
            return {"status": "NO_SOLUTION", "reason": "syndrome is outside the column space of H"}
        return {"status": "DECODED",
                "method": "sum-product belief propagation with bounded reliability-ordered OSD",
                "correction_mask": 0, "correction_qubits": [], "correction_weight": 0,
                "iterations": iterations, "bp_converged": bp_candidate is not None,
                "osd_patterns_tested": 0, "exact_low_weight_candidates": 1,
                "osd_order": osd_order, "osd_window": [], "posterior_cost": 0.0,
                "candidate_ranking": _CSS_CANDIDATE_RANKING,
                "model": "iid binary symmetric channel; one CSS Pauli component at a time"}

    basis_set = set(basis_variables)
    nonbasis = [v for v in by_flip_likelihood if v not in basis_set]
    window = nonbasis[:min(len(nonbasis), osd_window)]
    patterns_tested = 0

    def soft_score(candidate: int) -> float:
        total = 0.0
        for v, llr in enumerate(posterior):
            signed = llr if ((candidate >> v) & 1) == 0 else -llr
            total += math.log1p(math.exp(max(-60.0, min(60.0, -signed))))
        return total

    # Candidates are ranked by the channel itself: under an iid bit-flip channel
    # with p < 1/2 the likeliest error with a given syndrome has the fewest
    # flips. Belief-propagation beliefs only break ties. Ranking by the beliefs
    # alone would make the belief-propagation answer unbeatable by construction.
    best = None
    best_key = None

    def consider(candidate: int) -> None:
        nonlocal best, best_key
        key = (candidate.bit_count(), soft_score(candidate), candidate)
        if best_key is None or key < best_key:
            best, best_key = candidate, key

    if bp_candidate is not None:
        consider(bp_candidate)

    # Exact search for every correction of at most two flips. This makes the
    # result a minimum-weight correction whenever one of weight <= 2 exists,
    # whatever belief propagation did.
    low_weight = 0
    if target_mask == 0:
        consider(0)
        low_weight += 1
    first_with_column = {}
    for v, column in enumerate(column_vectors):
        first_with_column.setdefault(column, v)
    if target_mask in first_with_column and target_mask != 0:
        consider(1 << first_with_column[target_mask])
        low_weight += 1
    for v, column in enumerate(column_vectors):
        partner = first_with_column.get(column ^ target_mask)
        if partner is not None and partner != v:
            consider((1 << v) | (1 << partner))
            low_weight += 1

    check_rows_for_basis = [sum(((row >> v) & 1) << j for j, v in enumerate(basis_variables)) for row in matrix]
    for order in range(min(osd_order, len(window)) + 1):
        for subset in combinations(window, order):
            patterns_tested += 1
            residual = target_mask
            pattern_mask = 0
            for variable in subset:
                pattern_mask |= 1 << variable
                residual ^= column_vectors[variable]
            rhs = [(residual >> c) & 1 for c in range(len(matrix))]
            basis_solution = _solve_gf2(check_rows_for_basis, rhs, rank)
            if basis_solution is None:
                continue
            candidate = pattern_mask
            for j, bit in enumerate(basis_solution):
                if bit:
                    candidate |= 1 << basis_variables[j]
            if _syndrome_from_error(candidate, matrix) != target_mask:
                continue
            consider(candidate)

    if best is None:
        return {"status": "NO_SOLUTION", "reason": "syndrome is inconsistent with the supplied parity-check matrix"}
    return {
        "status": "DECODED",
        "method": "sum-product belief propagation with bounded reliability-ordered OSD",
        "correction_mask": best,
        "correction_qubits": [v for v in range(n) if (best >> v) & 1],
        "correction_weight": best.bit_count(),
        "iterations": iterations,
        "bp_converged": bp_candidate is not None,
        "osd_patterns_tested": patterns_tested,
        "exact_low_weight_candidates": low_weight,
        "osd_order": osd_order,
        "osd_window": window,
        "posterior_cost": best_key[1],
        "candidate_ranking": _CSS_CANDIDATE_RANKING,
        "model": "iid binary symmetric channel; one CSS Pauli component at a time",
    }


def decode_graphlike_mwpm(
    syndrome: Sequence[int] | int,
    edges: Sequence[Mapping],
    *,
    detector_count: int,
) -> dict:
    """Decode a graphlike detector syndrome using minimum-weight perfect matching.

    Each edge has ``u``, ``v`` (or ``None`` for a boundary), ``weight`` and
    ``qubit_id``. Requires the optional ``networkx`` dependency. Parallel
    detector edges are preserved as graph edges and the least-weight edge is
    selected deterministically when reconstructing a path.
    """
    if isinstance(detector_count, bool) or not isinstance(detector_count, int) or detector_count < 1:
        raise ValueError("detector_count must be a positive integer")
    if isinstance(syndrome, bool):
        raise ValueError("syndrome must be a bitmask or a sequence of binary values")
    if isinstance(syndrome, int):
        if syndrome < 0 or syndrome >> detector_count:
            raise ValueError("syndrome mask is outside detector register")
        defects = [i for i in range(detector_count) if (syndrome >> i) & 1]
    else:
        bits = list(syndrome)
        if len(bits) != detector_count or any(bit not in (0, 1) for bit in bits):
            raise ValueError("syndrome must contain one binary value per detector")
        defects = [i for i, bit in enumerate(bits) if bit]
    if not defects:
        return {"status": "DECODED", "method": "MWPM", "correction_qubits": [], "matching_cost": 0.0}
    try:
        import networkx as nx
    except ImportError as exc:
        raise RuntimeError("decode_graphlike_mwpm requires the optional 'qec' extra (networkx)") from exc

    graph = nx.MultiGraph()
    graph.add_nodes_from(range(detector_count))
    for index, edge in enumerate(edges):
        if not isinstance(edge, Mapping) or "u" not in edge or "weight" not in edge or "qubit_id" not in edge:
            raise ValueError(f"edges[{index}] requires u, weight, and qubit_id")
        u, v = edge["u"], edge.get("v")
        if isinstance(u, bool) or not isinstance(u, int) or not 0 <= u < detector_count:
            raise ValueError(f"edges[{index}].u is outside the detector register")
        if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < detector_count):
            raise ValueError(f"edges[{index}].v is outside the detector register")
        weight = edge["weight"]
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight < 0:
            raise ValueError(f"edges[{index}].weight must be finite and non-negative")
        other = _BOUNDARY if v is None else v
        if u == other:
            raise ValueError("detector edge cannot be a self-loop")
        try:
            hash(edge["qubit_id"])
        except TypeError as exc:
            raise ValueError(f"edges[{index}].qubit_id must be hashable") from exc
        graph.add_edge(u, other, key=index, weight=float(weight), qubit_id=edge["qubit_id"])
    if _BOUNDARY not in graph:
        graph.add_node(_BOUNDARY)

    shortest = {}
    for defect in defects:
        distances, paths = nx.single_source_dijkstra(graph, defect, weight="weight")
        shortest[defect] = (distances, paths)
    matching_graph = nx.Graph()
    d_nodes = [("defect", i) for i in range(len(defects))]
    b_nodes = [("boundary-copy", i) for i in range(len(defects))]
    matching_graph.add_nodes_from(d_nodes + b_nodes)
    for i, left in enumerate(defects):
        for j in range(i + 1, len(defects)):
            right = defects[j]
            distance = shortest[left][0].get(right)
            if distance is not None:
                matching_graph.add_edge(d_nodes[i], d_nodes[j], weight=float(distance))
        boundary_distance = shortest[left][0].get(_BOUNDARY)
        if boundary_distance is not None:
            for boundary_node in b_nodes:
                matching_graph.add_edge(d_nodes[i], boundary_node, weight=float(boundary_distance))
    for i in range(len(b_nodes)):
        for j in range(i + 1, len(b_nodes)):
            matching_graph.add_edge(b_nodes[i], b_nodes[j], weight=0.0)
    matching = nx.algorithms.matching.min_weight_matching(matching_graph, weight="weight")
    if len(matching) * 2 != 2 * len(defects):
        return {"status": "NO_SOLUTION", "reason": "detector graph has no perfect matching for this syndrome"}

    correction = set()
    total_cost = 0.0
    for left_node, right_node in matching:
        if left_node[0] == "boundary-copy" and right_node[0] == "boundary-copy":
            continue
        if left_node[0] == "boundary-copy":
            left_node, right_node = right_node, left_node
        defect_index = left_node[1]
        source = defects[defect_index]
        if right_node[0] == "defect":
            target_node = defects[right_node[1]]
        else:
            target_node = _BOUNDARY
        path = shortest[source][1][target_node]
        for a, b in zip(path, path[1:]):
            parallel = graph.get_edge_data(a, b)
            chosen = min(parallel.values(), key=lambda item: (item["weight"], str(item["qubit_id"])))
            correction.symmetric_difference_update((chosen["qubit_id"],))
        total_cost += shortest[source][0][target_node]
    return {
        "status": "DECODED",
        "method": "minimum-weight perfect matching on graphlike detector graph",
        "correction_qubits": sorted(correction, key=str),
        "matching_cost": total_cost,
        "defects": defects,
        "limitations": ["graphlike independent-edge fault model only", "equal-cost parallel-edge ties resolve lexicographically by qubit_id"],
    }


def wilson_interval(successes: int, trials: int, *, z: float = 1.96) -> tuple[float, float]:
    """Two-sided Wilson score interval for a binomial probability."""
    if isinstance(trials, bool) or not isinstance(trials, int) or trials < 1:
        raise ValueError("trials must be a positive integer")
    if isinstance(successes, bool) or not isinstance(successes, int) or not 0 <= successes <= trials:
        raise ValueError("successes must be an integer in [0,trials]")
    if not isinstance(z, (int, float)) or not math.isfinite(z) or z <= 0:
        raise ValueError("z must be finite and positive")
    p_hat = successes / trials
    z2 = z * z
    denominator = 1.0 + z2 / trials
    center = (p_hat + z2 / (2 * trials)) / denominator
    half = z * math.sqrt((p_hat * (1 - p_hat) + z2 / (4 * trials)) / trials) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def run_finite_size_sweep(
    code_distances: Sequence[int],
    physical_error_rates: Sequence[float],
    *,
    shots_per_point: int,
    trial: Callable[[int, float, int], bool],
    seed: int = 0,
) -> dict:
    """Run seeded Monte Carlo points and retain binomial uncertainty per point.

    ``trial(distance, physical_error_rate, shot_seed)`` must return whether a
    logical failure occurred. The function intentionally knows nothing about
    a particular circuit or decoder; the caller must bind those explicitly.
    """
    raw_distances = list(code_distances)
    if not raw_distances or any(isinstance(d, bool) or not isinstance(d, int) or d < 1 for d in raw_distances):
        raise ValueError("code_distances must contain positive integers")
    distances = sorted(set(raw_distances))
    raw_rates = list(physical_error_rates)
    if not raw_rates or any(isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1 for p in raw_rates):
        raise ValueError("physical_error_rates must be non-empty probabilities in [0,1]")
    rates = sorted(set(float(p) for p in raw_rates))
    if isinstance(shots_per_point, bool) or not isinstance(shots_per_point, int) or shots_per_point < 1:
        raise ValueError("shots_per_point must be a positive integer")
    if not callable(trial):
        raise TypeError("trial must be callable")
    rng = random.Random(seed)
    rows = []
    for distance in distances:
        for p in rates:
            failures = 0
            for _ in range(shots_per_point):
                outcome = trial(distance, p, rng.randrange(0, 2**32))
                if not isinstance(outcome, bool):
                    raise TypeError("trial must return bool for each shot")
                failures += int(outcome)
            lower, upper = wilson_interval(failures, shots_per_point)
            rows.append({"distance": distance, "physical_error_rate": p,
                         "failures": failures, "shots": shots_per_point,
                         "logical_failure_rate": failures / shots_per_point,
                         "wilson_95_interval": [lower, upper]})
    return {"status": "COMPLETED", "seed": seed, "rows": rows,
            "scope": "finite-size Monte Carlo only; not an asymptotic threshold claim"}


def _crossing(x_values: Sequence[float], left: Sequence[float], right: Sequence[float]):
    deltas = [a - b for a, b in zip(left, right)]
    for i in range(len(x_values)):
        if deltas[i] == 0:
            return x_values[i]
        if i + 1 < len(x_values) and deltas[i] * deltas[i + 1] < 0:
            fraction = abs(deltas[i]) / (abs(deltas[i]) + abs(deltas[i + 1]))
            return x_values[i] + fraction * (x_values[i + 1] - x_values[i])
    return None


def analyze_finite_size_crossings(
    sweep: Mapping,
    *,
    posterior_samples: int = 1000,
    seed: int = 0,
) -> dict:
    """Estimate adjacent-distance crossings with Jeffreys-binomial uncertainty.

    The reported 95% interval is a posterior Monte Carlo credible interval for
    finite-size curve crossings, not a thermodynamic-limit threshold interval.
    """
    rows = sweep.get("rows") if isinstance(sweep, Mapping) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("sweep must contain a non-empty rows list")
    if isinstance(posterior_samples, bool) or not isinstance(posterior_samples, int) or posterior_samples < 100:
        raise ValueError("posterior_samples must be an integer >=100")
    by_distance = {}
    for row in rows:
        distance = row["distance"]
        p = float(row["physical_error_rate"])
        failures, shots = row["failures"], row["shots"]
        if not isinstance(failures, int) or not isinstance(shots, int) or shots < 1 or not 0 <= failures <= shots:
            raise ValueError("sweep row contains invalid binomial counts")
        by_distance.setdefault(distance, {})[p] = (failures, shots)
    distances = sorted(by_distance)
    rng = random.Random(seed)
    pair_results = []
    for low, high in zip(distances, distances[1:]):
        common_p = sorted(set(by_distance[low]) & set(by_distance[high]))
        if len(common_p) < 2:
            continue
        low_rates = [by_distance[low][p][0] / by_distance[low][p][1] for p in common_p]
        high_rates = [by_distance[high][p][0] / by_distance[high][p][1] for p in common_p]
        point = _crossing(common_p, low_rates, high_rates)
        samples = []
        for _ in range(posterior_samples):
            sampled_low, sampled_high = [], []
            for p in common_p:
                f, s = by_distance[low][p]
                sampled_low.append(rng.betavariate(f + 0.5, s - f + 0.5))
                f, s = by_distance[high][p]
                sampled_high.append(rng.betavariate(f + 0.5, s - f + 0.5))
            crossing = _crossing(common_p, sampled_low, sampled_high)
            if crossing is not None:
                samples.append(crossing)
        samples.sort()
        crossing_fraction = len(samples) / posterior_samples
        if len(samples) >= 50 and crossing_fraction >= 0.5:
            lower = samples[int(0.025 * (len(samples) - 1))]
            upper = samples[int(0.975 * (len(samples) - 1))]
            median = samples[len(samples) // 2]
        else:
            lower = upper = median = None
        pair_results.append({"distances": [low, high], "crossing_estimate": point,
                             "posterior_median": median, "posterior_95_interval": [lower, upper] if median is not None else None,
                             "posterior_samples_with_crossing": len(samples),
                             "posterior_crossing_fraction": crossing_fraction})
    valid = [item["posterior_median"] for item in pair_results if item["posterior_median"] is not None]
    return {
        "status": "ESTIMATED" if valid else "UNRESOLVED",
        "adjacent_distance_crossings": pair_results,
        "finite_size_crossing_median": sorted(valid)[len(valid) // 2] if valid else None,
        "scope": "crossings among simulated finite code distances; not proof of an asymptotic threshold",
        "uncertainty_method": "Jeffreys Beta(0.5,0.5) binomial posterior Monte Carlo",
        "seed": seed,
    }


def _support(check: Sequence[int] | int, n_qubits: int) -> list[int]:
    if isinstance(check, bool):
        raise ValueError("check support must be an integer mask or a sequence of qubit indices")
    if isinstance(check, int):
        if check < 0 or check >> n_qubits:
            raise ValueError("check mask has bits outside the data register")
        return [q for q in range(n_qubits) if (check >> q) & 1]
    if not isinstance(check, Sequence) or isinstance(check, (str, bytes)):
        raise ValueError("check support must be an integer mask or a sequence of indices")
    positions = list(check)
    if any(isinstance(q, bool) or not isinstance(q, int) or q < 0 or q >= n_qubits for q in positions):
        raise ValueError("check support contains an invalid data-qubit index")
    if len(set(positions)) != len(positions):
        raise ValueError("check support repeats a data-qubit index")
    return sorted(positions)


def _shortest_path_length(adjacency: Mapping[int, set[int]], source: int, target: int):
    if source == target:
        return 0
    queue = deque([(source, 0)])
    visited = {source}
    while queue:
        node, distance = queue.popleft()
        for neighbour in adjacency.get(node, set()):
            if neighbour == target:
                return distance + 1
            if neighbour not in visited:
                visited.add(neighbour)
                queue.append((neighbour, distance + 1))
    return None


def estimate_hardware_resources(
    n_data_qubits: int,
    checks: Sequence[Sequence[int] | int],
    *,
    ancilla_count: int | None = None,
    connectivity_edges: Sequence[Sequence[int]] | None = None,
    data_placement: Sequence[int] | None = None,
    ancilla_placement: Sequence[int] | None = None,
) -> dict:
    """Estimate syndrome-extraction resources under an explicit simple layout.

    With a connectivity graph, logical data/ancilla placements are required or
    defaulted to consecutive physical indices.  Routing uses a conservative
    move-to-neighbour-and-restore swap estimate per interaction; it is not a
    schedule optimizer and is labelled as such in the output.
    """
    n = _validate_n(n_data_qubits)
    if not checks:
        raise ValueError("at least one check support is required")
    supports = [_support(check, n) for check in checks]
    if any(not support for support in supports):
        raise ValueError("zero-weight checks are not admissible for hardware accounting")
    ancillas = len(supports) if ancilla_count is None else ancilla_count
    if isinstance(ancillas, bool) or not isinstance(ancillas, int) or ancillas < 1:
        raise ValueError("ancilla_count must be a positive integer")
    if ancillas > len(supports):
        raise ValueError("ancilla_count cannot exceed the number of checks in this estimator")
    data_nodes = list(data_placement) if data_placement is not None else list(range(n))
    ancilla_nodes = list(ancilla_placement) if ancilla_placement is not None else list(range(n, n + ancillas))
    if len(data_nodes) != n or len(ancilla_nodes) != ancillas:
        raise ValueError("placement lengths must match data and ancilla counts")
    all_nodes = data_nodes + ancilla_nodes
    if any(isinstance(node, bool) or not isinstance(node, int) or node < 0 for node in all_nodes) or len(set(all_nodes)) != len(all_nodes):
        raise ValueError("physical placements must be distinct non-negative integer node IDs")

    interactions = [(check_index, data_index) for check_index, support in enumerate(supports) for data_index in support]
    degrees = [0] * n
    for support in supports:
        for q in support:
            degrees[q] += 1
    max_weight = max(map(len, supports))
    rounds = math.ceil(len(supports) / ancillas)
    result = {
        "status": "ABSTRACT_ONLY",
        "data_qubits": n,
        "measurement_ancillas": ancillas,
        "total_qubits": n + ancillas,
        "checks_measured": len(supports),
        "syndrome_rounds_lower_bound": rounds,
        "check_weights": [len(support) for support in supports],
        "maximum_check_weight": max_weight,
        "two_qubit_gate_interactions": len(interactions),
        "single_qubit_measurement_operations_total": len(supports),
        "parallel_two_qubit_depth_lower_bound": max(max_weight, max(degrees)),
        "data_qubit_check_degrees": degrees,
        "connectivity": {"provided": connectivity_edges is not None},
    }
    if connectivity_edges is None:
        result["routing"] = {"status": "NOT_EVALUATED", "reason": "no hardware connectivity graph supplied"}
        return result

    adjacency: dict[int, set[int]] = {}
    for index, edge in enumerate(connectivity_edges):
        if not isinstance(edge, Sequence) or isinstance(edge, (str, bytes)) or len(edge) != 2:
            raise ValueError(f"connectivity_edges[{index}] must be a pair")
        u, v = edge
        if any(isinstance(node, bool) or not isinstance(node, int) or node < 0 for node in (u, v)) or u == v:
            raise ValueError(f"connectivity_edges[{index}] has invalid endpoints")
        adjacency.setdefault(u, set()).add(v)
        adjacency.setdefault(v, set()).add(u)

    swap_estimate = 0
    unreachable = []
    distances = []
    for check_index, data_index in interactions:
        ancilla_node = ancilla_nodes[check_index % ancillas]
        data_node = data_nodes[data_index]
        distance = _shortest_path_length(adjacency, ancilla_node, data_node)
        if distance is None:
            unreachable.append({"check": check_index, "data_qubit": data_index,
                                "ancilla_node": ancilla_node, "data_node": data_node})
        else:
            distances.append(distance)
            swap_estimate += 2 * max(0, distance - 1)
    result["connectivity"].update({"physical_nodes": sorted(adjacency), "unreachable_interactions": len(unreachable)})
    if unreachable:
        result["status"] = "INFEASIBLE_LAYOUT"
        result["routing"] = {"status": "INFEASIBLE", "unreachable": unreachable}
    else:
        result["status"] = "ROUTING_ESTIMATED"
        result["routing"] = {
            "status": "CONNECTED",
            "max_shortest_path_edges": max(distances, default=0),
            "mean_shortest_path_edges": sum(distances) / len(distances) if distances else 0.0,
            "conservative_swap_estimate": swap_estimate,
            "method": "route each ancilla-data interaction along a shortest path and restore the ancilla position",
            "limitations": ["not a joint SWAP scheduler", "does not model crosstalk, calibrated gate times, or hardware-specific pulse constraints"],
        }
    return result


class QECXAdvancedScientificAdapter(QECXScientificAdapter):
    """Extend the shared QEC-X lifecycle with subsystem-code proposals/referee.

    The existing adapter remains the baseline.  This adapter adds rectangular
    Bacon-Shor subsystem proposals; circuit-level subsystem forward testing and
    independent replication remain unresolved until frozen decoder/noise cases
    and an external verifier are supplied.
    """
    domain_id = "qec-x-advanced"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._subsystem_cache = {}

    def propose(self, problem, budget: ScientificBudget):
        emitted = 0
        for candidate in super().propose(problem, budget):
            emitted += 1
            yield candidate
        problem = problem if isinstance(problem, Mapping) else {}
        max_qubits, _max_states, _time_limit = self._limits(problem, budget)
        subsystem_candidates = propose_bacon_shor_candidates(max_qubits=max_qubits)
        for candidate in subsystem_candidates:
            if emitted >= budget.max_candidates:
                break
            yield ScientificCandidate(
                candidate_id=f"subsystem-{candidate['candidate_id']}",
                payload={"code_type": "SUBSYSTEM", "candidate": candidate},
                proposer="qec-x-rectangular-bacon-shor-construction",
                resource_usage={"qubits": candidate["n_qubits"],
                                "gauge_generators": len(candidate["gauge_generators"])},
                metadata={"family": candidate["family"], "code_type": "SUBSYSTEM",
                          "grid_shape": candidate["metadata"].get("grid_shape")},
            )
            emitted += 1
        self.last_search_summary["proposed"] = emitted
        self.last_search_summary["proposal_space"] += " plus a bounded rectangular Bacon-Shor subsystem family"

    def adjudicate(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        if candidate.payload.get("code_type") != "SUBSYSTEM":
            return super().adjudicate(problem, candidate, budget)
        problem = problem if isinstance(problem, Mapping) else {}
        _max_qubits, max_states, time_limit = self._limits(problem, budget)
        record = candidate.payload["candidate"]
        result = verify_subsystem_code(
            record["gauge_generators"], n_qubits=record["n_qubits"],
            max_states=max_states, time_limit_seconds=time_limit,
        )
        self._subsystem_cache[candidate.candidate_id] = result
        verdict = result["status"] if result["status"] in {"VALID", "INVALID", "UNRESOLVED"} else "UNRESOLVED"
        return Adjudication(
            verdict, result.get("validator", ADVANCED_VALIDATOR_VERSION),
            result.get("reason", "independent subsystem symplectic referee completed"),
            {"code": result.get("code"), "checks": result.get("checks"),
             "distance": result.get("distance"), "candidate_digest": record["candidate_id"]},
        )

    def stability(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        if candidate.payload.get("code_type") != "SUBSYSTEM":
            return super().stability(problem, candidate, budget)
        record = candidate.payload["candidate"]
        _max_qubits, max_states, time_limit = self._limits(problem if isinstance(problem, Mapping) else {}, budget)
        original = self._subsystem_cache.get(candidate.candidate_id)
        if not original or original.get("status") != "VALID":
            return StageEvidence("stability", "unresolved", "subsystem-gauge-presentation",
                                 "initial subsystem referee result is unavailable or unresolved")
        generators = list(reversed(record["gauge_generators"]))
        generators.append(generators[0])
        changed = verify_subsystem_code(generators, n_qubits=record["n_qubits"],
                                        max_states=max_states,
                                        time_limit_seconds=time_limit)
        if changed.get("status") != "VALID":
            return StageEvidence("stability", "failed" if changed.get("status") == "INVALID" else "unresolved",
                                 "subsystem-gauge-presentation",
                                 "reordered/redundant gauge generators did not reproduce a valid result",
                                 {"transformed_referee": changed})
        keys = ("n", "k", "gauge_qubits", "stabilizer_rank", "dressed_distance", "bare_distance")
        if any(original["code"].get(key) != changed["code"].get(key) for key in keys):
            return StageEvidence("stability", "failed", "subsystem-gauge-presentation",
                                 "subsystem parameters changed under equivalent generator presentation")
        return StageEvidence("stability", "passed", "subsystem-gauge-presentation",
                             "subsystem parameters reproduced under gauge-generator permutation and redundancy",
                             {"code": original["code"], "scope": "algebraic invariance, not noise or hardware stability"})

    def forward_test(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        if candidate.payload.get("code_type") == "SUBSYSTEM":
            return StageEvidence("forward_test", "unresolved", "circuit-level-subsystem-forward-test",
                                 "subsystem circuit-level forward testing requires a frozen extraction circuit, calibrated noise model, and matched decoder baseline",
                                 {"implemented_primitives": ["sampled Clifford Pauli-frame noise", "BP+OSD for CSS components", "graphlike MWPM"],
                                  "not_yet_integrated": ["subsystem-specific circuit decoder and frozen matched-baseline runner"]})
        return super().forward_test(problem, candidate, budget)
