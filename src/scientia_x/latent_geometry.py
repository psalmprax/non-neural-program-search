"""Bounded covariance geometry for stationary sensor innovations.

Compare diagonal, edge-supported, one-factor and edge-plus-factor covariance.
Edges describe allowed residual covariance, never causal direction. Even a
perfect rank-one fit cannot distinguish a hidden mechanism from common drive.
The fixed discrepancy cutoffs are diagnostics for independent innovations,
not p-values or calibrated guarantees for arbitrary time series.
"""

from hashlib import sha256
from itertools import combinations, islice
import json
from time import monotonic_ns, process_time_ns

import numpy as np
from numpy.exceptions import TooHardError


_THRESHOLD = 5.0
_MAX_ROWS = 32768


def _vector(values, size):
    if isinstance(values, np.ndarray):
        return values.shape == (size,) and values.dtype.kind in "iuf"
    return (isinstance(values, (list, tuple)) and len(values) == size
            and all(isinstance(v, (int, float, np.integer, np.floating)) for v in values))


def _block(values, minimum, width=None):
    message = "expected bounded numeric sensor rows with 4–24 matching channels"
    if (not isinstance(values, (list, tuple, np.ndarray))
            or isinstance(values, np.ndarray) and values.ndim != 2
            or not minimum <= len(values) <= _MAX_ROWS):
        raise ValueError(message)
    first = values[0]
    if (not isinstance(first, (tuple, list, np.ndarray))
            or isinstance(first, np.ndarray) and first.ndim != 1):
        raise ValueError(message)
    cols = len(first)
    if (not 4 <= cols <= 24 or width is not None and cols != width
            or not isinstance(values, np.ndarray) and not all(_vector(row, cols) for row in values)):
        raise ValueError(message)
    raw = np.asarray(values)
    if raw.dtype.kind not in "iuf":
        raise ValueError(message)
    data = np.ascontiguousarray(raw, dtype="<f8")
    if not np.isfinite(data).all() or np.max(np.abs(data)) > 1e12:
        raise ValueError("invalid or oversized measurement")
    return data


def _driver(values, size):
    if not 1 <= size <= _MAX_ROWS or not _vector(values, size):
        raise ValueError("expected one bounded common-input measurement per row")
    raw = np.asarray(values)
    if (raw.dtype.kind not in "iuf" or not np.isfinite(raw).all()
            or np.min(raw) < -1e12 or np.max(raw) > 1e12):
        raise ValueError("expected one bounded common-input measurement per row")
    return np.ascontiguousarray(raw, dtype="<f8")


def _disjoint_storage(a, b):
    if isinstance(a, np.ndarray) and isinstance(b, np.ndarray):
        try:
            if np.shares_memory(a, b, max_work=4096):
                raise ValueError("overlapping measurement blocks")
        except TooHardError as exc:
            raise ValueError("could not establish disjoint storage") from exc


def _disjoint_rows(blocks):
    seen = set()
    for block in blocks:
        # Normalize signed zero without mutating caller data. Look at every
        # complete row, including copied, non-contiguous and permuted subsets.
        rows = {row.tobytes() for row in block + 0.0}
        if not seen.isdisjoint(rows):
            raise ValueError("overlapping measurement blocks")
        seen.update(rows)


def _geometry(edges, p):
    pairs = list(combinations(range(p), 2))
    local = set()
    for edge in islice(edges, len(pairs)+1):
        if (not isinstance(edge, (tuple, list, np.ndarray)) or len(edge) != 2
                or any(not (type(v) is int or isinstance(v, np.integer)) or not 0 <= v < p for v in edge)
                or edge[0] == edge[1] or tuple(sorted(edge)) in local):
            raise ValueError("expected unique undirected edges between distinct channels")
        local.add(tuple(sorted(map(int, edge))))
    return sorted(local), [pair for pair in pairs if pair not in local]


def _incidence(pairs, p):
    matrix = np.zeros((len(pairs), p))
    for k, (i, j) in enumerate(pairs):
        matrix[k, i] = matrix[k, j] = 1
    return matrix


def _tetrad(cov, pairs):
    """For four non-neighbor products, Cij Ckl = Cik Cjl is necessary."""
    allowed = set(pairs)
    best = None
    for i, j, k, l in combinations(range(len(cov)), 4):
        matchings = (((i, j), (k, l)), ((i, k), (j, l)), ((i, l), (j, k)))
        values = [(a, b, cov[a]*cov[b]) for a, b in matchings if a in allowed and b in allowed]
        for (a, b, x), (c, d, y) in combinations(values, 2):
            gap = float(abs(x-y))
            if best is None or gap > best["gap"]:
                best = dict(pairs=[a, b, c, d], gap=gap)
    return best


