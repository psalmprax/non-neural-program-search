"""General CSS subsystem-code universe, independent of APEDP and BBS profiles.

This engine starts from arbitrary X/Z gauge-generator matrices, derives their
commutation centre over GF(2), computes subsystem parameters and dressed
distances, and evaluates exact code-capacity maximum-likelihood failure for
small instances. Random two-body gauge search is an exploratory proposer only;
all reported candidates carry independently recomputable algebraic data.
"""
from __future__ import annotations

from itertools import combinations
import random
from typing import Sequence


def _rref(rows: Sequence[int], ncols: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    work = [int(value) for value in rows if int(value)]
    if any(value < 0 or value >> ncols for value in work):
        raise ValueError("binary row contains bits outside declared width")
    pivots: list[int] = []
    rank = 0
    for col in range(ncols):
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


def _rank(rows: Sequence[int], ncols: int) -> int:
    return len(_rref(rows, ncols)[0])


def _reduce(value: int, basis: Sequence[int], pivots: Sequence[int]) -> int:
    out = int(value)
    for row, pivot in zip(basis, pivots, strict=True):
        if (out >> pivot) & 1:
            out ^= row
    return out


def _nullspace(rows: Sequence[int], ncols: int) -> tuple[int, ...]:
    basis, pivots = _rref(rows, ncols)
    free = [col for col in range(ncols) if col not in set(pivots)]
    vectors = []
    for free_col in free:
        vector = 1 << free_col
        for row, pivot in zip(basis, pivots, strict=True):
            if (row >> free_col) & 1:
                vector |= 1 << pivot
        vectors.append(vector)
    return tuple(vectors)


def _combine(rows: Sequence[int], coefficients: int) -> int:
    result = 0
    for index, row in enumerate(rows):
        if (coefficients >> index) & 1:
            result ^= int(row)
    return result


def _span_basis(rows: Sequence[int], n: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    return _rref(rows, n)


def _parity(value: int) -> int:
    return int(value).bit_count() & 1


def bacon_shor_grid(rows: int = 3, cols: int = 3) -> tuple[tuple[int, ...], tuple[int, ...], int]:
    """Return standard weight-two Bacon–Shor gauge generators on a full grid."""
    if rows < 2 or cols < 2:
        raise ValueError("Bacon–Shor grid dimensions must both be at least two")
    n = rows * cols
    gx = tuple(
        (1 << (r * cols + c)) | (1 << (r * cols + c + 1))
        for r in range(rows) for c in range(cols - 1)
    )
    gz = tuple(
        (1 << (r * cols + c)) | (1 << ((r + 1) * cols + c))
        for r in range(rows - 1) for c in range(cols)
    )
    return gx, gz, n


def _centre_bases(gx: Sequence[int], gz: Sequence[int], n: int):
    # C[j,i] = <gx_i,gz_j>_symplectic. Null(C^T) gives X-centre
    # coefficient vectors; null(C) gives Z-centre coefficient vectors.
    c_rows_for_x = []
    for zrow in gz:
        mask = 0
        for i, xrow in enumerate(gx):
            if _parity(int(xrow) & int(zrow)):
                mask |= 1 << i
        c_rows_for_x.append(mask)
    c_rows_for_z = []
    for xrow in gx:
        mask = 0
        for j, zrow in enumerate(gz):
            if _parity(int(xrow) & int(zrow)):
                mask |= 1 << j
        c_rows_for_z.append(mask)
    x_coefficients = _nullspace(c_rows_for_x, len(gx))
    z_coefficients = _nullspace(c_rows_for_z, len(gz))
    sx = tuple(_combine(gx, coeff) for coeff in x_coefficients)
    sz = tuple(_combine(gz, coeff) for coeff in z_coefficients)
    sx_basis, sx_pivots = _rref(sx, n)
    sz_basis, sz_pivots = _rref(sz, n)
    return sx_basis, sx_pivots, sz_basis, sz_pivots


def _dressed_distance(
    n: int,
    opposite_centres: Sequence[int],
    gauge_basis: Sequence[int],
    gauge_pivots: Sequence[int],
) -> int:
    for weight in range(1, n + 1):
        for support in combinations(range(n), weight):
            error = sum(1 << q for q in support)
            if _reduce(error, gauge_basis, gauge_pivots) == 0:
                continue
            if all(_parity(error & centre) == 0 for centre in opposite_centres):
                return weight
    raise ValueError("no nontrivial dressed logical operator found")


def verify_css_subsystem(
    gx_rows: Sequence[int],
    gz_rows: Sequence[int],
    n: int,
    *,
    compute_distances: bool = True,
) -> dict:
    """Derive CSS subsystem parameters and exact pure-axis dressed distances."""
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 18:
        raise ValueError("exact subsystem universe supports 1 <= n <= 18")
    limit = (1 << n) - 1
    gx = tuple(int(row) for row in gx_rows)
    gz = tuple(int(row) for row in gz_rows)
    if (not gx and not gz) or any(row <= 0 or row & ~limit for row in (*gx, *gz)):
        raise ValueError("at least one gauge-generator set must contain a nonzero in-range mask")
    gx_basis, gx_pivots = _span_basis(gx, n)
    gz_basis, gz_pivots = _span_basis(gz, n)
    sx, sx_pivots, sz, sz_pivots = _centre_bases(gx, gz, n)
    # The derived centre must be an Abelian stabilizer subgroup.
    if any(_parity(x & z) for x in sx for z in sz):
        raise ArithmeticError("derived CSS centre is not mutually commuting")
    rx, rz, rs = len(gx_basis), len(gz_basis), len(sx) + len(sz)
    gauge_rank = rx + rz
    numerator = gauge_rank - rs
    if numerator < 0 or numerator % 2:
        raise ArithmeticError("gauge rank minus centre rank must be a nonnegative even number")
    gauge_qubits = numerator // 2
    k = n - gauge_qubits - rs
    if k < 1:
        raise ValueError("a QEC discovery candidate must encode at least one logical qubit")
    result = {
        "status": "EXACT_ALGEBRA",
        "n": n,
        "k": k,
        "gauge_qubits": gauge_qubits,
        "rank_gx": rx,
        "rank_gz": rz,
        "rank_center_x": len(sx),
        "rank_center_z": len(sz),
        "rank_center": rs,
        "gauge_rank": gauge_rank,
        "center_x": list(sx),
        "center_z": list(sz),
        "gauge_x_basis": list(gx_basis),
        "gauge_z_basis": list(gz_basis),
    }
    if compute_distances:
        dx = _dressed_distance(n, sz, gx_basis, gx_pivots)
        dz = _dressed_distance(n, sx, gz_basis, gz_pivots)
        result.update({
            "d_x": dx,
            "d_z": dz,
            "distance": min(dx, dz),
            "distance_status": "EXACT",
        })
    return result


def _sector_failure(
    n: int,
    checks: Sequence[int],
    gauge_basis: Sequence[int],
    gauge_pivots: Sequence[int],
    rates: Sequence[float],
) -> float:
    if len(rates) != n:
        raise ValueError("one error probability is required per data qubit")
    probabilities = [float(p) for p in rates]
    if any(not (0.0 <= p < 0.5) for p in probabilities):
        raise ValueError("component error probabilities must be in [0, 0.5)")
    masses: dict[tuple[int, int], float] = {}
    for error in range(1 << n):
        syndrome = sum(_parity(error & check) << i for i, check in enumerate(checks))
        logical_class = _reduce(error, gauge_basis, gauge_pivots)
        probability = 1.0
        for q, p in enumerate(probabilities):
            probability *= p if ((error >> q) & 1) else (1.0 - p)
        key = (syndrome, logical_class)
        masses[key] = masses.get(key, 0.0) + probability
    totals: dict[int, float] = {}
    maxima: dict[int, float] = {}
    for (syndrome, _logical_class), mass in masses.items():
        totals[syndrome] = totals.get(syndrome, 0.0) + mass
        maxima[syndrome] = max(maxima.get(syndrome, 0.0), mass)
    return sum(totals[s] - maxima[s] for s in totals)


def exact_code_capacity_ml(
    gx_rows: Sequence[int],
    gz_rows: Sequence[int],
    n: int,
    p_x: Sequence[float] | float,
    p_z: Sequence[float] | float,
) -> dict:
    """Exact CSS-subsystem ML failure for independent X/Z components and ideal centre readout."""
    report = verify_css_subsystem(gx_rows, gz_rows, n, compute_distances=False)
    gx_basis, gx_pivots = _span_basis(gx_rows, n)
    gz_basis, gz_pivots = _span_basis(gz_rows, n)
    _, _, sz, _ = _centre_bases(gx_rows, gz_rows, n)
    sx, _, _, _ = _centre_bases(gx_rows, gz_rows, n)
    px = [float(p_x)] * n if isinstance(p_x, (int, float)) else list(p_x)
    pz = [float(p_z)] * n if isinstance(p_z, (int, float)) else list(p_z)
    logical_x = _sector_failure(n, sz, gx_basis, gx_pivots, px)
    logical_z = _sector_failure(n, sx, gz_basis, gz_pivots, pz)
    total = logical_x + logical_z - logical_x * logical_z
    return {
        "n": n,
        "k": report["k"],
        "p_logical_x": logical_x,
        "p_logical_z": logical_z,
        "p_logical_total": total,
        "decoder": "exact_maximum_likelihood_over_gauge_cosets",
        "syndrome_model": "perfect centre syndrome",
    }


def search_random_two_body_subsystem_codes(
    *,
    n: int,
    k_target: int,
    trials: int,
    seed: int,
    p_x: float,
    p_z: float,
    min_d_x: int = 2,
    min_d_z: int = 2,
    gauge_generator_counts: Sequence[int] | None = None,
) -> dict:
    """Search arbitrary two-body CSS gauge sets over several generator counts."""
    if n < 3 or n > 18 or trials < 0 or k_target < 1:
        raise ValueError("invalid random subsystem search bounds")
    if not 0.0 <= p_x < 0.5 or not 0.0 <= p_z < 0.5:
        raise ValueError("noise probabilities must be in [0, 0.5)")
    rng = random.Random(seed)
    edges = [((1 << a) | (1 << b)) for a, b in combinations(range(n), 2)]
    if gauge_generator_counts is None:
        counts = (min(max(2, n - 3), len(edges)),)
    else:
        counts = tuple(sorted(set(int(value) for value in gauge_generator_counts)))
        if not counts or any(value < 2 or value > len(edges) for value in counts):
            raise ValueError("gauge generator counts must be between 2 and n choose 2")
    candidates = []
    rejected = 0
    for _ in range(trials):
        edge_count = rng.choice(counts)
        gx = tuple(rng.sample(edges, edge_count))
        gz = tuple(rng.sample(edges, edge_count))
        try:
            cert = verify_css_subsystem(gx, gz, n, compute_distances=True)
        except (ValueError, ArithmeticError):
            rejected += 1
            continue
        if cert["k"] != k_target or cert["d_x"] < min_d_x or cert["d_z"] < min_d_z:
            rejected += 1
            continue
        noise = exact_code_capacity_ml(gx, gz, n, p_x, p_z)
        candidates.append({
            "gx_rows": list(gx),
            "gz_rows": list(gz),
            "gauge_generators_per_axis": edge_count,
            "verification": cert,
            "noise": noise,
            "novelty_status": "UNASSESSED",
        })
    candidates.sort(key=lambda c: (c["noise"]["p_logical_total"], c["verification"]["n"]))
    return {
        "status": "CANDIDATES_FOUND" if candidates else "NO_CANDIDATE_FOUND",
        "construction": "unrestricted_random_two_body_CSS_subsystem_gauge_sets",
        "n": n,
        "k_target": k_target,
        "trials": trials,
        "gauge_generator_counts": list(counts),
        "candidates_examined": len(candidates),
        "rejected": rejected,
        "seed": seed,
        "best_candidate": candidates[0] if candidates else None,
        "candidate_instances_are_not_novelty_claims": True,
    }

def search_random_css_stabilizer_codes(
    *,
    n: int,
    k_target: int,
    trials: int,
    seed: int,
    p_x: float,
    p_z: float,
    min_d_x: int = 2,
    min_d_z: int = 2,
    rank_splits: Sequence[tuple[int, int]] | None = None,
) -> dict:
    """Search arbitrary CSS stabilizer subspaces by orthogonal-subspace sampling."""
    if n < 3 or n > 18 or trials < 0 or not 1 <= k_target < n:
        raise ValueError("invalid CSS stabilizer search bounds")
    if not 0.0 <= p_x < 0.5 or not 0.0 <= p_z < 0.5:
        raise ValueError("noise probabilities must be in [0, 0.5)")
    total_rank = n - k_target
    if rank_splits is None:
        splits = tuple(
            (rx, total_rank - rx)
            for rx in range(max(1, total_rank // 2 - 1), min(n - 1, total_rank // 2 + 2) + 1)
            if 1 <= total_rank - rx <= n
        )
    else:
        splits = tuple(sorted(set((int(rx), int(rz)) for rx, rz in rank_splits)))
    if not splits or any(rx < 1 or rz < 1 or rx + rz != total_rank or rx > n for rx, rz in splits):
        raise ValueError("rank splits must be positive and sum to n-k_target")

    rng = random.Random(seed)
    candidates = []
    rejected = 0

    def random_independent_rows(basis: Sequence[int], count: int) -> tuple[int, ...] | None:
        selected: list[int] = []
        attempts = 0
        while len(selected) < count and attempts < 1000:
            attempts += 1
            coeff = rng.getrandbits(len(basis))
            row = _combine(basis, coeff)
            if row and _rank((*selected, row), n) == len(selected) + 1:
                selected.append(row)
        return tuple(selected) if len(selected) == count else None

    for _ in range(trials):
        rx, rz = rng.choice(splits)
        gx = random_independent_rows(tuple(1 << bit for bit in range(n)), rx)
        if gx is None:
            rejected += 1
            continue
        orthogonal_z = _nullspace(gx, n)
        gz = random_independent_rows(orthogonal_z, rz)
        if gz is None:
            rejected += 1
            continue
        try:
            cert = verify_css_subsystem(gx, gz, n, compute_distances=True)
        except (ValueError, ArithmeticError):
            rejected += 1
            continue
        if cert["k"] != k_target or cert["d_x"] < min_d_x or cert["d_z"] < min_d_z:
            rejected += 1
            continue
        noise = exact_code_capacity_ml(gx, gz, n, p_x, p_z)
        candidates.append({
            "gx_rows": list(gx),
            "gz_rows": list(gz),
            "rank_split": [rx, rz],
            "verification": cert,
            "noise": noise,
            "novelty_status": "UNASSESSED",
        })
    candidates.sort(key=lambda c: (c["noise"]["p_logical_total"], c["verification"]["n"]))
    return {
        "status": "CANDIDATES_FOUND" if candidates else "NO_CANDIDATE_FOUND",
        "construction": "random_orthogonal_CSS_stabilizer_subspaces",
        "n": n,
        "k_target": k_target,
        "trials": trials,
        "rank_splits": [list(split) for split in splits],
        "candidates_examined": len(candidates),
        "rejected": rejected,
        "seed": seed,
        "best_candidate": candidates[0] if candidates else None,
        "candidate_instances_are_not_novelty_claims": True,
    }



def _puncture_rowspace(rows: Sequence[int], n: int, qubit: int) -> tuple[int, ...]:
    """Shorten a binary row space at one coordinate, then delete that coordinate.

    Only row combinations whose entry at the punctured coordinate is zero are
    retained. This preserves commutation after the coordinate is removed.
    """
    if not rows:
        return ()
    column = sum(((int(row) >> qubit) & 1) << index for index, row in enumerate(rows))
    coefficient_basis = _nullspace((column,), len(rows))
    shortened = []
    low_mask = (1 << qubit) - 1
    for coefficients in coefficient_basis:
        value = _combine(rows, coefficients)
        if (value >> qubit) & 1:
            raise ArithmeticError("puncture coefficient certificate leaves a nonzero deleted coordinate")
        compressed = (value & low_mask) | ((value >> (qubit + 1)) << qubit)
        if compressed:
            shortened.append(compressed)
    return _rref(shortened, n - 1)[0]


def puncture_css_subsystem(
    gx_rows: Sequence[int],
    gz_rows: Sequence[int],
    n: int,
    qubit: int,
) -> dict:
    """Puncture one data qubit from a CSS subsystem code.

    For each CSS generator space, this computes the subspace with zero support
    on the removed coordinate, deletes that coordinate, and independently
    verifies the resulting subsystem parameters and exact pure-axis distances.
    The returned row bases are canonical RREF bases.
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= 18:
        raise ValueError("puncturing requires 2 <= n <= 18")
    if isinstance(qubit, bool) or not isinstance(qubit, int) or not 0 <= qubit < n:
        raise ValueError("punctured qubit must be an integer in [0, n)")
    source = verify_css_subsystem(gx_rows, gz_rows, n, compute_distances=False)
    gx_basis, _ = _span_basis(gx_rows, n)
    gz_basis, _ = _span_basis(gz_rows, n)
    child_gx = _puncture_rowspace(gx_basis, n, qubit)
    child_gz = _puncture_rowspace(gz_basis, n, qubit)
    child = verify_css_subsystem(child_gx, child_gz, n - 1, compute_distances=True)
    return {
        "status": "PUNCTURED_AND_VERIFIED",
        "operation": "CSS_ROWSPACE_PUNCTURE",
        "source": {"n": n, "k": source["k"]},
        "punctured_qubit": qubit,
        "n": n - 1,
        "k_delta": child["k"] - source["k"],
        "gx_rows": list(child_gx),
        "gz_rows": list(child_gz),
        "verification": child,
    }


def search_css_puncture_calculus(
    gx_rows: Sequence[int],
    gz_rows: Sequence[int],
    n: int,
    *,
    target_n: int,
    k_target: int,
    min_d_x: int,
    min_d_z: int,
    p_x: float,
    p_z: float,
    max_nodes: int = 1000,
) -> dict:
    """Explore repeated CSS punctures with exact algebra/distance adjudication.

    This is a bounded construction-calculus proposer. It does not imply
    novelty: output candidates may be equivalent to known codes. States are
    deduplicated by their canonical generator row spaces (not by qubit
    permutation), and every accepted leaf is re-verified from its matrices.
    """
    if isinstance(target_n, bool) or not isinstance(target_n, int) or not 1 <= target_n < n:
        raise ValueError("target_n must be a positive integer smaller than source n")
    if isinstance(k_target, bool) or not isinstance(k_target, int) or k_target < 1:
        raise ValueError("k_target must be a positive integer")
    if min_d_x < 1 or min_d_z < 1:
        raise ValueError("minimum distances must be positive")
    if not 0.0 <= p_x < 0.5 or not 0.0 <= p_z < 0.5:
        raise ValueError("noise probabilities must be in [0, 0.5)")
    if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or max_nodes < 1:
        raise ValueError("max_nodes must be a positive integer")

    source = verify_css_subsystem(gx_rows, gz_rows, n, compute_distances=False)
    root_x, _ = _span_basis(gx_rows, n)
    root_z, _ = _span_basis(gz_rows, n)
    queue = [(n, root_x, root_z, ())]
    visited = {(n, root_x, root_z)}
    candidates = []
    evaluated = 0
    truncated = False

    cursor = 0
    while cursor < len(queue):
        current_n, current_x, current_z, path = queue[cursor]
        cursor += 1
        if current_n <= target_n:
            continue
        for qubit in range(current_n):
            child_x = _puncture_rowspace(current_x, current_n, qubit)
            child_z = _puncture_rowspace(current_z, current_n, qubit)
            child_n = current_n - 1
            state = (child_n, child_x, child_z)
            if state in visited:
                continue
            if len(visited) >= max_nodes:
                truncated = True
                break
            visited.add(state)
            child_path = path + (qubit,)
            if child_n == target_n:
                evaluated += 1
                try:
                    cert = verify_css_subsystem(child_x, child_z, child_n, compute_distances=True)
                except (ValueError, ArithmeticError):
                    continue
                if (cert["k"] != k_target or cert["d_x"] < min_d_x
                        or cert["d_z"] < min_d_z):
                    continue
                noise = exact_code_capacity_ml(child_x, child_z, child_n, p_x, p_z)
                candidates.append({
                    "gx_rows": list(child_x),
                    "gz_rows": list(child_z),
                    "punctured_qubits": list(child_path),
                    "verification": cert,
                    "noise": noise,
                    "novelty_status": "UNASSESSED",
                    "construction": "recursive_CSS_rowspace_puncturing",
                })
            else:
                queue.append((child_n, child_x, child_z, child_path))
        if truncated:
            break

    candidates.sort(key=lambda item: (
        item["noise"]["p_logical_total"],
        -item["verification"]["d_x"],
        -item["verification"]["d_z"],
        item["punctured_qubits"],
    ))
    return {
        "status": (
            "CANDIDATES_FOUND" if candidates
            else "SEARCH_LIMIT_REACHED" if truncated
            else "NO_CANDIDATE_FOUND"
        ),
        "construction": "recursive_CSS_rowspace_puncturing",
        "source": {"n": n, "k": source["k"]},
        "target": {
            "n": target_n, "k": k_target,
            "minimum_d_x": min_d_x, "minimum_d_z": min_d_z,
        },
        "states_visited": len(visited),
        "target_states_evaluated": evaluated,
        "max_nodes": max_nodes,
        "search_truncated": truncated,
        "candidates_examined": len(candidates),
        "best_candidate": candidates[0] if candidates else None,
        "candidates": candidates,
        "candidate_instances_are_not_novelty_claims": True,
    }


def rotated_toric_4x4_reference() -> tuple[tuple[int, ...], tuple[int, ...], int]:
    """Return the published 16-data-qubit, 2-logical, distance-4 CSS control."""
    x_supports = (
        (0, 3, 12, 15), (1, 2, 13, 14), (0, 1, 4, 5), (2, 3, 6, 7),
        (4, 7, 8, 11), (5, 6, 9, 10), (8, 9, 12, 13), (10, 11, 14, 15),
    )
    z_supports = (
        (0, 1, 12, 13), (2, 3, 14, 15), (0, 3, 4, 7), (1, 2, 5, 6),
        (4, 5, 8, 9), (6, 7, 10, 11), (8, 11, 12, 15), (9, 10, 13, 14),
    )
    gx = tuple(sum(1 << qubit for qubit in support) for support in x_supports)
    gz = tuple(sum(1 << qubit for qubit in support) for support in z_supports)
    return gx, gz, 16


def listed_15_3_3_puncture_reference() -> tuple[tuple[int, ...], tuple[int, ...], int]:
    """Return the listed [[15,3,3]] puncture-derived parity-check reference fixture."""
    x_supports = (
        (0, 3, 11, 14), (1, 2, 12, 13), (0, 1, 4, 5),
        (2, 3, 6, 7), (4, 7, 8, 10), (8, 9, 11, 12),
    )
    z_supports = (
        (0, 1, 11, 12), (2, 3, 13, 14), (0, 3, 4, 7),
        (1, 2, 5, 6), (4, 5, 8, 9), (8, 10, 11, 14),
    )
    gx = tuple(sum(1 << qubit for qubit in support) for support in x_supports)
    gz = tuple(sum(1 << qubit for qubit in support) for support in z_supports)
    return gx, gz, 15


def compare_css_subsystem_codes_under_qubit_permutation(
    source_gx_rows: Sequence[int],
    source_gz_rows: Sequence[int],
    target_gx_rows: Sequence[int],
    target_gz_rows: Sequence[int],
    n: int,
    *,
    max_codewords: int = 2048,
) -> dict:
    """Compare complete CSS gauge row spaces under an axis-preserving qubit permutation.

    The test is basis-independent: it constructs the incidence graph of every
    nonzero word in each X and Z generator row space, with separate node
    colours for X words, Z words and physical qubits. An exact coloured graph
    isomorphism is equivalent to an axis-preserving permutation of physical
    qubits mapping both complete row spaces. The returned permutation is
    independently checked by mapping canonical GF(2) bases.

    This is only a coordinate-permutation equivalence test. It does not cover
    local Clifford transformations, X/Z axis swaps, code deformation or more
    general subsystem equivalences, and a negative result is not a novelty
    certificate.
    """
    if isinstance(max_codewords, bool) or not isinstance(max_codewords, int) or max_codewords < 1:
        raise ValueError("max_codewords must be a positive integer")

    source = verify_css_subsystem(
        source_gx_rows, source_gz_rows, n, compute_distances=False
    )
    target = verify_css_subsystem(
        target_gx_rows, target_gz_rows, n, compute_distances=False
    )
    source_x, _ = _span_basis(source_gx_rows, n)
    source_z, _ = _span_basis(source_gz_rows, n)
    target_x, _ = _span_basis(target_gx_rows, n)
    target_z, _ = _span_basis(target_gz_rows, n)

    necessary_keys = (
        "n", "k", "gauge_qubits", "rank_gx", "rank_gz",
        "rank_center_x", "rank_center_z",
    )
    if any(source[key] != target[key] for key in necessary_keys):
        return {
            "status": "NOT_EQUIVALENT",
            "method": "exact axis-preserving physical-qubit permutation",
            "reason": "subsystem dimensions or X/Z row-space ranks differ",
            "source_parameters": {key: source[key] for key in necessary_keys},
            "target_parameters": {key: target[key] for key in necessary_keys},
            "equivalence_scope": "X and Z gauge row spaces under physical-qubit permutation; no local Clifford or axis swap",
            "not_a_novelty_certificate": True,
        }

    required_codewords = (1 << len(source_x)) - 1 + (1 << len(source_z)) - 1
    if required_codewords > max_codewords:
        return {
            "status": "UNRESOLVED",
            "method": "exact axis-preserving physical-qubit permutation",
            "reason": "complete row-space incidence graph exceeds max_codewords",
            "required_codewords": required_codewords,
            "max_codewords": max_codewords,
            "not_a_novelty_certificate": True,
        }

    try:
        import networkx as nx
    except ImportError:
        return {
            "status": "UNRESOLVED",
            "method": "exact axis-preserving physical-qubit permutation",
            "reason": "NetworkX is unavailable; install the qec optional dependency",
            "required_codewords": required_codewords,
            "not_a_novelty_certificate": True,
        }

    def incidence_graph(x_basis: Sequence[int], z_basis: Sequence[int]):
        graph = nx.Graph()
        for qubit in range(n):
            graph.add_node(("qubit", qubit), kind="qubit")

        for axis, basis in (("x", x_basis), ("z", z_basis)):
            for coefficients in range(1, 1 << len(basis)):
                word = _combine(basis, coefficients)
                node = (axis, coefficients)
                graph.add_node(node, kind=f"{axis}_word")
                for qubit in range(n):
                    if (word >> qubit) & 1:
                        graph.add_edge(node, ("qubit", qubit))
        return graph

    source_graph = incidence_graph(source_x, source_z)
    target_graph = incidence_graph(target_x, target_z)
    matcher = nx.algorithms.isomorphism.GraphMatcher(
        source_graph,
        target_graph,
        node_match=lambda left, right: left.get("kind") == right.get("kind"),
    )
    mapping = next(matcher.isomorphisms_iter(), None)
    if mapping is None:
        return {
            "status": "NOT_EQUIVALENT",
            "method": "exact coloured incidence-graph isomorphism",
            "reason": "no axis-preserving physical-qubit permutation maps both complete row spaces",
            "source_parameters": {key: source[key] for key in necessary_keys},
            "target_parameters": {key: target[key] for key in necessary_keys},
            "incidence_graph_nodes": source_graph.number_of_nodes(),
            "incidence_graph_edges": source_graph.number_of_edges(),
            "equivalence_scope": "X and Z gauge row spaces under physical-qubit permutation; no local Clifford or axis swap",
            "not_a_novelty_certificate": True,
        }

    permutation = tuple(int(mapping[("qubit", qubit)][1]) for qubit in range(n))
    if sorted(permutation) != list(range(n)):
        raise ArithmeticError("graph isomorphism did not induce a physical-qubit permutation")

    def permute_word(word: int) -> int:
        return sum(
            1 << permutation[qubit]
            for qubit in range(n)
            if (int(word) >> qubit) & 1
        )

    mapped_x = _rref(tuple(permute_word(row) for row in source_x), n)[0]
    mapped_z = _rref(tuple(permute_word(row) for row in source_z), n)[0]
    if mapped_x != target_x or mapped_z != target_z:
        raise ArithmeticError(
            "incidence-graph isomorphism failed independent GF(2) row-space verification"
        )

    return {
        "status": "EQUIVALENT",
        "method": "exact coloured incidence-graph isomorphism plus independent GF(2) row-space check",
        "source_to_target_qubit_permutation": list(permutation),
        "source_parameters": {key: source[key] for key in necessary_keys},
        "target_parameters": {key: target[key] for key in necessary_keys},
        "required_codewords": required_codewords,
        "incidence_graph_nodes": source_graph.number_of_nodes(),
        "incidence_graph_edges": source_graph.number_of_edges(),
        "equivalence_scope": "X and Z gauge row spaces under physical-qubit permutation; no local Clifford or axis swap",
        "not_a_novelty_certificate": True,
    }


__all__ = [
    "bacon_shor_grid",
    "verify_css_subsystem",
    "exact_code_capacity_ml",
    "search_random_two_body_subsystem_codes",
    "search_random_css_stabilizer_codes",
    "puncture_css_subsystem",
    "search_css_puncture_calculus",
    "rotated_toric_4x4_reference",
    "listed_15_3_3_puncture_reference",
    "compare_css_subsystem_codes_under_qubit_permutation",
]
