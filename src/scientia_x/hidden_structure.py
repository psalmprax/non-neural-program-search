"""Bounded search for reproducible changes of slope in ordered measurements.

The alternative is a continuous joined curve. A smooth rival is always fitted
on the same rows. The selected knot is a descriptive estimate, not a phase
classification or a calibrated confidence interval.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
from math import isfinite
from time import monotonic_ns, process_time_ns

import numpy as np

from .proposers import _canonical_json


def _digest(obj):
    return sha256(_canonical_json(obj).encode()).hexdigest()


def _rows(rows, minimum):
    if not isinstance(rows, (tuple, list, np.ndarray)) or not minimum <= len(rows) <= 128:
        raise ValueError("invalid number of observations")
    if any(not isinstance(r, (tuple, list, np.ndarray)) or len(r) != 3 or any(
            isinstance(v, bool) or not isinstance(v, (float, int, np.integer, np.floating))
            or abs(v) > 1e40 or not isfinite(v) for v in r) for r in rows):
        raise ValueError("expected finite measurement triples")
    data = np.asarray(rows, dtype=float)
    if (np.any(data[:, 2] < 1e-40) or np.any(np.diff(data[:, 0]) <= 0)
            or np.ptp(data[:, 0]) < 1e-40):
        raise ValueError("need strictly increasing coordinates and positive uncertainties")
    return data


@dataclass(frozen=True)
class Curve:
    kind: str
    origin: float
    span: float
    knot: float | None
    scale: float
    weights: tuple

    def predict(self, xs):
        x = (np.asarray(xs, dtype=float) - self.origin)/self.span
        if not np.all(np.isfinite(x)) or np.any((x < 0) | (x > 1)):
            raise ValueError("interpolation domain exceeded")
        center = 0 if self.knot is None else (self.knot-self.origin)/self.span
        return _design(self.kind, x, center, self.scale) @ self.weights


def _design(kind, x, center, scale):
    d = x - center
    one = np.ones_like(d)
    if kind.startswith("poly"):
        cols = [d**i for i in range(int(kind[-1])+1)]
    elif kind == "reciprocal":
        cols = [one, one/(x+scale)]
    elif kind == "smooth":
        cols = [one, d, np.sqrt(d*d+scale*scale)]
    elif kind == "rounded":
        cols = [one, d, one/(1+(d/scale)**2)]
    else:
        left, right = np.minimum(d, 0), np.maximum(d, 0)
        if kind == "hinge":
            cols = [one, left, right]
        elif kind == "quadratic":
            cols = [one, left, right, left**2, right**2]
        elif kind == "saturating_right":
            cols = [one, left, right/(1+right/scale), left**2]
        elif kind == "saturating_left":
            cols = [one, left/(1-left/scale), right, right**2]
        else:
            raise ValueError("unknown curve")
    return np.stack(cols, axis=-1)


class _Limit(Exception):
    pass


class _Search:
    def __init__(self, mode, fixed, max_fits):
        if mode not in ("turn", "slope") or (fixed is not None and
                (type(fixed) not in (int, float) or not isfinite(fixed))):
            raise ValueError("invalid transition settings")
        if type(max_fits) is not int or not 1 <= max_fits <= 100_000:
            raise ValueError("invalid fit budget")
        self.mode, self.fixed = mode, fixed
        self.limit, self.used = max_fits, 0

    def solve(self, rows):
        xs, ys, sigma = rows.T
        origin, span = float(xs[0]), float(np.ptp(xs))
        x = (xs-origin)/span
        level = float(np.median(ys))
        width = max(float(np.ptp(ys)), float(np.median(sigma)))
        y = (ys-level)/width
        noise = np.median(sigma)/width
        base = np.clip(np.median(sigma)/sigma, 0.5, 2.0)
        best = [None, None]
        scores = [float("inf"), float("inf")]

        def consider(kind, centers, scale=1.0, *, joined=False):
            m = len(centers)
            if not m:
                return
            if self.used+3*m > self.limit:
                raise _Limit
            self.used += 3*m
            t = np.asarray(centers)[:, None]
            matrix = _design(kind, x, t, scale)
            weights = np.broadcast_to(base, (m, len(y)))
            # Three iteratively reweighted least-squares passes. Rescale
            # columns for narrow branches and discard deficient designs.
            for _ in range(3):
                weighted = matrix * weights[:, :, None]
                norms = np.maximum(1e-14, np.linalg.norm(weighted, axis=1))
                u, s, vt = np.linalg.svd(weighted/norms[:, None, :], full_matrices=False)
                rhs = np.einsum("mij,mi->mj", u, y*weights)
                coef = np.einsum("mji,mj->mi", vt, rhs/np.maximum(s, 1e-12))/norms
                residual = np.abs(np.einsum("mij,mj->mi", matrix, coef)-y)
                cutoff = np.maximum(2*noise, 2*np.median(residual, axis=1))
                weights = base*np.sqrt(np.minimum(1, cutoff[:, None]/np.maximum(residual, 1e-15)))
            feasible = s[:, -1] > 1e-9*s[:, 0]
            if joined:
                a, b = coef[:, 1], coef[:, 2]
                if self.mode == "turn":
                    feasible &= (a*b < 0)
                    feasible &= np.minimum(np.abs(a*t[:, 0]), np.abs(b*(1-t[:, 0]))) > 3*noise
                    # Both ends must point away from the same extremum.
                    end = matrix[:, [0, -1], :] @ coef[:, :, None]
                    feasible &= np.all((coef[:, :1]-end[:, :, 0])*np.sign(a[:, None]) > 3*noise, axis=1)
                else:
                    feasible &= np.abs(a-b) > 0.5*np.maximum(np.abs(a), np.abs(b))
                    feasible &= np.abs(a-b)*np.minimum(t[:, 0], 1-t[:, 0]) > 3*noise
            penalty = 1+(matrix.shape[2]+int(m > 1))/len(y)
            loss = np.mean(residual*base, axis=1)*penalty
            loss[~feasible] = np.inf
            i = int(loss.argmin())
            if loss[i] < scores[joined]:
                scores[joined] = float(loss[i])
                c = coef[i]*width
                c[0] += level
                knot = None if kind.startswith("poly") or kind == "reciprocal" else float(origin+span*t[i, 0])
                best[joined] = Curve(kind, origin, span, knot, scale, tuple(map(float, c)))

        for degree in range(5):
            consider(f"poly{degree}", [0])
        for scale in (.01, .03, .1, .2, .4, .8, 1.6):
            consider("reciprocal", [0], scale)
        centers = x[3:-3]
        for scale in (.06, .15, .35):
            consider("smooth", centers, scale)
            consider("rounded", centers, scale)
        if self.fixed is None:
            knots = np.sort(np.r_[centers, (centers[1:]+centers[:-1])/2])
        else:
            k = (self.fixed-origin)/span
            knots = [k] if x[3] <= k <= x[-4] else []
        consider("hinge", knots, joined=True)
        consider("quadratic", knots, joined=True)
        for scale in (.125, .25, .5, 1.0):
            consider("saturating_right", knots, scale, joined=True)
            consider("saturating_left", knots, scale, joined=True)
        return best


def fit_transition(training, *, mode="turn", fixed=None, max_fits=48_000):
    """Select a transition from training alone. Coordinates must be ordered."""
    rows = _rows(training, 16)
    search = _Search(mode, fixed, max_fits)
    result = dict(status="UNRESOLVED", mode=mode, fixed=fixed, folds=[])
    try:
        rival, joined = search.solve(rows)
        result["smooth"] = asdict(rival)
        if joined is None:
            return dict(result, reason="no_feasible_knot", fits=search.used)
        result["alternative"] = asdict(joined)
        for fold in range(4):
            test = np.arange(len(rows)) % 4 == fold
            test[[0, -1]] = False
            baseline, change = search.solve(rows[~test])
            if change is None:
                return dict(result, reason="unstable_geometry", fits=search.used)
            x, y = rows[test, :2].T
            result["folds"].append(dict(
                knot=change.knot,
                smooth_mae=float(np.mean(abs(baseline.predict(x)-y))),
                joined_mae=float(np.mean(abs(change.predict(x)-y)))))
    except _Limit:
        return dict(status="UNRESOLVED_BUDGET", fits=search.used, reason="fit_limit")

    folds = result["folds"]
    knots = [f["knot"] for f in folds] + [joined.knot]
    wins = sum(f["joined_mae"] < f["smooth_mae"] for f in folds)
    diff = np.median(np.diff(rows[:, 0]))
    smooth = sum(f["smooth_mae"] for f in folds)
    split = sum(f["joined_mae"] for f in folds)
    result.update(fits=search.used, knot_range=[min(knots), max(knots)], wins=wins)
    if max(knots)-min(knots) > 3*diff:
        return dict(result, reason="unstable_location")
    if wins < 3 or split >= 0.8*smooth:
        return dict(result, reason="weak_improvement")
    return dict(result, status="CANDIDATE", reason="training_selected", knot=joined.knot)


def predict(model, coordinates):
    """Use a frozen fit on its observed interval."""
    return Curve(**model).predict(coordinates)


def assess(training, holdout, **options):
    """Submit one frozen candidate. No alternative is selected on test labels."""
    start = process_time_ns(), monotonic_ns()
    rows, test = _rows(training, 16), _rows(holdout, 4)
    if (test[0, 0] <= rows[0, 0] or test[-1, 0] >= rows[-1, 0]
            or np.intersect1d(test[:, 0], rows[:, 0]).size):
        raise ValueError("use disjoint, interior evaluation coordinates")
    proposal = fit_transition(training, **options)
    report = dict(proposal=proposal, status=proposal["status"], reason=proposal["reason"],
                  frozen_digest=_digest(proposal), submission_count=0)
    if proposal["status"] == "CANDIDATE":
        x, y = test[:, :2].T
        predictions = predict(proposal["alternative"], x)
        errors = dict(joined=float(np.mean(abs(predictions-y))),
                      smooth=float(np.mean(abs(predict(proposal["smooth"], x)-y))),
                      interpolation=float(np.mean(abs(np.interp(x, *rows[:, :2].T)-y))))
        k = proposal["knot"]
        covered = np.count_nonzero(x < k) >= 2 and np.count_nonzero(x > k) >= 2
        close = errors["joined"] < max(3*np.median(test[:, 2]), 0.05*np.ptp(rows[:, 1]))
        improved = errors["joined"] < .9*errors["smooth"]
        report.update(mae=errors, predictions=predictions.tolist(), submission_count=1,
                      status="VALIDATED" if covered and close and improved else "VALIDATION_FAILED",
                      reason="held_out_gain" if covered and close and improved else "insufficient_support")
    report["digest"] = _digest([rows.tolist(), test.tolist(), options, report])
    report["cost"] = dict(fits=proposal["fits"], cpu_us=(process_time_ns()-start[0])//1000,
                          wall_us=(monotonic_ns()-start[1])//1000)
    return report


def replay(training, holdout, report, expected_digest, **options):
    """Verify a pinned result. Timing and system load are outside the digest."""
    try:
        fresh = assess(training, holdout, **options)
        return (fresh["digest"] == expected_digest and report["cost"]["fits"] == fresh["cost"]["fits"] and
                _digest({k: v for k, v in fresh.items() if k != "cost"}) ==
                _digest({k: v for k, v in report.items() if k != "cost"}))
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False
