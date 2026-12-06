"""QEC-X: evidence-first bounded discovery for CSS quantum error-correcting codes.

This module is deliberately separate from QPhase-N reversible-circuit synthesis.
It proposes a small, declared family of CSS constructions, independently checks
their binary stabilizer algebra and (when budgets permit) exact code distance,
and can evaluate an exact maximum-likelihood decoder for a narrowly stated
phenomenological noise model.

A VALID result means the stated mathematical checks passed. It does not mean a
code is novel, fault-tolerant on a real device, threshold-competitive, or
experimentally validated. Search-space incompleteness is always reported.
"""
from __future__ import annotations

from itertools import combinations
import hashlib
import json
import time
from typing import Iterable, Sequence


SCHEMA_VERSION = 1
VALIDATOR_VERSION = "qec-x-css-referee-0.1.0"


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
    if time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be positive")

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
    if time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be positive")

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


def run_qec_discovery(
    *,
    max_qubits: int = 18,
    max_distance_states: int = 1_000_000,
    time_limit_seconds: float = 20.0,
) -> dict:
    """Run the bounded CSS construction search and mathematical referee.

    The returned top-level verdict deliberately remains INSUFFICIENT_EVIDENCE:
    this finite construction library is not the space of all quantum codes,
    and no frozen hardware-noise forward test or independent replication is
    part of this initial adapter.
    """
    max_qubits = _validate_n(max_qubits)
    if isinstance(max_distance_states, bool) or not isinstance(max_distance_states, int) or max_distance_states < 1:
        raise ValueError("max_distance_states must be a positive integer")
    if time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be positive")
    proposed = propose_css_candidates(max_qubits=max_qubits)
    started = time.monotonic()
    candidates = []
    valid_count = 0
    unresolved_count = 0
    invalid_count = 0
    for proposal in proposed:
        remaining = max(0.001, time_limit_seconds - (time.monotonic() - started))
        verdict = verify_css_code(
            proposal["hx"],
            proposal["hz"],
            n_qubits=proposal["n_qubits"],
            max_states=max_distance_states,
            time_limit_seconds=remaining,
        )
        record = {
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
        "engine": "QEC-X bounded CSS construction search",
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
            "proposal_space": "Steane CSS, small repetition hypergraph products, and small cycle hypergraph products",
            "elapsed_seconds": time.monotonic() - started,
        },
        "candidates": candidates,
        "blockers": [
            "The enumerated construction library is bounded and does not cover all CSS, stabilizer, subsystem, or quantum-LDPC codes.",
            "The initial noise evaluator covers independent data-qubit X/Z errors with perfect syndrome measurements only.",
            "Circuit-level faults, measurement errors, leakage, coherent/correlated noise, and hardware connectivity are not modelled.",
            "No practical-decoder comparison, frozen hardware-noise forward test, threshold confidence interval, or independent replication is present.",
            "Novelty against the literature is not adjudicated by this implementation.",
        ],
    }
