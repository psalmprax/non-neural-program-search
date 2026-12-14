"""Cross-validated scientific models, with training-only imputation and scale."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import islice
from math import fsum, isfinite, isnan, sqrt
from numbers import Real
from random import Random
from statistics import stdev
from sys import float_info
from typing import Mapping

from ._ranking import validate_rule
from ._scientific import ScientificModel, fit_models
from .proposers import DiscoveryProblem, evaluate_expression, expression_text


def compose(data, names, *, slots, max_features, max_depth, ranking):
    """Load numerical feature machinery only for actual composition fitting."""
    from ._composition import compose as fit_components

    return fit_components(data, names, slots=slots, max_features=max_features,
                          max_depth=max_depth, ranking=ranking)


def _units(values):
    if not isinstance(values, (Mapping, tuple, list)):
        raise ValueError("units must be name/unit pairs")
    pairs = tuple(values.items() if isinstance(values, Mapping) else values)
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or
           not all(isinstance(s, str) and s.strip() == s and s for s in p) for p in pairs):
        raise ValueError("units must be name/unit pairs")
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate unit declaration")
    return tuple(sorted(dict(pairs).items()))


@dataclass(frozen=True)
class ScienceOptions:
    """max_models is per fold, plus one final refit. Unit '1' is dimensionless."""

    folds: int = 5
    seed: int = 0
    max_models: int = 17
    units: tuple[tuple[str, str], ...] = ()
    invent: bool = True
    max_features: int = 384
    max_depth: int = 3
    ranking: str | tuple[str, ...] = "hybrid"

    @property
    def composition_slots(self):
        # Keep the first seven ordinary candidates, including the initial
        # polynomial, rational and trigonometric models.
        return min(3, max(0, self.max_models - 7)) if self.invent else 0

    def __post_init__(self):
        if (type(self.folds) is not int or not 2 <= self.folds <= 10
                or type(self.seed) is not int or type(self.max_models) is not int
                or not 1 <= self.max_models <= 128):
            raise ValueError("expected 2–10 folds, integer seed and 1–128 models")
        if (type(self.invent) is not bool or type(self.max_features) is not int
                or not 1 <= self.max_features <= 1024 or type(self.max_depth) is not int
                or not 1 <= self.max_depth <= 5):
            raise ValueError("expected boolean invent, 1–1024 features and depth 1–5")
        if type(self.ranking) is not str or self.ranking not in ("linear", "hybrid"):
            object.__setattr__(self, "ranking", validate_rule(self.ranking))
        object.__setattr__(self, "units", _units(self.units))


def _number(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("expected a finite measurement or a missing value")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError("unrepresentable measurement") from exc
    if isnan(value):
        return None
    if not isfinite(value):
        raise ValueError("expected a finite measurement or a missing value")
    return value


def prepare_science(problem_id, variable_names, rows, targets, *, target_name="y", units=None):
    """Drop unlabelled rows and preserve missing input positions for fit_science.

    Omitted inputs, None and NaN are missing. Zero placeholders are never
    used in a fit. Pass the original row to predict for training-median imputation.
    """
    names = tuple(variable_names)
    xs, ys, missing = [], [], []
    for row, y in zip(rows, targets, strict=True):
        if not isinstance(row, Mapping) or set(row).difference(names):
            raise ValueError("unexpected inputs")
        y = _number(y)
        if y is None:
            continue
        x = {}
        for n in names:
            v = _number(row.get(n))
            if v is None:
                missing.append((len(xs), n))
                v = 0.0
            x[n] = v
        xs.append(x)
        ys.append(y)
    return DiscoveryProblem(problem_id, names, tuple(xs), tuple(ys), target_name,
                            {"missing": missing, "units": dict(_units(units or ()))})


def _median(values):
    # Halve before adding so the midpoint of finite extremes stays finite.
    points = sorted(values)
    i = len(points) // 2
    return points[i] if len(points) % 2 else points[i-1]/2 + points[i]/2


def _fill(row, centers):
    if not isinstance(row, Mapping) or set(row).difference(centers):
        raise ValueError("unexpected inputs")
    return {n: center if (v := _number(row.get(n))) is None else v
            for n, center in centers.items()}


@dataclass(frozen=True)
class ScienceFit:
    model: ScientificModel
    cv_error: float
    units: tuple
    target: str
    bounds: tuple
    axis: str
    scales: tuple
    transferred: bool
    terms: tuple = ()
    features_screened: int = 0

    @property
    def family(self):
        return self.model.family

    @property
    def formula(self):
        return self.model.formula

    def check_units(self, problem):
        if (problem.variable_names != tuple(b[0] for b in self.bounds)
                or self.target != problem.target_name
                or _units(problem.metadata.get("units", ())) != self.units):
            raise ValueError("incompatible schema or units")
        if problem.metadata.get("missing"):
            raise ValueError("evaluation splits require complete observations")

    def _row(self, row):
        return _fill(row, {n: c for n, c, _, _ in self.bounds})

    def predict(self, row):
        try:
            return self.model.predict(self._row(row))
        except ArithmeticError as exc:
            raise ValueError("nonfinite projection") from exc

    def scale(self, row):
        """Training-only local absolute error for normalized conformal scores."""
        x = self._row(row)[self.axis]
        return min(self.scales, key=lambda p: abs(p[0] - x))[1]

    def warnings(self, row):
        filled = self._row(row)
        flags = []
        for n, _, lo, hi in self.bounds:
            if _number(row.get(n)) is None:
                flags.append(f"IMPUTED:{n}")
            elif not lo <= filled[n] <= hi:
                flags.append(f"EXTRAPOLATION:{n}")
        return tuple(flags)


def _models(train, limit, units):
    # Polynomial and rational features are dimensionless after centering
    # and dividing by spans. Their coefficients carry the output unit.
    names = train.variable_names
    raw = tuple(n for n in names if units.get(n, "1") == "1")
    if raw == names:
        yield from fit_models(train, max_models=limit)
        return
    split = max(2, limit // 2) if raw else limit
    for m in fit_models(train, max_models=min(split, limit)):
        yield m if m and m.family in ("polynomial", "rational") else None
    if raw and split < limit:
        inputs = tuple({n: x[n] for n in raw} for x in train.train_x)
        sub = DiscoveryProblem(train.problem_id, raw, inputs, train.train_y, train.target_name)
        yield from fit_models(sub, max_models=limit - split)


def _dimension(expr, units):
    """Canonical product of input units, or None for an invalid sum."""
    op = expr[0]
    if op == "const":
        return ()
    if op == "var":
        unit = units.get(expr[1], "1")
        return () if unit == "1" else (unit,)
    left, right = (_dimension(side, units) for side in expr[1:])
    if left is None or right is None:
        return None
    if op == "mul":
        return tuple(sorted(left + right))
    return left if op in ("add", "sub") and left == right else None


def _candidates(data, limit, units, projections):
    per_op = limit // (2 * len(projections)) if projections else 0
    for model in _models(data, limit - per_op * len(projections), units):
        yield model, False
    for operation, dimension in projections:
        key = expression_text(operation)
        try:
            rows = tuple({key: evaluate_expression(operation, row)} for row in data.train_x)
            projected = DiscoveryProblem(data.problem_id, (key,), rows, data.train_y, data.target_name)
        except (ArithmeticError, ValueError):
            # Preserve slot alignment even if only one fold overflows.
            yield from [(None, True)] * per_op
            continue
        models = tuple(_models(projected, per_op, {key: dimension} if dimension else {}))
        for model in models:
            if model is not None:
                def predict(row, fit=model, name=key, op=operation):
                    return fit.predict({name: evaluate_expression(op, row)})
                model = ScientificModel(model.family, model.formula, model.complexity + 1, predict)
            yield model, True
        yield from [(None, True)] * (per_op - len(models))


def _spread(rows, residuals, floor):
    # Choose the axis with the largest robust variation in local error.
    # A small global contribution keeps sparse bins from collapsing.
    baseline = max(_median(residuals), floor)
    bins = max(1, min(8, len(rows) // 8))
    axis, scales, contrast = next(iter(rows[0])), ((0.0, baseline),), 1.5
    for name in rows[0]:
        indices = sorted(range(len(rows)), key=lambda i: rows[i][name])
        local = []
        for k in range(bins):
            group = indices[k*len(rows)//bins:(k+1)*len(rows)//bins]
            center = _median(rows[i][name] for i in group)
            weight = 2 / (len(group) + 2)
            scale = (1 - weight)*_median(residuals[i] for i in group) + weight*baseline
            local.append((center, max(scale, floor)))
        values = [s for _, s in local]
        ratio = max(values) / min(values)
        if ratio > contrast and len({x for x, _ in local}) == bins:
            axis, scales, contrast = name, tuple(local), ratio
    return axis, scales


def fit_science(problem: DiscoveryProblem, options: ScienceOptions = ScienceOptions(), *,
                library=None, transfer_attempts=0) -> ScienceFit | None:
    """Group duplicate inputs into one fold. Select the simplest candidate
    within one standard error of the lowest robust cross-validation loss.
    Each composition slot scores a fixed learning rule (one, two or three
    terms). Its expression is learned independently on every training fold.
    Set invent=False to reproduce the original fixed model schedule.
    """
    names, y = problem.variable_names, problem.train_y
    if len(names) > 64 or len(y) > 4096:
        raise ValueError("at most 64 variables and 4096 observations")
    declared = _units(problem.metadata.get("units", ()))
    units = options.units or declared
    if ((declared and declared != units)
            or (units and set(dict(units)) != {*names, problem.target_name})):
        raise ValueError("unit declarations must match all inputs and target")
    if type(transfer_attempts) is not int or transfer_attempts < 0:
        raise ValueError("transfer_attempts must be a nonnegative integer")
    projections = []
    count = min(options.max_models // 10, transfer_attempts)
    if library is not None and count:
        for operation in islice(library._instances(names), count):
            dimension = _dimension(operation, dict(units))
            if dimension is not None:
                projections.append((operation, dimension))
    raw = [dict(x) for x in problem.train_x]
    for i, name in problem.metadata.get("missing", ()):
        if type(i) is not int or not 0 <= i < len(y) or name not in names:
            raise ValueError("invalid missing data mask")
        raw[i][name] = None

    keys = [tuple(row[n] for n in names) for row in raw]
    unique = list(dict.fromkeys(keys))
    if len(unique) < options.folds:
        return None
    Random(options.seed).shuffle(unique)
    fold = {k: i % options.folds for i, k in enumerate(unique)}
    groups = [[] for _ in range(options.folds)]
    for i, key in enumerate(keys):
        groups[fold[key]].append(i)
    residuals = [[None]*len(y) for _ in range(options.max_models)]
    dimensionless = tuple(n for n in names if dict(units).get(n, "1") == "1")
    slots = options.composition_slots if dimensionless else 0
    base = options.max_models - slots
    screened = 0
    for k in range(options.folds + 1):
        ids = [i for i, key in enumerate(keys) if fold[key] != k]
        columns = {n: [raw[i][n] for i in ids if raw[i][n] is not None] for n in names}
        if not all(columns.values()):
            return None
        centers = {n: _median(v) for n, v in columns.items()}
        rows = tuple(_fill(row, centers) for row in raw)
        data = DiscoveryProblem(problem.problem_id, names, tuple(rows[i] for i in ids),
                                tuple(y[i] for i in ids), problem.target_name)
        candidates = list(_candidates(data, base, dict(units), projections))
        candidates.extend([(None, False)] * (base - len(candidates)))
        if slots:
            invented, count = compose(data, dimensionless, slots=slots,
                                      max_features=options.max_features, max_depth=options.max_depth,
                                      ranking=options.ranking)
            screened += count
            candidates.extend((model, False) for model, _ in invented)
        if k == options.folds:
            break
        for slot, (m, _) in enumerate(candidates):
            if m is None:
                continue
            try:
                for i in groups[k]:
                    residuals[slot][i] = abs(m.predict(rows[i]) - y[i])
            except (ArithmeticError, ValueError):
                continue

    ranked = []
    # Keep complexity decisions and local scales independent of the target unit.
    floor = max(float_info.min, _median(map(abs, y))*1e-14)
    for slot, (m, _) in enumerate(candidates):
        errors = residuals[slot]
        if m is None or any(e is None or not isfinite(e) for e in errors):
            continue
        cap = 4*max(floor, _median(errors))
        try:
            losses = [fsum(min(errors[i], cap)/len(g) for i in g) for g in groups]
            loss = fsum(v/len(groups) for v in losses)
        except OverflowError:
            continue
        ranked.append((loss, m.complexity, slot, stdev(losses)/sqrt(len(groups))))
    if not ranked:
        return None
    best, _, _, uncertainty = min(ranked)
    loss, _, slot, _ = min((r for r in ranked if r[0] <= best + max(floor, uncertainty)),
                            key=lambda r: (r[1], r[0], r[2]))
    bounds = tuple((n, centers[n], min(v), max(v)) for n, v in columns.items())
    axis, scales = _spread(rows, residuals[slot], floor)
    selected, transferred = candidates[slot]
    terms = invented[slot - base][1] if slot >= base else ()
    return ScienceFit(selected, loss, units, problem.target_name, bounds, axis, scales,
                      transferred, terms, screened)
