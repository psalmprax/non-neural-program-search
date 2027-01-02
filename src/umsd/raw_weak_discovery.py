"""Finite raw-trace discovery challenger using the existing STLSQ engine.

Only scalar autonomous polynomial reactions with optional periodic 1D spatial
derivatives are admitted. No exact symbolic identity is asserted.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import gaussian_filter1d
from scipy.integrate import solve_ivp

from .pde_discovery import discover_pde_rhs, RECOVERED_ON_HOLDOUT


@dataclass(frozen=True)
class RawDiscovery:
    coefficients: tuple[float, ...]
    status: str
    threshold: float | None
    validation_error: float | None


def _weights(step: float, half: int, corrected: bool = False) -> tuple[np.ndarray, ...]:
    s = np.linspace(-1, 1, 2 * half + 1)
    w = (1 - s * s) ** 3
    dw = -6 * s * (1 - s * s) ** 2 / (step * half)
    ddw = (-6 + 36 * s * s - 30 * s ** 4) / (step * half) ** 2
    # Compact weights/differentials vanish at both endpoints. Normalize by
    # the same discrete mass for all operators.
    if corrected:
        # Match integration-by-parts moments in dimensionless coordinates
        # while keeping boundary weights exactly zero.
        v = np.vstack([s[1:-1] ** k for k in range(5)])
        for weight, derivative in ((dw, 1), (ddw, 2)):
            targets = np.array([
                0.0 if k < derivative else
                ((-1) ** derivative * k * (k - 1 if derivative == 2 else 1)
                 * np.sum(w * s ** (k - derivative)) / (step * half) ** derivative)
                for k in range(5)
            ])
            weight[1:-1] += np.linalg.lstsq(v, targets - v @ weight[1:-1], rcond=None)[0]
    return w / w.sum(), dw / w.sum(), ddw / w.sum()


def raw_features(values: np.ndarray, dt: float, dx: float | None,
                 method: str, half: int = 8, stride: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """Rows at matched physical centers; weak features use neighboring data."""
    if method not in ("weak", "weak_corrected", "strong"):
        raise ValueError("unknown feature method")
    if not np.isfinite(dt) or dt <= 0 or dx is not None and (not np.isfinite(dx) or dx <= 0):
        raise ValueError("invalid sampling spacing")
    a = np.asarray(values, dtype=float)
    if a.ndim != (1 if dx is None else 2) or not np.isfinite(a).all():
        raise ValueError("invalid observation array")
    if len(a) < 2 * half + 1 or dx is not None and a.shape[1] < 2 * half + 1:
        raise ValueError("insufficient raw samples")
    if (isinstance(half,bool) or not isinstance(half,int) or isinstance(stride,bool)
            or not isinstance(stride,int) or not 2 <= half <= 32 or stride < 1):
        raise ValueError("invalid window")
    a = gaussian_filter1d(a, 1.0, axis=0, mode="nearest")
    if dx is not None:
        a = gaussian_filter1d(a, 1.0, axis=1, mode="wrap")
    tc = slice(half, len(a) - half, stride)
    if method == "strong":
        y = np.gradient(a, dt, axis=0, edge_order=2)
        features = [np.ones_like(a), a, a ** 2, a ** 3]
        if dx is not None:
            left, right = np.roll(a, 1, axis=1), np.roll(a, -1, axis=1)
            features += [(right - left) / (2 * dx), (right + left - 2 * a) / dx ** 2]
        ix = (tc,) if dx is None else (tc, slice(None, None, stride))
        return np.column_stack([v[ix].ravel() for v in features]), y[ix].ravel()
    wt, dwt, _ = _weights(dt, half, method == "weak_corrected")
    def temporal(v, weight):
        return sliding_window_view(v, len(weight), axis=0)[::stride] @ weight
    def spatial(v, weight):
        if dx is None:
            return v
        padded = np.pad(v, ((0, 0), (half, half)), mode="wrap")
        return sliding_window_view(padded, len(weight), axis=1)[:, ::stride] @ weight
    w, dw, ddw = (np.ones(1), np.ones(1), np.ones(1)) if dx is None else _weights(dx, half, method == "weak_corrected")
    # Integration by parts: <phi,u_t>=-<phi_t,u>, and likewise in x.
    y = spatial(temporal(a, -dwt), w)
    features = [spatial(temporal(v, wt), w) for v in (np.ones_like(a), a, a**2, a**3)]
    if dx is not None:
        features += [spatial(temporal(a, wt), -dw), spatial(temporal(a, wt), ddw)]
    return np.column_stack([v.ravel() for v in features]), y.ravel()


def _fit(train, valid, threshold):
    """Call the installed incumbent with an explicitly precomputed library."""
    x, y = train
    xv, yv = valid
    # All columns are named field-jet observations, including polynomial
    # features; max_degree=1 prevents accidental extra cross terms.
    keys = [("feature_%d" % j, (0,)) for j in range(1, x.shape[1])]
    target = ("target", (1,))
    scale = max(float(np.sqrt(np.mean(y * y))), 1e-12)
    samples = {key: np.concatenate([x[:, j], xv[:, j]]) for j, key in enumerate(keys, 1)}
    samples[target] = np.concatenate([y, yv])
    r = discover_pde_rhs(samples, independent_variables=("t",),
                         dependent_fields=("target", *(key[0] for key in keys)),
                         time_variable="t", target=target, candidate_jets=keys,
                         train_indices=range(len(y)), test_indices=range(len(y),len(y)+len(yv)),
                         threshold=scale*threshold, max_degree=1, max_iterations=20,
                         max_relative_test_rmse=0.65)
    c = np.zeros(x.shape[1])
    for term in r.terms:
        j = 0 if not term.monomial else 1 + keys.index(term.monomial[0])
        c[j] = term.coefficient
    return c, r


def _stack(rows):
    return np.concatenate([x for x, _ in rows]), np.concatenate([y for _, y in rows])


def _strict_gate(c, validation, dt, dx):
    """Refuse on independent validation residual or bounded forward failure."""
    obs = np.asarray(validation,dtype=float)
    if len(obs)<34:
        return False
    for part in np.array_split(obs,2):
        x,y = raw_features(part,dt,dx,"weak_corrected")
        rel = np.linalg.norm(x @ c-y)/max(np.linalg.norm(y),1e-12)
        if not np.isfinite(rel) or rel>0.65:
            return False
    # Clean-ish observed initial state, never simulated ground truth.
    initial = gaussian_filter1d(obs,1.0,axis=0,mode="nearest")[0]
    if dx is not None:
        initial=gaussian_filter1d(initial,1.0,mode="wrap")
    count=0
    def rhs(t,u):
        nonlocal count
        count+=1
        if count>5000 or not np.isfinite(u).all() or np.max(np.abs(u))>1e6:
            raise FloatingPointError("bounded validation rollout exceeded")
        y=c[0]+c[1]*u+c[2]*u*u+c[3]*u*u*u
        if dx is not None:
            a,b,d,e=(np.roll(u,s) for s in (2,1,-1,-2))
            y=y+c[4]*(a-8*b+8*d-e)/(12*dx)+c[5]*(-a+16*b-30*u+16*d-e)/(12*dx*dx)
        return y
    ts=np.arange(len(obs))*dt
    try:
        sol=solve_ivp(rhs,(0,ts[-1]),np.atleast_1d(initial),t_eval=ts,method="RK45",rtol=2e-8,atol=1e-10)
    except (FloatingPointError,ValueError,OverflowError):
        return False
    if not sol.success or sol.y.shape[1]!=len(obs):
        return False
    pred=sol.y.T if dx is not None else sol.y[0]
    error=np.sqrt(np.mean((pred-obs)**2))/max(np.std(obs),1e-12)
    return bool(np.isfinite(error) and error<=.15)


def discover_raw(train: tuple[np.ndarray, ...], validation: np.ndarray, *,
                 dt: float, dx: float | None = None, method: str = "weak") -> RawDiscovery:
    """Three training trajectories; no threshold choice from validation."""
    if len(train) != 3:
        raise ValueError("exactly three independent training traces required")
    if method == "weak_gated":
        # Catch both shared views and copied traces before model selection.
        traces = [np.asarray(v, dtype=float) for v in (*train, validation)]
        # A constant panel is a deliberate negative control. Validate each
        # input, refuse the entire panel and never enter model selection.
        if all(a.size and np.all(a == a.flat[0]) for a in traces):
            for trace in traces:
                raw_features(trace, dt, dx, "weak_corrected")
            return RawDiscovery((0.0,) * (4 if dx is None else 6),
                                "UNIDENTIFIABLE", None, None)
        for i, trace in enumerate(traces):
            for other in traces[:i]:
                if np.shares_memory(trace, other) or np.array_equal(trace, other):
                    raise ValueError("training and validation traces must be independent")
    gated = method=="weak_gated"
    if gated:
        method="weak_corrected"
    tr = [raw_features(a, dt, dx, method) for a in train]
    va = raw_features(validation, dt, dx, method)
    full = _stack(tr)
    x, y = full
    p = x.shape[1]
    zero = tuple(0.0 for _ in range(p))
    scale = np.sqrt(np.mean(x*x, axis=0))
    if (scale <= 1e-12).any() or np.linalg.cond(x / scale) > 1e5 or np.std(y) < 1e-10:
        return RawDiscovery(zero, "UNIDENTIFIABLE", None, None)
    candidates = []
    for threshold in (0.015, 0.035, 0.07, 0.12, 0.2):
        fits = [_fit(_stack([r for j,r in enumerate(tr) if i!=j]), tr[i], threshold)
                for i in range(3)]
        supports = [tuple(c != 0) for c, _ in fits]
        if not any(supports[0]) or len(set(supports)) != 1:
            continue
        if not all(r.status == RECOVERED_ON_HOLDOUT for _,r in fits):
            continue
        avg = float(np.mean([r.test_relative_rmse for _,r in fits]))
        candidates.append((avg + 0.01 * sum(supports[0]), threshold, supports[0]))
    if not candidates:
        return RawDiscovery(zero, "UNSTABLE_SUPPORT", None, None)
    _, threshold, expected_support = min(candidates)
    c, r = _fit(full, va, threshold)
    status = "ADMITTED" if r.status == RECOVERED_ON_HOLDOUT and tuple(c != 0) == expected_support else "VALIDATION_FAILED"
    if gated and status=="ADMITTED" and not _strict_gate(c,validation,dt,dx):
        status="ROLLOUT_REFUSED"
    return RawDiscovery(tuple(c), status, threshold, r.test_relative_rmse)