def _factor(cov, pairs, n):
    """Recover signs up to global reversal and solve for log magnitudes."""
    p = len(cov)
    reliable = [pair for pair in pairs if abs(cov[pair]) > 3.5 / np.sqrt(n-1)]
    design = _incidence(reliable, p)
    rank = int(np.linalg.matrix_rank(design)) if reliable else 0
    details = dict(reliable_pairs=len(reliable), rank=rank)
    if rank < p:
        return None, dict(details, reason="weak_or_underidentified")
    neighbors = [[] for _ in range(p)]
    for i, j in reliable:
        neighbors[i].append(j)
        neighbors[j].append(i)
    signs = np.zeros(p)
    signs[0] = 1
    stack = [0]
    while stack:
        i = stack.pop()
        for j in neighbors[i]:
            sign = signs[i]*np.sign(cov[i, j])
            if not signs[j]:
                signs[j] = sign
                stack.append(j)
            elif signs[j] != sign:
                return None, dict(details, reason="inconsistent_signs", pair=[i, j])
    if not signs.all():
        return None, dict(details, reason="ambiguous_signs")
    weights = np.array([abs(cov[pair]) for pair in reliable])
    logs = np.linalg.lstsq(design * weights[:, None], weights*np.log(weights), rcond=None)[0]
    if np.max(logs) > 1e-9:
        return None, dict(details, reason="negative_residual_variance")
    return signs*np.exp(logs), details


def _score(model, observed, fit_n, test_n):
    scale = np.sqrt((1 + model**2) * (1/(fit_n-1) + 1/(test_n-1)))
    error = np.abs(model-observed) / scale
    i, j = np.unravel_index(error.argmax(), error.shape)
    return dict(max_scaled=float(error[i, j]), pair=[int(i), int(j)],
                accepted=bool(error[i, j] <= _THRESHOLD))


def _center(block):
    centered = block-block[0]
    return centered-centered.mean(axis=0)


def _confound(fit, check, driver, control, audit):
    """Require a stable paired component of the measured input on both blocks."""
    driver, control = _center(driver), _center(control)
    if min(driver.std(), control.std()) <= 1e-12:
        return "uninformative_input"

    def projection(x, u):
        z = u / u.std(ddof=1)
        return x.T @ z / (len(u)-1)

    a, b = projection(fit, driver), projection(check, control)
    stable = np.minimum(np.abs(a), np.abs(b)) * (np.sign(a) == np.sign(b))
    pair = np.argsort(stable)[-2:]
    strength = float(np.prod(stable[pair]))
    threshold = float(_THRESHOLD * np.sqrt(1/len(fit)+1/len(check)))
    audit.update(pair=pair.tolist(), strength=strength, threshold=threshold)
    if strength > threshold:
        return "shared_input_confound"
    return None


