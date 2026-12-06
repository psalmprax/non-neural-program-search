"""QEC-X: evidence-first bounded CSS and general-stabilizer QEC discovery.

This module is deliberately separate from QPhase-N reversible-circuit synthesis.
It proposes selected CSS and non-CSS stabilizer constructions, independently
checks binary symplectic algebra (including stabilizer phase consistency) and
exact code distance when budgets permit, and evaluates exact ML decoders under
narrowly stated phenomenological data-error models.

A VALID result means the stated mathematical checks passed. It does not mean a
code is novel, fault-tolerant on a real device, threshold-competitive, or
experimentally validated. Search-space incompleteness is always reported.
"""
from __future__ import annotations

from itertools import combinations, product
import hashlib
import math
import json
import time
from typing import Iterable, Sequence
from collections.abc import Mapping

from scientific_search import Adjudication, ScientificBudget, ScientificCandidate, StageEvidence


SCHEMA_VERSION = 1
VALIDATOR_VERSION = "qec-x-symplectic-referee-0.2.0"


def _validate_n(n_qubits: int) -> int:
    if isinstance(n_qubits, bool) or not isinstance(n_qubits, int) or n_qubits < 1:
        raise ValueError("n_qubits must be a positive integer")
    return n_qubits


def _validate_rows(rows: Iterable[int], n_qubits: int, name: str) -> tuple[int, ...]:
    n = _validate_n(n_qubits)
    result = []
    for index, row in enumerate(rows):
        if isinstance(row, bool) or not isinstance(row, int):
            raise ValueError(f"{name}[{index}] must be an integer bit mask")
        if row < 0 or row >> n:
            raise ValueError(f"{name}[{index}] has bits outside the {n}-qubit register")
        result.append(row)
    return tuple(result)


