"""Generate and freeze competing response curves for a susceptibility sweep.

These are phenomenological models. Predictive agreement cannot identify a
microscopic mediator. Temperatures and offsets are expressed in millikelvin.
"""

from time import monotonic_ns, process_time_ns

import numpy as np

from .hidden_structure import _digest, _rows, fit_transition, predict


def _feature(t, theta, gap, knot, exponent):
    # All extensions reduce to the same reciprocal baseline when disabled.
    weight = 1 if not gap else np.exp(-gap/t)
    if knot is not None:
        weight = np.minimum(t/knot, 1.0)**exponent
    return weight/(t+theta)


def response(model, temperatures):
    t = np.asarray(temperatures, dtype=float)
    if not np.all(np.isfinite(t)) or np.any(t <= 0):
        raise ValueError("absolute temperatures must be positive")
    return model["background"] + model["amplitude"] * _feature(
        t, model["theta"], model["gap"], model["knot"], model["exponent"])


def _models(t, y, error, knot):
    """Fit linear nuisance terms and score a finite set of nonlinear hypotheses."""
    trials, best = 0, {}
    weights = np.clip(np.median(error)/error, 0.5, 2)**2
    weights /= weights.sum()
    average = weights @ y
    scale = np.median(t)
    shapes = [("reciprocal", 0.0, None, 0.0)]
    shapes.extend(("activated", float(gap), None, 0.0)
                  for gap in scale*np.geomspace(.01, 2, 20))
    if knot is not None:
        shapes.extend(("suppressed", 0.0, knot, float(p)) for p in np.geomspace(.0625, 4, 25))
    for theta in np.r_[0, scale*np.geomspace(.005, 3, 32)]:
        for family, gap, cut, exponent in shapes:
            trials += 1
            x = _feature(t, theta, gap, cut, exponent)
            mean = weights @ x
            centered = x-mean
            variance = weights @ centered**2
            if variance <= 1e-14 * (weights @ x**2):
                continue
            amplitude = (weights @ (centered*(y-average)))/variance
            if amplitude <= 0:
                continue
            residual = y-average-amplitude*centered
            # Analytic leave-one-out error for the intercept and amplitude
            # conditional on the shape, knot and training weights.
            leverage = weights * (1+centered**2/variance)
            if np.max(leverage) >= 1-1e-8:
                continue
            score = float(np.mean(abs(residual/(1-leverage))))
            if score < best.get(family, {}).get("score", float("inf")):
                best[family] = dict(family=family, theta=float(theta), gap=gap, exponent=exponent,
                                    knot=cut, amplitude=float(amplitude),
                                    background=float(average-amplitude*mean), score=score)
    return best, trials


def propose_response(training):
    rows = _rows(training, 16)
    if rows[0, 0] <= 0:
        raise ValueError("absolute temperatures must be positive")
    change = fit_transition(training)
    models, trials = _models(*rows.T, change.get("knot"))
    winner = min(models, key=lambda k: models[k]["score"]) if models else None
    return dict(models=models, selected=winner, transition=change, trials=trials,
                range=rows[[0, -1], 0].tolist(), training_digest=_digest(rows.tolist()))


def suggest_measurement(proposal, offers):
    """Rank (temperature, uncertainty, cost) by weakest pairwise separation."""
    if not 1 <= len(offers) <= 512:
        raise ValueError("expected 1–512 offers")
    lo, hi = proposal["range"]
    table = np.asarray(offers, dtype=float)
    if (table.shape != (len(offers), 3) or not np.isfinite(table).all()
            or np.any(table[:, 1:] <= 0) or np.any((table[:, 0] < lo) | (table[:, 0] > hi))):
        raise ValueError("invalid measurement offer")
    if len(proposal["models"]) < 2:
        return None
    t, noise, cost = table.T
    outputs = np.sort([response(m, t) for m in proposal["models"].values()], axis=0)
    # Treat fitted model error as a floor. A precise sensor alone does
    # not make an inaccurate model a precise discriminator.
    floor = max(m.get("score", 0.0) for m in proposal["models"].values())
    separation = np.diff(outputs, axis=0).min(axis=0)/np.maximum(noise, floor)
    utility = separation**2/cost
    if not np.isfinite(utility).all():
        raise ValueError("unrepresentable measurement utility")
    i = int(utility.argmax())
    if not utility[i]:
        return None
    return dict(temperature=float(t[i]), separation=float(separation[i]), utility=float(utility[i]))


def transfer(training, evaluation):
    """Compare two whole traces on common support without target-side refitting."""
    start = process_time_ns(), monotonic_ns()
    proposal = propose_response(training)
    source, target = _rows(training, 16), _rows(evaluation, 4)
    if np.array_equal(source[:, :2], target[:, :2]):
        raise ValueError("duplicate response trace")
    lo, hi = proposal["range"]
    overlap = target[(target[:, 0] >= lo) & (target[:, 0] <= hi)]
    if len(overlap) < 4:
        raise ValueError("insufficient common support")
    x, y = overlap[:, :2].T
    curves = {k: response(v, x) for k, v in proposal["models"].items()}
    curves["interpolation"] = np.interp(x, *source[:, :2].T)
    transition = proposal["transition"]
    curves["smooth"] = predict(transition["smooth"], x)
    if transition["status"] == "CANDIDATE":
        curves["joined"] = predict(transition["alternative"], x)
    errors = {k: float(np.mean(abs(v-y))) for k, v in curves.items()}
    chosen = proposal["selected"]
    gain = (chosen is not None and chosen != "reciprocal" and "reciprocal" in errors
            and errors[chosen] < errors["reciprocal"])
    report = dict(proposal=proposal, frozen_digest=_digest(proposal), mae=errors,
                  scored=len(x), improves_reciprocal=gain, evaluation_digest=_digest(target.tolist()))
    report["digest"] = _digest(report)
    report["cost"] = dict(cpu_us=(process_time_ns()-start[0])//1000, wall_us=(monotonic_ns()-start[1])//1000)
    return report
