"""Cold and calibrated comparisons. Callers meter isolation and setup."""

from bisect import bisect_left
from math import comb, isfinite

from scientia_x.axiom_obstruction import Exhausted, Work
from scientia_x.axiom_relations import CAP, MAX_DEGREE, evaluate, fit, monomials
from scientia_x.discovery import _integer


GP_SETTINGS = dict(population_size=128, generations=8, tournament_size=5,
                   random_state=42137, init_depth=(1, 3), n_jobs=1,
                   function_set=("add", "sub", "mul", "div", "sin", "cos", "abs"))


def _tables(training, inputs):
    names = training.variable_names
    if not 2 <= len(names) <= 3 or max(len(training.train_x), len(inputs)) > 64:
        raise ValueError("expected two or three columns and at most 64 rows per split")

    def values(rows):
        return [tuple(_integer(row[n]) for n in names) for row in rows]

    return values(training.train_x), list(map(_integer, training.train_y)), values(inputs)


def _fit(rows, maximum=MAX_DEGREE):
    """Fit the lowest uniquely identifiable total degree by rational elimination."""
    width = len(rows[0][0])
    work = Work(CAP)
    for degree in range(maximum + 1):
        if comb(width + degree, width) > len(rows):
            break
        try:
            status, coefficients = fit(rows, degree, work)
        except Exhausted:
            return None
        if status == "AMBIGUOUS":
            # The dependent columns remain dependent at every higher degree.
            return None
        if status == "CONSISTENT":
            return coefficients, monomials(width, degree)
    return None


def _predict(model, points):
    predictions = [evaluate(*model, row) for row in points]
    if any(y.denominator != 1 for y in predictions):
        return None
    return [y.numerator for y in predictions]


def dense(training, inputs):
    xs, ys, points = _tables(training, inputs)
    model = _fit(tuple(zip(xs, ys)))
    return _predict(model, points) if model else None


def compile_tables(demos, limit=1024):
    """Interpolate independently and keep exact, increasing finite codebooks."""
    if type(limit) is not int or not 1 <= limit <= 1024:
        raise ValueError("table limit must be in 1..1024")
    tables = []
    for demo in demos:
        if len(demo.variable_names) != 1 or len(demo.train_x) > 64:
            raise ValueError("expected univariate demonstrations with at most 64 rows")
        name, = demo.variable_names
        rows = tuple(((_integer(x[name]),), _integer(y)) for x, y in zip(demo.train_x, demo.train_y))
        model = _fit(rows, 7)
        if not model or len(model[0]) < 3:
            continue
        values = _predict(model, ((x,) for x in range(limit+1)))
        if values and all(a < b for a, b in zip(values, values[1:])):
            tables.append(values)
    return tables


def lookup_dense(training, inputs, tables):
    """Decode by binary lookup, apply the dense baseline and re-encode."""
    xs, ys, points = _tables(training, inputs)
    for table in tables:
        indices = [bisect_left(table, y) for y in ys]
        if any(i == len(table) or table[i] != y for i, y in zip(indices, ys)):
            continue
        model = _fit(tuple(zip(xs, indices)))
        if model:
            # Freeze the first exact training fit before predicting any inputs.
            latent = _predict(model, points)
            if latent is None or any(i < 0 or i >= len(table) for i in latent):
                return None
            return [table[i] for i in latent]
    return None


def gp_setup():
    """Optionally load before forking so dependency startup is charged once."""
    from gplearn.genetic import SymbolicRegressor

    return SymbolicRegressor


def gp(training, inputs):
    """Use a single fixed genetic search. Require exact agreement on training."""
    xs, ys, points = _tables(training, inputs)
    estimator = gp_setup()(**GP_SETTINGS)
    estimator.fit(xs, ys)
    if estimator.predict(xs).tolist() != ys:
        return None
    predictions = estimator.predict(points).tolist()
    return predictions if all(map(isfinite, predictions)) else None
