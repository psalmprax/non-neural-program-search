"""Bounded, training-only numerical candidates for scientific discovery."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations_with_replacement
from math import cos, exp, fsum, isfinite, sin
from typing import Callable, Iterator, Mapping

from .proposers import DiscoveryProblem


@dataclass(frozen=True)
class ScientificModel:
    family: str
    formula: str
    complexity: int
    predict: Callable[[Mapping[str, float]], float]


def _least_squares(design, y, split):
    """Four Huber reweighting steps, including denominator correction for ratios."""
    import numpy as np

    scales = np.max(np.abs(design), axis=0)
    if np.any(scales == 0):
        raise ValueError("unidentifiable feature")
    matrix = design / scales
    weight = np.ones(len(y))
    for step in range(5):
        solution, _, rank, _ = np.linalg.lstsq(
            matrix * weight[:, None], y * weight, rcond=1e-10)
        if rank != matrix.shape[1]:
            raise ValueError("rank deficient fit")
        coeff = solution / scales
        residual = matrix @ solution - y
        if step == 4 or np.max(np.abs(residual)) <= 1e-13:
            break
        # The linearized rational residual equals the prediction error times Q.
        denominator = 1.0
        if split < len(coeff):
            denominator = np.maximum(0.01, np.abs(1 + design[:, 1:split] @ coeff[split:]))
        error = residual / denominator
        cutoff = max(1e-13, 2 * np.median(np.abs(error - np.median(error))))
        weight = np.sqrt(cutoff / np.maximum(cutoff, np.abs(error))) / denominator
    return coeff


def _fit(problem, y, scale, names, family, parameter):
    import numpy as np

    n = len(names)
    width = {"polynomial": 1 + n + (n*(n+1)//2 if parameter == 2 else 0),
             "rational": 1 + 2*parameter, "sin": 3, "exp": 2}[family]
    if width > min(len(y), 128):
        return None

    if family in ("sin", "exp"):
        phase = f"{parameter}*{names[0]}"
        labels = [f"exp({phase})"] if family == "exp" else [f"sin({phase})", f"cos({phase})"]

        def features(row):
            a = parameter * row[names[0]]
            return [exp(a)] if family == "exp" else [sin(a), cos(a)]
    else:
        # Keep polynomial coordinates near unity even for large physical offsets.
        offsets, spans, labels = [], [], []
        for name in names:
            lo = min(row[name] for row in problem.train_x)
            hi = max(row[name] for row in problem.train_x)
            center = lo / 2 + hi / 2
            span = max(hi - center, center - lo)
            if span == 0:
                return None
            offsets.append(center)
            spans.append(span)
            labels.append(f"(({name}-({center!r}))/{span!r})")
        pairs = tuple(combinations_with_replacement(range(n), 2)) if parameter == 2 else ()
        labels.extend(f"{labels[i]}*{labels[j]}" for i, j in pairs)

        def features(row):
            z = [(row[key] - off) / span for key, off, span in zip(names, offsets, spans)]
            return z + [z[i]*z[j] for i, j in pairs]

    design = np.array([[1.0, *features(row)] for row in problem.train_x])
    split = design.shape[1]
    if family == "rational":
        design = np.column_stack((design, -y[:, None] * design[:, 1:]))
    if not np.isfinite(design).all():
        return None
    coeff = _least_squares(design, y, split)
    coeff[:split] *= scale
    if not np.isfinite(coeff).all():
        return None
    numerator, denominator = tuple(map(float, coeff[:split])), tuple(map(float, coeff[split:]))

    if denominator:
        # Check the whole training interval, including zeros between observations.
        linear = denominator[0]
        quadratic = denominator[1] if len(denominator) == 2 else 0
        minimum = 1 + quadratic - abs(linear)
        if quadratic > 0 and abs(linear) < 2 * quadratic:
            minimum = 1 - (linear / (4 * quadratic)) * linear
        if minimum <= 1e-7:
            return None

    def predict(row):
        try:
            values = features(row)
            a = fsum(c*v for c, v in zip(numerator, [1.0, *values]))
            terms = [c*v for c, v in zip(denominator, values)]
            b = fsum([1.0, *terms])
            if abs(b) > 1e-9 * (1 + fsum(map(abs, terms))) and isfinite(a / b):
                return a / b
        except (OverflowError, FloatingPointError):
            pass
        raise ValueError("nonfinite prediction or near a pole")

    def expression(weights):
        return repr(weights[0]) + "".join(f"{c:+}*{term}" for c, term in zip(weights[1:], labels))

    formula = expression(numerator)
    if denominator:
        formula = f"({formula})/({expression((1.0, *denominator))})"
    return ScientificModel(family, formula, len(coeff), predict)


def fit_models(problem: DiscoveryProblem, *, max_models: int) -> Iterator[ScientificModel | None]:
    """Yield one entry per attempted family and parameter, including failed fits."""
    import numpy as np

    if type(max_models) is not int or max_models < 0:
        raise ValueError("max_models must be a nonnegative integer")
    names = problem.variable_names
    if len(names) > 64 or len(problem.train_y) > 4096:
        raise ValueError("scientific fitting supports up to 64 variables and 4096 rows")
    y = np.asarray(problem.train_y)
    scale = float(np.max(np.abs(y))) or 1.0
    y = y / scale
    plans = [("polynomial", 1), ("polynomial", 2), ("rational", 1),
             ("sin", 1), ("exp", 1), ("rational", 2), ("sin", 2), ("exp", -1),
             ("sin", 0.5), ("exp", 0.5), ("exp", -0.5), ("sin", 1.5),
             ("sin", 3), ("exp", 0.25), ("exp", -0.25), ("exp", 2), ("exp", -2)]
    # Give each family a turn before spending the budget on one family
    # across every input. Try alternative rates after the first pass.
    schedule = [(names, *spec) for spec in plans[:2]]
    for group in (plans[2:5], plans[5:8], plans[8:]):
        schedule.extend(((name,), *spec) for name in names for spec in group)
    for inputs, family, parameter in schedule[:max_models]:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            try:
                candidate = _fit(problem, y, scale, inputs, family, parameter)
            except (ArithmeticError, ValueError, np.linalg.LinAlgError):
                candidate = None
        yield candidate