def _rref(rows: Sequence[int], n_qubits: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Return nonzero GF(2) reduced rows and their pivot-column indices."""
    work = list(rows)
    pivots: list[int] = []
    rank = 0
    for column in range(n_qubits):
        pivot = next(
            (index for index in range(rank, len(work)) if (work[index] >> column) & 1),
            None,
        )
        if pivot is None:
            continue
        work[rank], work[pivot] = work[pivot], work[rank]
        pivot_row = work[rank]
        for index in range(len(work)):
            if index != rank and ((work[index] >> column) & 1):
                work[index] ^= pivot_row
        pivots.append(column)
        rank += 1
        if rank == len(work):
            break
    return tuple(work[:rank]), tuple(pivots)


def gf2_rank(rows: Iterable[int], n_qubits: int) -> int:
    """Rank of an integer-row binary matrix over GF(2)."""
    matrix = _validate_rows(rows, n_qubits, "rows")
    return len(_rref(matrix, n_qubits)[0])


def _reduce_mod_rowspace(
    value: int, reduced_rows: Sequence[int], pivots: Sequence[int]
) -> int:
    remainder = value
    for row, pivot in zip(reduced_rows, pivots):
        if (remainder >> pivot) & 1:
            remainder ^= row
    return remainder


def _syndrome_mask(error: int, checks: Sequence[int]) -> int:
    syndrome = 0
    for index, row in enumerate(checks):
        if ((error & row).bit_count() & 1):
            syndrome |= 1 << index
    return syndrome


def _first_noncommuting_pair(
    hx: Sequence[int], hz: Sequence[int]
) -> tuple[int, int] | None:
    for x_index, x_row in enumerate(hx):
        for z_index, z_row in enumerate(hz):
            if (x_row & z_row).bit_count() & 1:
                return x_index, z_index
    return None


def _candidate_digest(n_qubits: int, hx: Sequence[int], hz: Sequence[int]) -> str:
    payload = {
        "n_qubits": n_qubits,
        "hx": list(hx),
        "hz": list(hz),
        "field": "GF(2)",
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def make_css_candidate(
    hx: Iterable[int],
    hz: Iterable[int],
    *,
    n_qubits: int,
    family: str = "user-supplied CSS",
    description: str = "",
    metadata: dict | None = None,
) -> dict:
    """Create a JSON-serializable CSS candidate with a stable content digest."""
    n = _validate_n(n_qubits)
    x_rows = _validate_rows(hx, n, "hx")
    z_rows = _validate_rows(hz, n, "hz")
    return {
        "schema_version": SCHEMA_VERSION,
        "candidate_id": _candidate_digest(n, x_rows, z_rows),
        "family": str(family),
        "description": str(description),
        "n_qubits": n,
        "hx": list(x_rows),
        "hz": list(z_rows),
        "metadata": dict(metadata or {}),
    }


def steane_7_1_3() -> dict:
    """Return the standard CSS Steane [[7,1,3]] construction."""
    parity_rows = []
    for bit in range(3):
        row = 0
        for column in range(1, 8):
            if (column >> bit) & 1:
                row |= 1 << (column - 1)
        parity_rows.append(row)
    return make_css_candidate(
        parity_rows,
        parity_rows,
        n_qubits=7,
        family="Steane/Hamming CSS",
        description="Self-orthogonal [7,4,3] Hamming parity-check construction",
        metadata={"reference_parameters": {"n": 7, "k": 1, "d": 3}},
    )


def cycle_incidence_matrix(length: int) -> tuple[int, ...]:
    """Binary edge-vertex incidence rows for a cycle of length >= 3."""
    if isinstance(length, bool) or not isinstance(length, int) or length < 3:
        raise ValueError("cycle length must be an integer >= 3")
    return tuple(
        (1 << index) | (1 << ((index + 1) % length))
        for index in range(length)
    )


def build_hypergraph_product(
    h1: Iterable[int],
    n1: int,
    h2: Iterable[int],
    n2: int,
    *,
    family: str = "CSS hypergraph product",
    description: str = "",
) -> dict:
    """Build the Tillich-Zemor CSS hypergraph product of two binary matrices.

    The output has n = n1*n2 + m1*m2 qubits. Rows are encoded as integer
    bitmasks, with an explicit, deterministic tensor-product coordinate order.
    """
    n1 = _validate_n(n1)
    n2 = _validate_n(n2)
    a = _validate_rows(h1, n1, "h1")
    b = _validate_rows(h2, n2, "h2")
    m1, m2 = len(a), len(b)
    if not m1 or not m2:
        raise ValueError("hypergraph-product input matrices must each have at least one row")

    first_block = n1 * n2
    n_qubits = first_block + m1 * m2
    hx: list[int] = []
    hz: list[int] = []

    # H_X = [H1 kron I_n2 | I_m1 kron H2^T].
    for row_index, row in enumerate(a):
        for column2 in range(n2):
            mask = 0
            for column1 in range(n1):
                if (row >> column1) & 1:
                    mask |= 1 << (column1 * n2 + column2)
            for row2 in range(m2):
                if (b[row2] >> column2) & 1:
                    mask |= 1 << (first_block + row_index * m2 + row2)
            hx.append(mask)

    # H_Z = [I_n1 kron H2 | H1^T kron I_m2].
    for column1 in range(n1):
        for row2, row in enumerate(b):
            mask = 0
            for column2 in range(n2):
                if (row >> column2) & 1:
                    mask |= 1 << (column1 * n2 + column2)
            for row1, row1_mask in enumerate(a):
                if (row1_mask >> column1) & 1:
                    mask |= 1 << (first_block + row1 * m2 + row2)
            hz.append(mask)

    return make_css_candidate(
        hx,
        hz,
        n_qubits=n_qubits,
        family=family,
        description=description or "CSS hypergraph product of two binary parity-check matrices",
        metadata={
            "construction": "H_X=[H1 tensor I | I tensor H2^T]; H_Z=[I tensor H2 | H1^T tensor I]",
            "input_dimensions": {"h1": [m1, n1], "h2": [m2, n2]},
            "coordinate_order": "A[i,j]=i*n2+j; B[a,b]=n1*n2+a*m2+b",
        },
    )


def propose_css_candidates(max_qubits: int = 24) -> list[dict]:
    """Enumerate a small, explicit construction library (not all CSS codes)."""
    max_qubits = _validate_n(max_qubits)
    proposed: list[dict] = []
    seen: set[str] = set()

    def add(candidate: dict) -> None:
        if candidate["n_qubits"] <= max_qubits and candidate["candidate_id"] not in seen:
            seen.add(candidate["candidate_id"])
            proposed.append(candidate)

    add(steane_7_1_3())

    # Product codes formed from one-row repetition parity checks.
    for length1 in (2, 3):
        for length2 in (2, 3):
            h1 = ((1 << length1) - 1,)
            h2 = ((1 << length2) - 1,)
            add(build_hypergraph_product(
                h1, length1, h2, length2,
                family="CSS repetition hypergraph product",
                description=f"Hypergraph product of one-row repetition checks ({length1},{length2})",
            ))

    # Small cycle-based quantum LDPC candidates, including the 3x3 toric-code
    # instance. These are construction hypotheses, not a claim of novelty.
    for length1, length2 in ((3, 3), (3, 4), (4, 3), (4, 4)):
        add(build_hypergraph_product(
            cycle_incidence_matrix(length1), length1,
            cycle_incidence_matrix(length2), length2,
            family="CSS cycle hypergraph product",
            description=f"Hypergraph product of cycle incidence matrices ({length1},{length2})",
        ))

    return proposed


def _find_minimum_logical_weight(
    commuting_checks: Sequence[int],
    stabilizers: Sequence[int],
    n_qubits: int,
    *,
    max_states: int,
    deadline: float,
) -> dict:
    stabilizer_rref, stabilizer_pivots = _rref(stabilizers, n_qubits)
    examined = 0
    for weight in range(1, n_qubits + 1):
        for positions in combinations(range(n_qubits), weight):
            if examined >= max_states:
                return {
                    "status": "UNRESOLVED",
                    "distance": None,
                    "witness": None,
                    "states_examined": examined,
                    "reason": "exact-distance state budget exhausted before finding a logical operator",
                }
            if time.monotonic() >= deadline:
                return {
                    "status": "UNRESOLVED",
                    "distance": None,
                    "witness": None,
                    "states_examined": examined,
                    "reason": "exact-distance wall-clock budget exhausted",
                }
            examined += 1
            mask = sum(1 << position for position in positions)
            if any((mask & row).bit_count() & 1 for row in commuting_checks):
                continue
            if _reduce_mod_rowspace(mask, stabilizer_rref, stabilizer_pivots) == 0:
                continue
            return {
                "status": "EXACT",
                "distance": weight,
                "witness": mask,
                "states_examined": examined,
                "reason": "all lower weights were exhaustively excluded",
            }
    return {
        "status": "EXACT",
        "distance": None,
        "witness": None,
        "states_examined": examined,
        "reason": "no nontrivial logical operator exists in the declared zero-logical-qubit code",
    }


def verify_css_code(
    hx: Iterable[int],
    hz: Iterable[int],
    *,
    n_qubits: int,
    max_states: int = 1_000_000,
    time_limit_seconds: float = 10.0,
) -> dict:
    """Independently referee CSS commutation, k, and exact bounded distance.

    Exact distance is searched in increasing Hamming weight. A distance is
    reported only after every lower-weight vector has been checked. Budget
    exhaustion is UNRESOLVED, never a guessed lower bound or passing result.
    """
    n = _validate_n(n_qubits)
    x_rows = _validate_rows(hx, n, "hx")
    z_rows = _validate_rows(hz, n, "hz")
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be a finite positive number")

    violation = _first_noncommuting_pair(x_rows, z_rows)
    if violation is not None:
        return {
            "schema_version": SCHEMA_VERSION,
            "validator": VALIDATOR_VERSION,
            "status": "INVALID",
            "reason": "CSS commutation failed: H_X H_Z^T is nonzero over GF(2)",
            "commutation": {"passed": False, "first_violating_rows": list(violation)},
            "code": {"n": n, "k": None, "d": None},
        }

    rank_x = len(_rref(x_rows, n)[0])
    rank_z = len(_rref(z_rows, n)[0])
    k = n - rank_x - rank_z
    if k < 0:
        return {
            "schema_version": SCHEMA_VERSION,
            "validator": VALIDATOR_VERSION,
            "status": "INVALID",
            "reason": "stabilizer rank exceeds the n-qubit CSS limit",
            "commutation": {"passed": True},
            "checks": {"rank_hx": rank_x, "rank_hz": rank_z},
            "code": {"n": n, "k": k, "d": None},
        }

    result = {
        "schema_version": SCHEMA_VERSION,
        "validator": VALIDATOR_VERSION,
        "status": "VALID",
        "commutation": {"passed": True, "equation": "H_X H_Z^T = 0 over GF(2)"},
        "checks": {
            "rank_hx": rank_x,
            "rank_hz": rank_z,
            "num_x_check_rows": len(x_rows),
            "num_z_check_rows": len(z_rows),
            "dependent_check_rows_removed_by_rank": (
                len(x_rows) - rank_x + len(z_rows) - rank_z
            ),
        },
        "code": {"n": n, "k": k, "d": None, "parameters": f"[[{n},{k},?]]"},
        "distance": {"status": "NOT_APPLICABLE" if k == 0 else "PENDING"},
        "evidence": {
            "candidate_digest": _candidate_digest(n, x_rows, z_rows),
            "field": "GF(2)",
            "distance_method": "increasing-weight exhaustive search modulo CSS stabilizer row spaces",
            "max_states_per_logical_type": max_states,
            "time_limit_seconds": time_limit_seconds,
        },
    }
    if k == 0:
        result["code"]["parameters"] = f"[[{n},0,not-applicable]]"
        result["distance"]["reason"] = "there are no encoded logical qubits"
        return result

    deadline = time.monotonic() + time_limit_seconds
    x_distance = _find_minimum_logical_weight(
        z_rows, x_rows, n, max_states=max_states, deadline=deadline
    )
    z_distance = _find_minimum_logical_weight(
        x_rows, z_rows, n, max_states=max_states, deadline=deadline
    )
    result["distance"] = {
        "status": "EXACT" if x_distance["status"] == z_distance["status"] == "EXACT" else "UNRESOLVED",
        "x": x_distance,
        "z": z_distance,
    }
    if result["distance"]["status"] != "EXACT":
        result["status"] = "UNRESOLVED"
        result["reason"] = "the exact distance referee exhausted its state or time budget"
        return result
    if x_distance["distance"] is None or z_distance["distance"] is None:
        result["status"] = "INVALID"
        result["reason"] = "nonzero logical dimension but no nontrivial logical operator was found"
        return result

    distance = min(x_distance["distance"], z_distance["distance"])
    result["code"]["d"] = distance
    result["code"]["parameters"] = f"[[{n},{k},{distance}]]"
    result["distance"]["overall"] = distance
    result["status"] = "VALID"
    return result


def _exact_ml_failure_probability(
    checks: Sequence[int],
    stabilizers: Sequence[int],
    n_qubits: int,
    p: float,
    *,
    max_states: int,
    deadline: float,
) -> dict:
    total_states = 1 << n_qubits
    if total_states > max_states:
        return {
            "status": "UNRESOLVED",
            "logical_failure_probability": None,
            "states_examined": 0,
            "required_states": total_states,
            "reason": "exact ML decoder state budget is smaller than 2**n",
        }

    stabilizer_rref, stabilizer_pivots = _rref(stabilizers, n_qubits)
    weight_probabilities = [
        (p ** weight) * ((1.0 - p) ** (n_qubits - weight))
        for weight in range(n_qubits + 1)
    ]
    class_masses: dict[tuple[int, int], float] = {}
    for error in range(total_states):
        if (error & 1023) == 0 and time.monotonic() >= deadline:
            return {
                "status": "UNRESOLVED",
                "logical_failure_probability": None,
                "states_examined": error,
                "required_states": total_states,
                "reason": "exact ML decoder wall-clock budget exhausted",
            }
        syndrome = _syndrome_mask(error, checks)
        logical_coset = _reduce_mod_rowspace(error, stabilizer_rref, stabilizer_pivots)
        key = (syndrome, logical_coset)
        weight = error.bit_count()
        class_masses[key] = class_masses.get(key, 0.0) + weight_probabilities[weight]

    syndrome_totals: dict[int, float] = {}
    syndrome_best: dict[int, float] = {}
    for (syndrome, _logical_coset), mass in class_masses.items():
        syndrome_totals[syndrome] = syndrome_totals.get(syndrome, 0.0) + mass
        syndrome_best[syndrome] = max(syndrome_best.get(syndrome, 0.0), mass)
    failure = sum(
        max(0.0, syndrome_totals[syndrome] - syndrome_best[syndrome])
        for syndrome in syndrome_totals
    )
    return {
        "status": "EXACT",
        "logical_failure_probability": min(1.0, max(0.0, failure)),
        "states_examined": total_states,
        "required_states": total_states,
        "decoder": "exact maximum-likelihood over stabilizer-equivalence classes",
        "assumption": "iid data-qubit bit-flip channel with perfect syndrome measurement",
    }


def evaluate_css_iid_noise(
    hx: Iterable[int],
    hz: Iterable[int],
    *,
    n_qubits: int,
    p_x: float,
    p_z: float,
    max_states: int = 1 << 18,
    time_limit_seconds: float = 10.0,
) -> dict:
    """Evaluate exact CSS ML decoding for independent X/Z data-error channels.

    This is a phenomenological data-error model with perfect syndrome
    extraction. It is not circuit-level noise, a threshold estimate, or a
    benchmark against practical decoders.
    """
    n = _validate_n(n_qubits)
    x_rows = _validate_rows(hx, n, "hx")
    z_rows = _validate_rows(hz, n, "hz")
    if _first_noncommuting_pair(x_rows, z_rows) is not None:
        raise ValueError("CSS commutation failed")
    for label, probability in (("p_x", p_x), ("p_z", p_z)):
        if not isinstance(probability, (int, float)) or not 0.0 <= probability <= 0.5:
            raise ValueError(f"{label} must be a number in [0, 0.5]")
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be a finite positive number")

    rank_x = len(_rref(x_rows, n)[0])
    rank_z = len(_rref(z_rows, n)[0])
    k = n - rank_x - rank_z
    if k < 0:
        raise ValueError("CSS stabilizer rank exceeds n")

    deadline = time.monotonic() + time_limit_seconds
    x_result = _exact_ml_failure_probability(
        z_rows, x_rows, n, float(p_x),
        max_states=max_states, deadline=deadline,
    )
    if x_result["status"] != "EXACT":
        return {
            "status": "UNRESOLVED",
            "code": {"n": n, "k": k},
            "x_error_channel": x_result,
            "z_error_channel": None,
            "logical_failure_probability": None,
        }
    z_result = _exact_ml_failure_probability(
        x_rows, z_rows, n, float(p_z),
        max_states=max_states, deadline=deadline,
    )
    if z_result["status"] != "EXACT":
        return {
            "status": "UNRESOLVED",
            "code": {"n": n, "k": k},
            "x_error_channel": x_result,
            "z_error_channel": z_result,
            "logical_failure_probability": None,
        }
    px_fail = x_result["logical_failure_probability"]
    pz_fail = z_result["logical_failure_probability"]
    return {
        "status": "EXACT",
        "code": {"n": n, "k": k},
        "noise_model": {
            "type": "independent phenomenological CSS data errors",
            "p_x": float(p_x),
            "p_z": float(p_z),
            "perfect_syndrome_measurement": True,
            "correlated_y_errors": False,
        },
        "x_error_channel": x_result,
        "z_error_channel": z_result,
        "logical_failure_probability": 1.0 - (1.0 - px_fail) * (1.0 - pz_fail),
        "interpretation": "probability of at least one logical X- or Z-channel decoding failure",
    }


def _parse_pauli_string(pauli: str, n_qubits: int) -> tuple[int, int]:
    if not isinstance(pauli, str) or len(pauli) != n_qubits:
        raise ValueError(f"each Pauli generator must be a string of length {n_qubits}")
    x_mask = 0
    z_mask = 0
    for qubit, symbol in enumerate(pauli.upper()):
        bit = 1 << qubit
        if symbol == "X":
            x_mask |= bit
        elif symbol == "Z":
            z_mask |= bit
        elif symbol == "Y":
            x_mask |= bit
            z_mask |= bit
        elif symbol != "I":
            raise ValueError("Pauli strings may contain only I, X, Y, and Z")
    return x_mask, z_mask


def _pauli_masks_to_string(x_mask: int, z_mask: int, n_qubits: int) -> str:
    symbols = []
    for qubit in range(n_qubits):
        x_bit = (x_mask >> qubit) & 1
        z_bit = (z_mask >> qubit) & 1
        symbols.append("Y" if x_bit and z_bit else "X" if x_bit else "Z" if z_bit else "I")
    return "".join(symbols)


def _symplectic_product(left: tuple[int, int], right: tuple[int, int]) -> int:
    lx, lz = left
    rx, rz = right
    return ((lx & rz).bit_count() + (lz & rx).bit_count()) & 1


def _stabilizer_vector(row: tuple[int, int], n_qubits: int) -> int:
    x_mask, z_mask = row
    return x_mask | (z_mask << n_qubits)


def _multiply_pauli_operators(
    left: tuple[int, int, int],
    right: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Multiply Pauli operators in i**phase * P(x,z) representation."""
    lx, lz, lp = left
    rx, rz, rp = right
    x_mask = lx ^ rx
    z_mask = lz ^ rz
    phase = (
        lp + rp
        + 2 * (lz & rx).bit_count()
        + (lx & lz).bit_count()
        + (rx & rz).bit_count()
        - (x_mask & z_mask).bit_count()
    ) % 4
    return x_mask, z_mask, phase


def _phase_aware_stabilizer_basis(
    parsed: Sequence[tuple[int, int]], n_qubits: int
) -> tuple[dict[int, tuple[int, int, int]], int | None]:
    """Build canonical symplectic RREF rows with their exact Pauli phases.

    The returned conflict index is non-null if dependent +1 generators imply
    -I. This check is needed because binary symplectic rank alone loses signs.
    """
    basis: dict[int, tuple[int, int, int]] = {}
    dependent = 0
    for generator_index, (x_mask, z_mask) in enumerate(parsed):
        current = (x_mask, z_mask, 0)
        for pivot in sorted(basis):
            vector = _stabilizer_vector((current[0], current[1]), n_qubits)
            if (vector >> pivot) & 1:
                current = _multiply_pauli_operators(current, basis[pivot])
        vector = _stabilizer_vector((current[0], current[1]), n_qubits)
        if vector == 0:
            dependent += 1
            if current[2] == 2:
                return basis, generator_index
            if current[2] != 0:
                return basis, generator_index
            continue
        pivot = (vector & -vector).bit_length() - 1
        basis[pivot] = current

    # Convert the echelon basis to unique reduced row-echelon form while
    # applying the identical row operations to the signed Pauli operators.
    for pivot in sorted(basis, reverse=True):
        pivot_operator = basis[pivot]
        for other_pivot in sorted(basis):
            if other_pivot >= pivot:
                continue
            other = basis[other_pivot]
            other_vector = _stabilizer_vector((other[0], other[1]), n_qubits)
            if (other_vector >> pivot) & 1:
                basis[other_pivot] = _multiply_pauli_operators(other, pivot_operator)
    return basis, None


def _stabilizer_digest(generators: Sequence[str], n_qubits: int) -> str:
    parsed = [_parse_pauli_string(row, n_qubits) for row in generators]
    basis, conflict = _phase_aware_stabilizer_basis(parsed, n_qubits)
    if conflict is not None:
        # Keep construction deterministic; the referee will reject this set.
        canonical = {"inconsistent_generator_index": conflict}
    else:
        canonical = [
            {
                "vector": _stabilizer_vector((operator[0], operator[1]), n_qubits),
                "phase_mod4": operator[2],
            }
            for _pivot, operator in sorted(basis.items())
        ]
    payload = {
        "n_qubits": n_qubits,
        "canonical_signed_stabilizer_basis": canonical,
        "pauli_convention": "i**phase * P(x,z), with x bits low and z bits high",
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def make_stabilizer_candidate(
    generators: Iterable[str],
    *,
    n_qubits: int,
    family: str = "user-supplied stabilizer code",
    description: str = "",
    metadata: dict | None = None,
) -> dict:
    """Create a general stabilizer candidate from I/X/Y/Z generator strings."""
    n = _validate_n(n_qubits)
    rows = [str(row).upper() for row in generators]
    for index, row in enumerate(rows):
        if len(row) != n:
            raise ValueError(f"generator[{index}] must have length {n_qubits}")
        if any(symbol not in "IXYZ" for symbol in row):
            raise ValueError(f"generator[{index}] contains a non-Pauli symbol")
    return {
        "schema_version": SCHEMA_VERSION,
        "candidate_id": _stabilizer_digest(rows, n),
        "code_type": "stabilizer",
        "family": str(family),
        "description": str(description),
        "n_qubits": n,
        "generators": rows,
        "metadata": dict(metadata or {}),
    }


def five_qubit_perfect_code() -> dict:
    """Return the standard cyclic five-qubit perfect [[5,1,3]] code."""
    return make_stabilizer_candidate(
        ["XZZXI", "IXZZX", "XIXZZ", "ZXIXZ"],
        n_qubits=5,
        family="five-qubit perfect stabilizer code",
        description="Cyclic non-CSS perfect [[5,1,3]] stabilizer construction",
        metadata={"reference_parameters": {"n": 5, "k": 1, "d": 3}},
    )


def css_as_stabilizer_candidate(candidate: dict) -> dict:
    """Represent a CSS candidate as a general Pauli stabilizer generator list."""
    n = _validate_n(candidate.get("n_qubits"))
    hx = _validate_rows(candidate.get("hx", ()), n, "hx")
    hz = _validate_rows(candidate.get("hz", ()), n, "hz")
    generators = []
    for row in hx:
        if row:
            generators.append(_pauli_masks_to_string(row, 0, n))
    for row in hz:
        if row:
            generators.append(_pauli_masks_to_string(0, row, n))
    return make_stabilizer_candidate(
        generators,
        n_qubits=n,
        family=f"stabilizer representation of {candidate.get('family', 'CSS code')}",
        description="CSS check matrices represented as general Pauli stabilizer generators",
        metadata={"source_css_candidate_id": candidate.get("candidate_id")},
    )


def propose_stabilizer_candidates(max_qubits: int = 10) -> list[dict]:
    """Return a small general-stabilizer proposal library.

    The library includes a non-CSS five-qubit code and general-Pauli
    representations of small CSS candidates. It is intentionally finite.
    """
    max_qubits = _validate_n(max_qubits)
    proposed = []
    seen = set()

    def add(candidate):
        if candidate["n_qubits"] <= max_qubits and candidate["candidate_id"] not in seen:
            seen.add(candidate["candidate_id"])
            proposed.append(candidate)

    add(five_qubit_perfect_code())
    for css_candidate in propose_css_candidates(max_qubits=min(max_qubits, 10)):
        add(css_as_stabilizer_candidate(css_candidate))
    return proposed


def _minimum_stabilizer_logical_weight(
    generators: Sequence[tuple[int, int]],
    stabilizer_rref: Sequence[int],
    stabilizer_pivots: Sequence[int],
    n_qubits: int,
    *,
    max_states: int,
    deadline: float,
) -> dict:
    examined = 0
    for weight in range(1, n_qubits + 1):
        for positions in combinations(range(n_qubits), weight):
            for labels in product(("X", "Y", "Z"), repeat=weight):
                if examined >= max_states:
                    return {
                        "status": "UNRESOLVED",
                        "distance": None,
                        "witness": None,
                        "states_examined": examined,
                        "reason": "exact stabilizer-distance state budget exhausted",
                    }
                if (examined & 1023) == 0 and time.monotonic() >= deadline:
                    return {
                        "status": "UNRESOLVED",
                        "distance": None,
                        "witness": None,
                        "states_examined": examined,
                        "reason": "exact stabilizer-distance wall-clock budget exhausted",
                    }
                examined += 1
                x_mask = z_mask = 0
                for qubit, label in zip(positions, labels):
                    bit = 1 << qubit
                    if label in ("X", "Y"):
                        x_mask |= bit
                    if label in ("Z", "Y"):
                        z_mask |= bit
                error = (x_mask, z_mask)
                if any(_symplectic_product(error, generator) for generator in generators):
                    continue
                vector = _stabilizer_vector(error, n_qubits)
                if _reduce_mod_rowspace(vector, stabilizer_rref, stabilizer_pivots) == 0:
                    continue
                return {
                    "status": "EXACT",
                    "distance": weight,
                    "witness": {
                        "pauli": _pauli_masks_to_string(x_mask, z_mask, n_qubits),
                        "x_mask": x_mask,
                        "z_mask": z_mask,
                    },
                    "states_examined": examined,
                    "reason": "all lower-weight Pauli errors were exhaustively excluded",
                }
    return {
        "status": "EXACT",
        "distance": None,
        "witness": None,
        "states_examined": examined,
        "reason": "no nontrivial logical Pauli exists for the declared zero-logical-qubit code",
    }


def verify_stabilizer_code(
    generators: Iterable[str],
    *,
    n_qubits: int,
    max_states: int = 1_000_000,
    time_limit_seconds: float = 10.0,
) -> dict:
    """Referee a general Pauli stabilizer code using binary symplectic algebra.

    Logical distance is found by enumerating every non-identity Pauli in
    increasing weight and excluding the stabilizer row space. Results are
    exact only if all lower-weight Paulis were checked.
    """
    n = _validate_n(n_qubits)
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be a finite positive number")

    rows = [str(row).upper() for row in generators]
    parsed = [_parse_pauli_string(row, n) for row in rows]
    if any((x_mask | z_mask) == 0 for x_mask, z_mask in parsed):
        return {
            "schema_version": SCHEMA_VERSION,
            "validator": VALIDATOR_VERSION,
            "status": "INVALID",
            "reason": "identity is not an admissible stabilizer generator",
            "commutation": {"passed": False},
            "code": {"n": n, "k": None, "d": None},
        }

    for left_index, left in enumerate(parsed):
        for right_index in range(left_index + 1, len(parsed)):
            if _symplectic_product(left, parsed[right_index]):
                return {
                    "schema_version": SCHEMA_VERSION,
                    "validator": VALIDATOR_VERSION,
                    "status": "INVALID",
                    "reason": "stabilizer generators do not mutually commute",
                    "commutation": {
                        "passed": False,
                        "first_violating_rows": [left_index, right_index],
                    },
                    "code": {"n": n, "k": None, "d": None},
                }

    phase_basis, phase_conflict = _phase_aware_stabilizer_basis(parsed, n)
    if phase_conflict is not None:
        return {
            "schema_version": SCHEMA_VERSION,
            "validator": VALIDATOR_VERSION,
            "status": "INVALID",
            "reason": "dependent +1 generators imply the forbidden -I stabilizer",
            "commutation": {"passed": True},
            "checks": {"first_phase_conflict_generator": phase_conflict},
            "code": {"n": n, "k": None, "d": None},
        }
    stabilizer_pivots = sorted(phase_basis)
    stabilizer_rref = [
        _stabilizer_vector((phase_basis[pivot][0], phase_basis[pivot][1]), n)
        for pivot in stabilizer_pivots
    ]
    stabilizer_rank = len(stabilizer_rref)
    k = n - stabilizer_rank
    if k < 0:
        return {
            "schema_version": SCHEMA_VERSION,
            "validator": VALIDATOR_VERSION,
            "status": "INVALID",
            "reason": "commuting stabilizer rank exceeds n",
            "commutation": {"passed": True},
            "checks": {"stabilizer_rank": stabilizer_rank},
            "code": {"n": n, "k": k, "d": None},
        }

    result = {
        "schema_version": SCHEMA_VERSION,
        "validator": VALIDATOR_VERSION,
        "status": "VALID",
        "code_type": "general stabilizer",
        "commutation": {
            "passed": True,
            "equation": "x_i dot z_j + z_i dot x_j = 0 over GF(2)",
        },
        "checks": {
            "num_generators": len(parsed),
            "stabilizer_rank": stabilizer_rank,
            "dependent_generators_removed_by_rank": len(parsed) - stabilizer_rank,
        },
        "code": {"n": n, "k": k, "d": None, "parameters": f"[[{n},{k},?]]"},
        "distance": {"status": "NOT_APPLICABLE" if k == 0 else "PENDING"},
        "evidence": {
            "candidate_digest": _stabilizer_digest(rows, n),
            "field": "GF(2) binary symplectic representation",
            "distance_method": "increasing-weight exhaustive Pauli enumeration modulo stabilizer row space",
            "max_states": max_states,
            "time_limit_seconds": time_limit_seconds,
        },
    }
    if k == 0:
        result["code"]["parameters"] = f"[[{n},0,not-applicable]]"
        result["distance"]["reason"] = "there are no encoded logical qubits"
        return result

    distance = _minimum_stabilizer_logical_weight(
        parsed,
        stabilizer_rref,
        stabilizer_pivots,
        n,
        max_states=max_states,
        deadline=time.monotonic() + time_limit_seconds,
    )
    result["distance"] = distance
    if distance["status"] != "EXACT":
        result["status"] = "UNRESOLVED"
        result["reason"] = distance["reason"]
        return result
    if distance["distance"] is None:
        result["status"] = "INVALID"
        result["reason"] = "nonzero logical dimension but no nontrivial logical Pauli was found"
        return result

    result["code"]["d"] = distance["distance"]
    result["code"]["parameters"] = f"[[{n},{k},{distance['distance']}]]"
    return result


def _exact_stabilizer_depolarizing_failure_probability(
    generators: Sequence[tuple[int, int]],
    stabilizer_rref: Sequence[int],
    stabilizer_pivots: Sequence[int],
    n_qubits: int,
    probability: float,
    *,
    max_states: int,
    deadline: float,
) -> dict:
    required = 4 ** n_qubits
    if required > max_states:
        return {
            "status": "UNRESOLVED",
            "logical_failure_probability": None,
            "states_examined": 0,
            "required_states": required,
            "reason": "exact depolarizing decoder budget is smaller than 4**n",
        }
    class_masses: dict[tuple[int, int], float] = {}
    identity_probability = 1.0 - probability
    pauli_probability = probability / 3.0
    for encoded_error in range(required):
        if (encoded_error & 1023) == 0 and time.monotonic() >= deadline:
            return {
                "status": "UNRESOLVED",
                "logical_failure_probability": None,
                "states_examined": encoded_error,
                "required_states": required,
                "reason": "exact depolarizing decoder wall-clock budget exhausted",
            }
        value = encoded_error
        x_mask = z_mask = weight = 0
        for qubit in range(n_qubits):
            digit = value & 3
            value >>= 2
            if digit:
                weight += 1
                bit = 1 << qubit
                if digit in (1, 2):
                    x_mask |= bit
                if digit in (2, 3):
                    z_mask |= bit
        error = (x_mask, z_mask)
        syndrome = 0
        for index, generator in enumerate(generators):
            if _symplectic_product(error, generator):
                syndrome |= 1 << index
        coset = _reduce_mod_rowspace(
            _stabilizer_vector(error, n_qubits),
            stabilizer_rref,
            stabilizer_pivots,
        )
        key = (syndrome, coset)
        mass = (identity_probability ** (n_qubits - weight)) * (pauli_probability ** weight)
        class_masses[key] = class_masses.get(key, 0.0) + mass

    syndrome_totals: dict[int, float] = {}
    syndrome_best: dict[int, float] = {}
    for (syndrome, _coset), mass in class_masses.items():
        syndrome_totals[syndrome] = syndrome_totals.get(syndrome, 0.0) + mass
        syndrome_best[syndrome] = max(syndrome_best.get(syndrome, 0.0), mass)
    failure = sum(
        max(0.0, syndrome_totals[syndrome] - syndrome_best[syndrome])
        for syndrome in syndrome_totals
    )
    return {
        "status": "EXACT",
        "logical_failure_probability": min(1.0, max(0.0, failure)),
        "states_examined": required,
        "required_states": required,
        "decoder": "exact maximum-likelihood over full Pauli stabilizer-equivalence classes",
        "assumption": "iid depolarizing data-qubit channel with perfect syndrome measurement",
    }


def evaluate_stabilizer_depolarizing_noise(
    generators: Iterable[str],
    *,
    n_qubits: int,
    p: float,
    max_states: int = 1 << 16,
    time_limit_seconds: float = 10.0,
) -> dict:
    """Exact ML decoding for iid depolarizing data errors and perfect syndrome.

    This finite-size evaluator enumerates 4**n Pauli errors. It is not a
    circuit-level noise model or a threshold estimator.
    """
    n = _validate_n(n_qubits)
    if not isinstance(p, (int, float)) or not 0.0 <= p <= 0.75:
        raise ValueError("p must be a number in [0, 0.75]")
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be a finite positive number")
    rows = [str(row).upper() for row in generators]
    parsed = [_parse_pauli_string(row, n) for row in rows]
    if any((x_mask | z_mask) == 0 for x_mask, z_mask in parsed):
        raise ValueError("identity is not an admissible stabilizer generator")
    for left_index, left in enumerate(parsed):
        for right in parsed[left_index + 1:]:
            if _symplectic_product(left, right):
                raise ValueError("stabilizer generators do not mutually commute")
    phase_basis, phase_conflict = _phase_aware_stabilizer_basis(parsed, n)
    if phase_conflict is not None:
        raise ValueError("dependent +1 generators imply the forbidden -I stabilizer")
    stabilizer_pivots = sorted(phase_basis)
    stabilizer_rref = [
        _stabilizer_vector((phase_basis[pivot][0], phase_basis[pivot][1]), n)
        for pivot in stabilizer_pivots
    ]
    rank = len(stabilizer_rref)
    k = n - rank
    if k < 0:
        raise ValueError("commuting stabilizer rank exceeds n")
    channel = _exact_stabilizer_depolarizing_failure_probability(
        parsed, stabilizer_rref, stabilizer_pivots, n, float(p),
        max_states=max_states,
        deadline=time.monotonic() + time_limit_seconds,
    )
    return {
        "status": channel["status"],
        "code": {"n": n, "k": k},
        "noise_model": {
            "type": "independent depolarizing data errors",
            "p_total_non_identity": float(p),
            "p_x": float(p) / 3.0,
            "p_y": float(p) / 3.0,
            "p_z": float(p) / 3.0,
            "perfect_syndrome_measurement": True,
        },
        "decoder_result": channel,
        "logical_failure_probability": channel["logical_failure_probability"],
    }


class QECXScientificAdapter:
    """Expose QEC-X through NNPS's shared evidence-first scientific runner.

    Problem keys:
      max_qubits: optional proposal-width override
      frozen_noise_cases: pre-registered model-based forward cases. Each case
        must contain code_type (CSS or STABILIZER), case_id, noise_model,
        baseline_code_n, baseline_code_k,
        baseline_logical_failure_probability, and baseline_reference. CSS
        cases add p_x/p_z and use noise_model="css_iid_xz"; general stabilizer
        cases add p and use noise_model="depolarizing".
    Independent replication is intentionally unresolved until a separate,
    independently implemented validator is integrated.
    """

    domain_id = "qec-x"
    uniqueness_supported = False

    def __init__(
        self,
        *,
        max_qubits: int = 18,
        max_distance_states: int = 1_000_000,
        candidate_time_limit_seconds: float = 5.0,
    ):
        self.max_qubits = _validate_n(max_qubits)
        if isinstance(max_distance_states, bool) or not isinstance(max_distance_states, int) or max_distance_states < 1:
            raise ValueError("max_distance_states must be a positive integer")
        if (not isinstance(candidate_time_limit_seconds, (int, float))
                or not math.isfinite(candidate_time_limit_seconds)
                or candidate_time_limit_seconds <= 0):
            raise ValueError("candidate_time_limit_seconds must be finite and positive")
        self.max_distance_states = max_distance_states
        self.candidate_time_limit_seconds = float(candidate_time_limit_seconds)
        self.last_search_summary = {
            "complete": False,
            "proposal_space": "bounded CSS and selected stabilizer reference constructions",
            "proposed": 0,
        }
        self._referee_cache: dict[str, dict] = {}

    def _limits(self, problem: Mapping, budget: ScientificBudget) -> tuple[int, int, float]:
        max_qubits = _validate_n(problem.get("max_qubits", self.max_qubits))
        max_states = problem.get("max_distance_states", self.max_distance_states)
        if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
            raise ValueError("problem.max_distance_states must be a positive integer")
        requested_time = problem.get(
            "candidate_time_limit_seconds", self.candidate_time_limit_seconds
        )
        if (not isinstance(requested_time, (int, float))
                or not math.isfinite(requested_time) or requested_time <= 0):
            raise ValueError("problem.candidate_time_limit_seconds must be finite and positive")
        time_limit = min(
            self.candidate_time_limit_seconds,
            float(requested_time),
            budget.time_limit_seconds,
        )
        if not math.isfinite(time_limit) or time_limit <= 0:
            raise ValueError("candidate time limit must be finite and positive")
        return max_qubits, max_states, time_limit

    def propose(self, problem, budget: ScientificBudget):
        problem = problem if isinstance(problem, Mapping) else {}
        max_qubits, max_states, _time_limit = self._limits(problem, budget)
        proposals = [
            {"code_type": "CSS", "candidate": candidate}
            for candidate in propose_css_candidates(max_qubits=max_qubits)
        ]
        proposals.extend(
            {"code_type": "STABILIZER", "candidate": candidate}
            for candidate in propose_stabilizer_candidates(max_qubits=min(max_qubits, 10))
        )
        emitted = 0
        self.last_search_summary = {
            "complete": False,
            "proposal_space_complete": False,
            "proposal_space": "bounded CSS and selected stabilizer reference constructions",
            "total_bounded_proposals": len(proposals),
            "proposed": 0,
            "candidate_limit": budget.max_candidates,
        }
        for item in proposals:
            if emitted >= budget.max_candidates:
                break
            candidate = item["candidate"]
            generator_count = (
                len(candidate["hx"]) + len(candidate["hz"])
                if item["code_type"] == "CSS"
                else len(candidate["generators"])
            )
            payload = {"code_type": item["code_type"], "candidate": candidate}
            yield ScientificCandidate(
                candidate_id=f"{item['code_type'].lower()}-{candidate['candidate_id']}",
                payload=payload,
                proposer="qec-x-bounded-construction-library",
                resource_usage={
                    "qubits": candidate["n_qubits"],
                    "stabilizer_generators": generator_count,
                },
                metadata={
                    "family": candidate.get("family", ""),
                    "code_type": item["code_type"],
                    "candidate_digest": candidate["candidate_id"],
                },
            )
            emitted += 1
            self.last_search_summary["proposed"] = emitted

    def _verify_candidate(self, payload: Mapping, *, max_states: int, time_limit: float) -> dict:
        code_type = payload["code_type"]
        candidate = payload["candidate"]
        if code_type == "CSS":
            return verify_css_code(
                candidate["hx"], candidate["hz"],
                n_qubits=candidate["n_qubits"],
                max_states=max_states,
                time_limit_seconds=time_limit,
            )
        if code_type == "STABILIZER":
            return verify_stabilizer_code(
                candidate["generators"],
                n_qubits=candidate["n_qubits"],
                max_states=max_states,
                time_limit_seconds=time_limit,
            )
        raise ValueError(f"unsupported QEC-X code type: {code_type}")

    def adjudicate(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        problem = problem if isinstance(problem, Mapping) else {}
        _max_qubits, max_states, time_limit = self._limits(problem, budget)
        result = self._verify_candidate(
            candidate.payload, max_states=max_states, time_limit=time_limit
        )
        self._referee_cache[candidate.candidate_id] = result
        verdict = result["status"]
        if verdict not in {"VALID", "INVALID", "UNRESOLVED"}:
            verdict = "UNRESOLVED"
        return Adjudication(
            verdict,
            result.get("validator", VALIDATOR_VERSION),
            result.get("reason", "independent binary stabilizer referee completed"),
            {
                "code": result.get("code"),
                "checks": result.get("checks"),
                "commutation": result.get("commutation"),
                "distance": result.get("distance"),
                "candidate_digest": candidate.payload["candidate"]["candidate_id"],
            },
        )

    def stability(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        problem = problem if isinstance(problem, Mapping) else {}
        _max_qubits, max_states, time_limit = self._limits(problem, budget)
        payload = candidate.payload
        record = payload["candidate"]
        if payload["code_type"] == "CSS":
            transformed = {
                "code_type": "CSS",
                "candidate": {
                    **record,
                    "hx": list(reversed(record["hx"])),
                    "hz": list(reversed(record["hz"])),
                },
            }
        else:
            generators = list(reversed(record["generators"]))
            if generators:
                generators.append(generators[0])
            transformed = {
                "code_type": "STABILIZER",
                "candidate": {**record, "generators": generators},
            }
        original_result = self._referee_cache.get(candidate.candidate_id)
        transformed_result = self._verify_candidate(
            transformed, max_states=max_states, time_limit=time_limit
        )
        if original_result is None or original_result.get("status") != "VALID":
            return StageEvidence(
                "stability", "unresolved", "equivalent-generator-presentation",
                "initial mathematical adjudication is unavailable or unresolved",
            )
        if transformed_result.get("status") != "VALID":
            return StageEvidence(
                "stability", "failed" if transformed_result.get("status") == "INVALID" else "unresolved",
                "equivalent-generator-presentation",
                "equivalent generator presentation did not reproduce a valid code",
                {"transformed_referee": transformed_result},
            )
        original_code = original_result.get("code", {})
        transformed_code = transformed_result.get("code", {})
        same_parameters = (
            original_code.get("n"),
            original_code.get("k"),
            original_code.get("d"),
        ) == (
            transformed_code.get("n"),
            transformed_code.get("k"),
            transformed_code.get("d"),
        )
        if not same_parameters:
            return StageEvidence(
                "stability", "failed", "equivalent-generator-presentation",
                "code parameters changed under an equivalent check presentation",
                {"original_code": original_code, "transformed_code": transformed_code},
            )
        return StageEvidence(
            "stability", "passed", "equivalent-generator-presentation",
            "independent referee reproduced the code parameters after check reordering and redundant-row insertion",
            {
                "code_parameters": original_code.get("parameters"),
                "scope": "algebraic presentation invariance only; not physical-noise stability",
            },
        )

    def forward_test(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        problem = problem if isinstance(problem, Mapping) else {}
        all_cases = problem.get("frozen_noise_cases")
        if not isinstance(all_cases, list) or not all_cases:
            return StageEvidence(
                "forward_test", "unresolved", "frozen-model-noise-evaluation",
                "no pre-registered frozen_noise_cases with same-size baseline evidence were supplied",
            )
        code_type = candidate.payload["code_type"]
        cases = [
            case for case in all_cases
            if isinstance(case, Mapping) and case.get("code_type") == code_type
        ]
        if not cases:
            return StageEvidence(
                "forward_test", "unresolved", "frozen-model-noise-evaluation",
                f"no frozen forward cases were supplied for code_type={code_type}",
            )
        candidate_record = candidate.payload["candidate"]
        referee = self._referee_cache.get(candidate.candidate_id, {})
        code = referee.get("code") or {}
        outcomes = []
        for index, case in enumerate(cases):
            if not isinstance(case, Mapping):
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {index} is not a mapping",
                )
            required = (
                "code_type", "case_id", "noise_model", "baseline_code_n", "baseline_code_k",
                "baseline_logical_failure_probability", "baseline_reference",
            )
            if any(key not in case for key in required):
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {index} lacks required frozen baseline fields",
                )
            if not str(case["case_id"]).strip() or not str(case["baseline_reference"]).strip():
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {index} needs a non-empty case_id and baseline_reference",
                )
            baseline = case["baseline_logical_failure_probability"]
            if (not isinstance(baseline, (int, float)) or not math.isfinite(baseline)
                    or not 0.0 <= baseline <= 1.0):
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {case['case_id']} has an invalid baseline probability",
                )
            if (case["baseline_code_n"], case["baseline_code_k"]) != (
                code.get("n"), code.get("k")
            ):
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {case['case_id']} baseline does not match candidate n and k",
                )
            max_states = case.get("max_states", self.max_distance_states)
            if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {case['case_id']} has an invalid max_states budget",
                )
            requested_time = case.get("time_limit_seconds", self.candidate_time_limit_seconds)
            if (not isinstance(requested_time, (int, float))
                    or not math.isfinite(requested_time) or requested_time <= 0):
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {case['case_id']} has an invalid time limit",
                )
            time_limit = min(float(requested_time), budget.time_limit_seconds)
            if candidate.payload["code_type"] == "CSS":
                if case["noise_model"] != "css_iid_xz":
                    return StageEvidence(
                        "forward_test", "unresolved", "frozen-model-noise-evaluation",
                        "CSS candidate requires a css_iid_xz frozen noise case",
                    )
                if "p_x" not in case or "p_z" not in case:
                    return StageEvidence(
                        "forward_test", "unresolved", "frozen-model-noise-evaluation",
                        f"CSS noise case {case['case_id']} must provide p_x and p_z",
                    )
                result = evaluate_css_iid_noise(
                    candidate_record["hx"], candidate_record["hz"],
                    n_qubits=candidate_record["n_qubits"],
                    p_x=case["p_x"], p_z=case["p_z"],
                    max_states=max_states, time_limit_seconds=time_limit,
                )
            else:
                if case["noise_model"] != "depolarizing":
                    return StageEvidence(
                        "forward_test", "unresolved", "frozen-model-noise-evaluation",
                        "general stabilizer candidate requires a depolarizing frozen noise case",
                    )
                if "p" not in case:
                    return StageEvidence(
                        "forward_test", "unresolved", "frozen-model-noise-evaluation",
                        f"stabilizer noise case {case['case_id']} must provide p",
                    )
                result = evaluate_stabilizer_depolarizing_noise(
                    candidate_record["generators"],
                    n_qubits=candidate_record["n_qubits"],
                    p=case["p"],
                    max_states=max_states,
                    time_limit_seconds=time_limit,
                )
            if result["status"] != "EXACT":
                return StageEvidence(
                    "forward_test", "unresolved", "frozen-model-noise-evaluation",
                    f"noise case {case['case_id']} could not be evaluated exactly",
                    {"case": case["case_id"], "result": result},
                )
            value = result["logical_failure_probability"]
            improved = value < float(baseline)
            outcomes.append({
                "case_id": str(case["case_id"]),
                "noise_model": case["noise_model"],
                "candidate_logical_failure_probability": value,
                "baseline_logical_failure_probability": float(baseline),
                "baseline_reference": str(case["baseline_reference"]),
                "improved": improved,
            })
            if not improved:
                return StageEvidence(
                    "forward_test", "failed", "frozen-model-noise-evaluation",
                    f"candidate did not outperform the matched baseline in case {case['case_id']}",
                    {"outcomes": outcomes},
                )
        return StageEvidence(
            "forward_test", "passed", "frozen-model-noise-evaluation",
            "candidate outperformed the supplied matched baselines on every pre-registered model-based forward case",
            {
                "outcomes": outcomes,
                "scope": "simulated data-error models only; not hardware or circuit-level validation",
            },
        )

    def replicate(self, problem, candidate: ScientificCandidate, budget: ScientificBudget):
        return StageEvidence(
            "replication", "unresolved", "independent-qec-implementation",
            "independent replication is not implemented; QEC-X will not self-certify its own result",
            {
                "candidate_id": candidate.candidate_id,
                "required": "separate implementation, independent decoder/noise pipeline, frozen evidence receipt",
            },
        )