def analyze(training, holdout, edges, *, increments=False, shared_input=None, holdout_input=None):
    """Compare four stationary covariance models on ordered, disjoint blocks.

    Supply 768–32768 training rows and 256–32768 later rows. Edges are
    zero-based channel pairs. The first two thirds of training fit parameters,
    the remainder selects a family. Only one frozen model can face the last
    block. First differences, if requested, never cross block boundaries.
    Any identical sensor row across partitions is conservatively rejected,
    including repetitions caused by quantization.
    A measured, aligned common input can veto a mechanistic interpretation.
    Temporal separation and innovation independence remain caller assumptions.
    """
    wall, cpu = monotonic_ns(), process_time_ns()
    if type(increments) is not bool or (shared_input is None) != (holdout_input is None):
        raise ValueError("use boolean increments and paired common-input blocks")
    _disjoint_storage(training, holdout)
    train = _block(training, 768)
    p = train.shape[1]
    test = _block(holdout, 256, p)
    local, remote = _geometry(edges, p)
    split = 2*len(train)//3
    blocks = [train[:split], train[split:], test]
    _disjoint_rows(blocks)
    drivers = None
    if shared_input is not None:
        _disjoint_storage(shared_input, holdout_input)
        u = _driver(shared_input, len(train))
        drivers = [u[:split], u[split:], _driver(holdout_input, len(test))]
    binding = sha256(json.dumps([local, increments, len(train), len(test), p]).encode())
    for block in blocks + (drivers or []):
        binding.update(block.tobytes())
    if increments:
        blocks = [np.diff(x, axis=0) for x in blocks]
        _disjoint_rows(blocks)
        if drivers:
            drivers = [np.diff(u) for u in drivers]
    n, m, h = map(len, blocks)
    cost = dict(rows=[n, m, h], channels=p, candidates=0, holdout_evaluations=0,
                input_bytes=(len(train)+len(test))*(p+int(bool(drivers)))*8)
    evidence = dict(sha256=binding.hexdigest(), increments=increments, edges=local,
                    threshold=_THRESHOLD, common_input_measured=bool(drivers),
                    interpretation="Covariance only. Shared input can mimic a latent factor.")
    scores, fitted = {}, {}

    def finish(status, reason, family=None):
        cost.update(cpu_us=(process_time_ns()-cpu)//1000, wall_us=(monotonic_ns()-wall)//1000)
        return dict(status=status, family=family, reason=reason, scores=scores,
                    fit=fitted, evidence=evidence, cost=cost)

    # Products on non-edges isolate a possible shared factor. We need sign
    # connectivity, full log-magnitude rank, and at least one testable constraint.
    incidence = _incidence(remote, p)
    rank = int(np.linalg.matrix_rank(incidence)) if remote else 0
    connected = {0}
    for _ in range(p):
        for i, j in remote:
            if i in connected or j in connected:
                connected.update((i, j))
    evidence.update(non_edges=len(remote), rank=rank, connected=len(connected) == p)
    if rank < p or len(remote) <= p or len(connected) < p:
        return finish("UNRESOLVED", "underidentified_geometry")

    early, late = map(_center, blocks[:2])
    scale = early.std(axis=0, ddof=1)
    if np.min(scale) <= 1e-12:
        return finish("UNRESOLVED", "degenerate_sensor")
    fit, check = early/scale, late/scale
    cov, selection = (np.cov(x, rowvar=False) for x in (fit, check))
    evidence["stationarity"] = _score(cov, selection, n, m)
    if not evidence["stationarity"]["accepted"]:
        return finish("OBSTRUCTED", "training_covariance_drift")
    evidence["tetrad"] = _tetrad(cov, remote)
    if drivers:
        evidence["training_input"] = {}
        problem = _confound(fit, check, drivers[0], drivers[1], evidence["training_input"])
        if problem:
            return finish("UNRESOLVED", problem)

    candidates = []
    pairs = list(combinations(range(p), 2))
    for label, sparse, factor in (("independent", False, False), ("local", True, False),
                                  ("latent", False, True), ("combined", True, True)):
        cost["candidates"] += 1
        loadings = np.zeros(p)
        if factor:
            loadings, details = _factor(cov, remote if sparse else pairs, n)
            evidence[label] = details
            if loadings is None:
                continue
        shared = np.outer(loadings, loadings)
        residual = np.diag(1-loadings**2)
        if sparse:
            for i, j in local:
                residual[i, j] = residual[j, i] = cov[i, j]-shared[i, j]
        minimum = float(np.linalg.eigvalsh(residual)[0])
        if minimum < -1e-9:
            scores[label] = dict(accepted=False, reason="indefinite_residual", min_eigenvalue=minimum)
            continue
        model = shared + residual
        fit_score = _score(model, cov, n, n)
        score = _score(model, selection, n, m)
        accepted = fit_score["accepted"] and score["accepted"]
        scores[label] = dict(score, accepted=accepted, fit=fit_score, min_eigenvalue=minimum)
        if accepted:
            complexity = p*int(factor) + len(local)*int(sparse)
            candidates.append((complexity, score["max_scaled"], label, model, loadings, residual))
    if (evidence["combined"].get("reason") in ("weak_or_underidentified", "ambiguous_signs")
            and not any(item[2] in ("independent", "local") for item in candidates)):
        return finish("UNRESOLVED", "underidentified_factor")
    if not candidates:
        return finish("OBSTRUCTED", "no_feasible_model")

    _, _, family, model, loadings, residual = min(candidates, key=lambda x: x[:2])
    fitted.update(family=family, scale=scale.tolist(), covariance=model.tolist(),
                  loadings=loadings.tolist(), local_edges=[[i, j, float(residual[i, j])] for i, j in local])
    cost["holdout_evaluations"] = 1
    final = _center(blocks[2])/scale
    evidence["holdout"] = _score(model, np.cov(final, rowvar=False), n, h)
    if drivers:
        evidence["holdout_input"] = {}
        problem = _confound(fit, final, drivers[0], drivers[2], evidence["holdout_input"])
        if problem:
            return finish("UNRESOLVED", problem)
    if not evidence["holdout"]["accepted"]:
        return finish("OBSTRUCTED", "frozen_holdout_mismatch")
    return finish("VALIDATED", "consistent_covariance", family)
