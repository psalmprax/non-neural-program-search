"""Independent QEC discovery via finite binary inner-product universes.

Constructs Bravyi--Bacon--Shor (generalized Bacon--Shor) subsystem-code
candidates from two classical binary generator profiles; verifies gauge
algebra and dressed X/Z distances; computes exact ML code-capacity failure
for independent X/Z component noise and perfect syndrome measurements.

The BBS family is established prior art. Candidate-instance novelty remains
UNASSESSED pending canonical-equivalence checks and a literature review.
No circuit-level threshold, faulty-measurement tolerance, or hardware
advantage is claimed by this module.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any, Iterable, Sequence


def _rref(rows: Iterable[int], ncols: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    work = [int(x) for x in rows if int(x)]
    pivots: list[int] = []
    rank = 0
    for col in range(ncols - 1, -1, -1):
        pivot = next((i for i in range(rank, len(work)) if (work[i] >> col) & 1), None)
        if pivot is None:
            continue
        work[rank], work[pivot] = work[pivot], work[rank]
        row = work[rank]
        for i in range(len(work)):
            if i != rank and ((work[i] >> col) & 1):
                work[i] ^= row
        pivots.append(col)
        rank += 1
        if rank == len(work):
            break
    return tuple(work[:rank]), tuple(pivots)


def _nullspace(rows: Sequence[int], ncols: int) -> tuple[int, ...]:
    basis, pivots = _rref(rows, ncols)
    pivot_set = set(pivots)
    out: list[int] = []
    for free in range(ncols):
        if free in pivot_set:
            continue
        vector = 1 << free
        for row, pivot in zip(basis, pivots):
            if (row >> free) & 1:
                vector |= 1 << pivot
        out.append(vector)
    return tuple(out)


def _xor_combination(basis: Sequence[int], coefficients: int) -> int:
    value = 0
    for i, vector in enumerate(basis):
        if (coefficients >> i) & 1:
            value ^= vector
    return value


def _reduce(value: int, basis: Sequence[int]) -> int:
    value = int(value)
    for row in basis:
        pivot = row.bit_length() - 1
        if (value >> pivot) & 1:
            value ^= row
    return value


def _rank(rows: Iterable[int], ncols: int) -> int:
    return len(_rref(rows, ncols)[0])


def _parity(value: int) -> int:
    return value.bit_count() & 1


def _validate_profiles(u_patterns: Sequence[int], v_patterns: Sequence[int], k: int) -> None:
    if k < 1:
        raise ValueError("k must be positive")
    limit = 1 << k
    for name, patterns in (("u_patterns", u_patterns), ("v_patterns", v_patterns)):
        if not patterns:
            raise ValueError(f"{name} must not be empty")
        if any(not isinstance(p, int) or p <= 0 or p >= limit for p in patterns):
            raise ValueError(f"{name} entries must be nonzero {k}-bit integers")
        if _rank(patterns, k) != k:
            raise ValueError(f"{name} must span GF(2)^{k}")


def build_product_universe(u_patterns: Sequence[int], v_patterns: Sequence[int], k: int) -> tuple[tuple[int, ...], ...]:
    """Construct A_ij = <u_i, v_j> over GF(2); one physical qubit per 1."""
    _validate_profiles(u_patterns, v_patterns, k)
    return tuple(tuple(_parity(u & v) for v in v_patterns) for u in u_patterns)


def _matrix_positions(matrix: Sequence[Sequence[int]]) -> tuple[tuple[tuple[int, int], ...], dict[tuple[int, int], int], int, int]:
    if not matrix or not matrix[0]:
        raise ValueError("matrix must be non-empty")
    rows, cols = len(matrix), len(matrix[0])
    if any(len(row) != cols for row in matrix):
        raise ValueError("matrix must be rectangular")
    if any(int(value) not in (0, 1) for row in matrix for value in row):
        raise ValueError("matrix entries must be binary")
    if any(sum(int(x) for x in row) == 0 for row in matrix):
        raise ValueError("empty rows are not permitted")
    if any(sum(int(matrix[i][j]) for i in range(rows)) == 0 for j in range(cols)):
        raise ValueError("empty columns are not permitted")
    positions = tuple((i, j) for i in range(rows) for j in range(cols) if int(matrix[i][j]))
    return positions, {p: i for i, p in enumerate(positions)}, rows, cols


def _algebra(matrix: Sequence[Sequence[int]]) -> dict[str, Any]:
    positions, index, rows, cols = _matrix_positions(matrix)
    n = len(positions)
    gx: list[int] = []
    gz: list[int] = []
    for i in range(rows):
        cells = [index[(i, j)] for j in range(cols) if (i, j) in index]
        for a, b in zip(cells, cells[1:]):
            gx.append((1 << a) | (1 << b))
    for j in range(cols):
        cells = [index[(i, j)] for i in range(rows) if (i, j) in index]
        for a, b in zip(cells, cells[1:]):
            gz.append((1 << a) | (1 << b))

    gx_basis, _ = _rref(gx, n)
    gz_basis, _ = _rref(gz, n)
    # X centre: combinations of X gauge rows that commute with every Z gauge row.
    gram_x = [sum(_parity(x & z) << i for i, x in enumerate(gx_basis)) for z in gz_basis]
    sx_coeff = _nullspace(gram_x, len(gx_basis))
    sx = _rref((_xor_combination(gx_basis, c) for c in sx_coeff), n)[0]
    # Z centre: combinations of Z gauge rows that commute with every X gauge row.
    gram_z = [sum(_parity(x & z) << j for j, z in enumerate(gz_basis)) for x in gx_basis]
    sz_coeff = _nullspace(gram_z, len(gz_basis))
    sz = _rref((_xor_combination(gz_basis, c) for c in sz_coeff), n)[0]

    gauge_rank = len(gx_basis) + len(gz_basis)
    center_rank = len(sx) + len(sz)
    if (gauge_rank - center_rank) % 2:
        raise ArithmeticError("gauge-minus-center rank must be even")
    gauge_qubits = (gauge_rank - center_rank) // 2
    logical_qubits = n - gauge_qubits - center_rank
    return {
        "positions": positions, "index": index, "rows": rows, "cols": cols, "n": n,
        "gx_basis": gx_basis, "gz_basis": gz_basis, "sx": sx, "sz": sz,
        "gauge_rank": gauge_rank, "center_rank": center_rank,
        "gauge_qubits": gauge_qubits, "logical_qubits": logical_qubits,
    }


def _axis_distance(gauge_basis: Sequence[int], center_checks: Sequence[int], n: int,
                   max_weight: int, state_budget: int) -> dict[str, Any]:
    examined = 0
    for weight in range(1, max_weight + 1):
        for support in combinations(range(n), weight):
            examined += 1
            if examined > state_budget:
                return {"status": "UNRESOLVED_BUDGET", "distance": None,
                        "lower_bound": weight, "examined": examined, "witness": None}
            error = sum(1 << q for q in support)
            if _reduce(error, gauge_basis) == 0:
                continue
            if all(_parity(error & check) == 0 for check in center_checks):
                return {"status": "EXACT", "distance": weight,
                        "lower_bound": weight, "examined": examined, "witness": error}
    return {"status": "LOWER_BOUND", "distance": None,
            "lower_bound": max_weight + 1, "examined": examined, "witness": None}


def _classical_min_distance(patterns: Sequence[int], k: int) -> int:
    return min(sum(_parity(p & message) for p in patterns)
               for message in range(1, 1 << k))


def verify_product_code(matrix: Sequence[Sequence[int]], *, max_weight: int = 5,
                        state_budget: int = 2_000_000) -> dict[str, Any]:
    """Verify BBS gauge algebra and exact pure-X/pure-Z dressed distances.

    Exact distance is returned only when both axes have an exhibited logical
    operator and every lower weight has been exhausted. If the search bound is
    reached without an operator, a lower bound is reported instead.
    """
    alg = _algebra(matrix)
    n = alg["n"]
    a_rows = [sum(int(v) << j for j, v in enumerate(row)) for row in matrix]
    matrix_rank = _rank(a_rows, alg["cols"])
    if matrix_rank != alg["logical_qubits"]:
        raise ArithmeticError(
            f"BBS invariant failed: rank(A)={matrix_rank}, gauge-derived k={alg['logical_qubits']}"
        )
    dx = _axis_distance(alg["gx_basis"], alg["sz"], n, max_weight, state_budget)
    dz = _axis_distance(alg["gz_basis"], alg["sx"], n, max_weight, state_budget)
    exact = dx["status"] == "EXACT" and dz["status"] == "EXACT"

    row_checks = []
    for check in alg["sz"]:
        mask = 0
        for i in range(alg["rows"]):
            bits = [(check >> alg["index"][(i, j)]) & 1
                    for j in range(alg["cols"]) if (i, j) in alg["index"]]
            if bits and any(bits):
                if not all(bits):
                    raise ArithmeticError("Z-centre check is not uniform across a matrix row")
                mask |= 1 << i
        row_checks.append(mask)
    col_checks = []
    for check in alg["sx"]:
        mask = 0
        for j in range(alg["cols"]):
            bits = [(check >> alg["index"][(i, j)]) & 1
                    for i in range(alg["rows"]) if (i, j) in alg["index"]]
            if bits and any(bits):
                if not all(bits):
                    raise ArithmeticError("X-centre check is not uniform across a matrix column")
                mask |= 1 << j
        col_checks.append(mask)

    row_weight = [sum(int(matrix[i][j]) for j in range(alg["cols"])) for i in range(alg["rows"])]
    col_weight = [sum(int(matrix[i][j]) for i in range(alg["rows"])) for j in range(alg["cols"])]
    x_gauge_count = n - alg["rows"]
    z_gauge_count = n - alg["cols"]
    span = 0
    for i in range(alg["rows"]):
        cells = [j for j in range(alg["cols"]) if int(matrix[i][j])]
        span += sum(b - a for a, b in zip(cells, cells[1:]))
    for j in range(alg["cols"]):
        cells = [i for i in range(alg["rows"]) if int(matrix[i][j])]
        span += sum(b - a for a, b in zip(cells, cells[1:]))

    return {
        "status": "EXACT" if exact else "PARTIAL_OR_UNRESOLVED",
        "n_physical": n, "k_logical": matrix_rank,
        "d_x": dx["distance"], "d_z": dz["distance"],
        "d_x_lower_bound": dx["lower_bound"], "d_z_lower_bound": dz["lower_bound"],
        "distance": min(dx["distance"], dz["distance"]) if exact else None,
        "distance_status_x": dx["status"], "distance_status_z": dz["status"],
        "distance_witness_x": dx["witness"], "distance_witness_z": dz["witness"],
        "distance_states_examined_x": dx["examined"],
        "distance_states_examined_z": dz["examined"],
        "gauge_rank": alg["gauge_rank"], "center_rank": alg["center_rank"],
        "gauge_qubits": alg["gauge_qubits"],
        "x_gauge_check_count": x_gauge_count,
        "z_gauge_check_count": z_gauge_count,
        "weight_two_gauge_check_count": x_gauge_count + z_gauge_count,
        "row_weights": row_weight, "column_weights": col_weight,
        "nearest_neighbor_grid_span_proxy": span,
        "center_x_rank": len(alg["sx"]), "center_z_rank": len(alg["sz"]),
        "center_x_column_masks": col_checks, "center_z_row_masks": row_checks,
        "matrix": [list(map(int, row)) for row in matrix],
        "grid_shape": [alg["rows"], alg["cols"]],
        "novelty_status": "UNASSESSED",
        "scope": "abstract BBS subsystem code; code-capacity analysis only until circuit-level extraction is tested",
    }


def _syndrome_failure(parity_probabilities: Sequence[float], checks: Sequence[int]) -> float:
    """Exact ML failure from independent row/column parity bits and perfect syndrome."""
    totals: dict[int, float] = {}
    maxima: dict[int, float] = {}
    for pattern in range(1 << len(parity_probabilities)):
        probability = 1.0
        for i, q in enumerate(parity_probabilities):
            probability *= q if ((pattern >> i) & 1) else (1.0 - q)
        syndrome = sum(_parity(pattern & check) << j for j, check in enumerate(checks))
        totals[syndrome] = totals.get(syndrome, 0.0) + probability
        maxima[syndrome] = max(maxima.get(syndrome, 0.0), probability)
    return sum(totals[s] - maxima[s] for s in totals)


def exact_code_capacity_ml(matrix: Sequence[Sequence[int]], p_x: float, p_z: float) -> dict[str, float]:
    """Exact subsystem ML logical failure for independent X/Z component noise.

    Each data qubit receives an X component independently with probability
    p_x and a Z component independently with probability p_z; Y occurs when
    both components occur. Syndrome measurements are perfect. This is not
    circuit-level noise and does not model faulty gauge measurements or idles.
    """
    for name, value in (("p_x", p_x), ("p_z", p_z)):
        if not isinstance(value, (int, float)) or not 0.0 <= float(value) <= 0.5:
            raise ValueError(f"{name} must be in [0, 0.5]")
    alg = _algebra(matrix)
    row_masks: list[int] = []
    for check in alg["sz"]:
        mask = 0
        for i in range(alg["rows"]):
            bits = [(check >> alg["index"][(i, j)]) & 1
                    for j in range(alg["cols"]) if (i, j) in alg["index"]]
            if bits and any(bits):
                if not all(bits):
                    raise ArithmeticError("Z-centre check is not row-uniform")
                mask |= 1 << i
        row_masks.append(mask)
    col_masks: list[int] = []
    for check in alg["sx"]:
        mask = 0
        for j in range(alg["cols"]):
            bits = [(check >> alg["index"][(i, j)]) & 1
                    for i in range(alg["rows"]) if (i, j) in alg["index"]]
            if bits and any(bits):
                if not all(bits):
                    raise ArithmeticError("X-centre check is not column-uniform")
                mask |= 1 << j
        col_masks.append(mask)

    row_weights = [sum(int(matrix[i][j]) for j in range(alg["cols"])) for i in range(alg["rows"])]
    col_weights = [sum(int(matrix[i][j]) for i in range(alg["rows"])) for j in range(alg["cols"])]
    row_parities = [(1.0 - (1.0 - 2.0 * float(p_x)) ** w) / 2.0 for w in row_weights]
    col_parities = [(1.0 - (1.0 - 2.0 * float(p_z)) ** w) / 2.0 for w in col_weights]
    p_logical_x = _syndrome_failure(row_parities, row_masks)
    p_logical_z = _syndrome_failure(col_parities, col_masks)
    p_logical = 1.0 - (1.0 - p_logical_x) * (1.0 - p_logical_z)
    return {
        "p_x": float(p_x), "p_z": float(p_z),
        "p_logical_x": p_logical_x, "p_logical_z": p_logical_z,
        "p_logical_total": p_logical,
        "decoder": "exact_maximum_likelihood_code_capacity",
        "measurement_noise": "none_perfect_syndrome",
    }


def _compositions(total: int, parts: int) -> Iterable[tuple[int, ...]]:
    if parts == 1:
        yield (total,)
        return
    for first in range(total + 1):
        for tail in _compositions(total - first, parts - 1):
            yield (first,) + tail


def enumerate_classical_profiles(k: int, max_length: int, min_distance: int) -> tuple[tuple[int, ...], ...]:
    """Enumerate multisets of nonzero GF(2)^k columns with required code distance."""
    if k < 1 or max_length < k or min_distance < 1:
        raise ValueError("invalid profile search bounds")
    vectors = 2**k - 1
    profiles: list[tuple[int, ...]] = []
    for length in range(k, max_length + 1):
        for counts in _compositions(length, vectors):
            patterns = [v for v, count in enumerate(counts, start=1) for _ in range(count)]
            if _rank(patterns, k) != k:
                continue
            if _classical_min_distance(patterns, k) >= min_distance:
                profiles.append(tuple(counts))
    return tuple(profiles)


def _patterns_from_profile(profile: Sequence[int]) -> tuple[int, ...]:
    return tuple(v for v, count in enumerate(profile, start=1) for _ in range(int(count)))


def search_product_profiles(*, k: int, d_x: int, d_z: int,
                             max_rows: int, max_cols: int, max_physical_qubits: int,
                             p_x: float, p_z: float, verify_top: int = 1) -> dict[str, Any]:
    """Search classical-code profile pairs and rank candidates by exact code-capacity ML."""
    if verify_top < 1:
        raise ValueError("verify_top must be at least one")
    u_profiles = enumerate_classical_profiles(k, max_rows, d_x)
    v_profiles = enumerate_classical_profiles(k, max_cols, d_z)
    candidates: list[dict[str, Any]] = []
    for up in u_profiles:
        u = _patterns_from_profile(up)
        for vp in v_profiles:
            v = _patterns_from_profile(vp)
            matrix = build_product_universe(u, v, k)
            physical = sum(sum(row) for row in matrix)
            if physical == 0 or physical > max_physical_qubits:
                continue
            noise = exact_code_capacity_ml(matrix, p_x, p_z)
            candidates.append({
                "u_profile": list(up), "v_profile": list(vp),
                "u_patterns": list(u), "v_patterns": list(v),
                "matrix": [list(row) for row in matrix],
                "n_physical": physical, "k_logical": k,
                "target_d_x_lower_bound": d_x, "target_d_z_lower_bound": d_z,
                "noise": noise,
            })
    candidates.sort(key=lambda c: (c["noise"]["p_logical_total"], c["n_physical"],
                                   c["noise"]["p_logical_x"], c["noise"]["p_logical_z"]))
    verified = []
    for candidate in candidates[:verify_top]:
        certificate = verify_product_code(candidate["matrix"], max_weight=max(d_x, d_z))
        candidate["verification"] = certificate
        if certificate["status"] == "EXACT":
            verified.append(candidate)
    return {
        "status": "CANDIDATES_VERIFIED" if verified else "NO_EXACT_CANDIDATE_WITHIN_BUDGET",
        "construction": "classical_binary_inner_product_BBS",
        "profile_pairs_considered": len(u_profiles) * len(v_profiles),
        "feasible_candidates": len(candidates),
        "verified_candidates": verified,
        "best_candidate": verified[0] if verified else None,
        "novelty_status": "UNASSESSED",
        "scope": "abstract code and exact code-capacity ML only; no circuit-level threshold claim",
    }


__all__ = [
    "build_product_universe", "verify_product_code", "exact_code_capacity_ml",
    "enumerate_classical_profiles", "search_product_profiles",
]