def run_qec_discovery(
    *,
    max_qubits: int = 18,
    max_distance_states: int = 1_000_000,
    time_limit_seconds: float = 20.0,
) -> dict:
    """Run bounded CSS and general-stabilizer proposal/referee pipelines.

    The returned top-level verdict deliberately remains INSUFFICIENT_EVIDENCE:
    this finite construction library is not the space of all quantum codes,
    and no frozen hardware-noise forward test or independent replication is
    part of this initial adapter.
    """
    max_qubits = _validate_n(max_qubits)
    if isinstance(max_distance_states, bool) or not isinstance(max_distance_states, int) or max_distance_states < 1:
        raise ValueError("max_distance_states must be a positive integer")
    if not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be a finite positive number")
    proposed = [
        {"code_type": "CSS", "candidate": candidate}
        for candidate in propose_css_candidates(max_qubits=max_qubits)
    ]
    proposed.extend(
        {"code_type": "STABILIZER", "candidate": candidate}
        for candidate in propose_stabilizer_candidates(max_qubits=min(max_qubits, 10))
    )
    started = time.monotonic()
    candidates = []
    valid_count = 0
    unresolved_count = 0
    invalid_count = 0
    for item in proposed:
        proposal = item["candidate"]
        remaining = max(0.001, time_limit_seconds - (time.monotonic() - started))
        if item["code_type"] == "CSS":
            verdict = verify_css_code(
                proposal["hx"],
                proposal["hz"],
                n_qubits=proposal["n_qubits"],
                max_states=max_distance_states,
                time_limit_seconds=remaining,
            )
        else:
            verdict = verify_stabilizer_code(
                proposal["generators"],
                n_qubits=proposal["n_qubits"],
                max_states=max_distance_states,
                time_limit_seconds=remaining,
            )
        record = {
            "code_type": item["code_type"],
            "candidate": proposal,
            "mathematical_referee": verdict,
            "promotion_status": "NOT_PROMOTED",
            "promotion_reason": "no frozen hardware-noise forward test or independent replication",
        }
        candidates.append(record)
        if verdict["status"] == "VALID":
            valid_count += 1
        elif verdict["status"] == "UNRESOLVED":
            unresolved_count += 1
        else:
            invalid_count += 1
        if time.monotonic() - started >= time_limit_seconds:
            unresolved_count += max(0, len(proposed) - len(candidates))
            break

    return {
        "schema_version": SCHEMA_VERSION,
        "engine": "QEC-X bounded CSS and stabilizer construction search",
        "verdict": "INSUFFICIENT_EVIDENCE",
        "status": "INSUFFICIENT_EVIDENCE",
        "unique_support": False,
        "search": {
            "max_qubits": max_qubits,
            "proposed": len(proposed),
            "evaluated": len(candidates),
            "valid": valid_count,
            "invalid": invalid_count,
            "unresolved": unresolved_count,
            "proposal_space_complete": False,
            "proposal_space": "bounded Steane and hypergraph-product CSS families, plus a five-qubit non-CSS stabilizer code and small CSS-to-stabilizer representations",
            "elapsed_seconds": time.monotonic() - started,
        },
        "candidates": candidates,
        "blockers": [
            "The enumerated construction library is bounded; it does not cover all CSS or stabilizer codes, subsystem codes, or general quantum-LDPC families.",
            "The exact noise evaluators cover iid CSS X/Z or depolarizing data errors with perfect syndrome measurements only.",
            "Circuit-level faults, measurement errors, leakage, coherent/correlated noise, and hardware connectivity are not modelled.",
            "No practical-decoder comparison, frozen hardware-noise forward test, threshold confidence interval, or independent replication is present.",
            "Novelty against the literature is not adjudicated by this implementation.",
        ],
    }
