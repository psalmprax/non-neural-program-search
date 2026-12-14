"""Induced integer inverses and exact reconstruction of their latent coordinates."""

from dataclasses import replace
from fractions import Fraction
from itertools import combinations_with_replacement
from math import comb, prod

from . import _inverse
from ._sparse import SparseLimitExceeded, SparseLimits
from .discovery import _execute, _integer
from .proposers import expression_text


def valid(coefficients):
    """Sufficient condition for strict increase on Nat, mirrored in Lean."""
    if (type(coefficients) not in (list, tuple) or not 3 <= len(coefficients) <= 8
            or any(type(c) is not int or abs(c) > 1_000_000 for c in coefficients)
            or coefficients[-1] <= 0):
        return False
    delta = [sum(comb(i, j)*c for i, c in enumerate(coefficients) if i > j)
             for j in range(len(coefficients)-1)]
    return delta[0] > 0 and min(delta) >= 0


def validate_options(options):
    if (type(options) is not dict or len(options) > 3 or set(options) - {"operators", "procedures", "decoder"}
            or options.get("decoder", "legacy") not in ("legacy", "bracket")
            or type(options.get("operators")) not in (tuple, list)
            or not 1 <= len(options["operators"]) <= 16
            or not all(valid(c) for c in options["operators"])):
        raise ValueError("expected bounded monotone integer operators")
    if "procedures" in options:
        _inverse.bound_options({"procedures": options["procedures"]})


def evaluate(coefficients, x, check):
    y = 0
    for c in reversed(coefficients):
        y = check(check(y*x) + c)
    return y


class Exhausted(Exception):
    pass


class Meter:
    def __init__(self, budget):
        self.used, self.cap = 0, budget.domain_work
        self.limits = SparseLimits(min(budget.max_bits, 4096), budget.max_coordinate)
        self.check = self.limits.check

    def charge(self):
        if self.used >= self.cap:
            raise Exhausted
        self.used += 1


def fit(rows, labels, meter):
    """Require full rank, two surplus equations, and an exact integral solution."""
    width = len(rows[0])
    if len(rows) < width+2:
        return None
    check = meter.check
    matrix = [[Fraction(check(v)) for v in (*row, y)] for row, y in zip(rows, labels, strict=True)]
    for i in range(width):
        pivot = next((j for j in range(i, len(matrix)) if matrix[j][i]), None)
        if pivot is None:
            return None
        meter.charge()
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        unit = [check(v/matrix[i][i]) for v in matrix[i]]
        matrix[i] = unit
        for j, row in enumerate(matrix):
            if i != j and row[i]:
                meter.charge()
                matrix[j] = [check(v - check(row[i]*u)) for v, u in zip(row, unit)]
    if (any(row[-1] for row in matrix[width:])
            or any(row[-1].denominator != 1 for row in matrix[:width])):
        return None
    return tuple(int(row[-1]) for row in matrix[:width])


def _decode(coefficients, y, meter):
    """Exact partial inverse. Never accept a nearest integer or an extrapolation."""
    lo, hi = 0, 1
    while True:
        meter.charge()
        v = evaluate(coefficients, hi, meter.check)
        if v >= y:
            break
        lo, hi = hi+1, meter.check(2*hi)
    while lo <= hi:
        meter.charge()
        t = (lo+hi)//2
        value = evaluate(coefficients, t, meter.check)
        if value == y:
            return t
        if value < y:
            lo = t+1
        else:
            hi = t-1
    return None


def _root_hint(n, degree, meter):
    """Integer Newton iteration; exact floor root, no floating-point hint."""
    if n <= 1:
        return n
    x = 1 << ((n.bit_length()+degree-1)//degree)
    while True:
        meter.charge()
        q = ((degree-1)*x + n//meter.check(x**(degree-1)))//degree
        if q >= x:
            return x
        x = q


def _decode_bracket(coefficients, y, meter):
    """Leading-term root hint; exact monotone bracketing and equality check.

    Only used with the same monotonicity precondition as the legacy decoder.
    Root iterations and every forward probe debit the work budget.
    """
    if y <= coefficients[0]:
        meter.charge()
        return 0 if y == coefficients[0] else None
    d = len(coefficients)-1
    guess = meter.check(_root_hint((y-coefficients[0])//coefficients[-1],d,meter))

    def probe(t):
        meter.charge()
        return evaluate(coefficients, meter.check(t), meter.check)

    v = probe(guess)
    if v == y:
        return guess
    step = 1
    if v < y:
        lo = guess+1
        while True:
            hi = guess+step
            value = probe(hi)
            if value == y:
                return hi
            if value > y:
                hi -= 1
                break
            lo,step = hi+1,step*2
    else:
        hi = guess-1
        while True:
            lo = max(0,guess-step)
            value = probe(lo)
            if value == y:
                return lo
            if value < y:
                lo += 1
                break
            if lo == 0:
                return None
            hi,step = lo-1,step*2
    while lo <= hi:
        t = (lo+hi)//2
        value = probe(t)
        if value == y:
            return t
        if value < y:
            lo = t+1
        else:
            hi = t-1
    return None


def _coordinate(names, terms, weights):
    expr = None
    for term, c in zip(terms, weights, strict=True):
        if not c:
            continue
        piece = ("const", c)
        for i in term:
            var = ("var", names[i])
            piece = var if piece == ("const", 1) else ("mul", piece, var)
        expr = piece if expr is None else ("add", expr, piece)
    return expr


def _recover(problem, points, decoded, max_degree, meter):
    # Generate only the design being fitted. The encoded polynomial can have
    # far more terms and a higher degree than the latent coordinate.
    terms = [()]
    for degree in range(1, min(2, max_degree)+1):
        terms.extend(combinations_with_replacement(range(len(points[0])), degree))
        if len(terms)+2 > len(points):
            break
        matrix = []
        for point in points:
            meter.charge()
            matrix.append([meter.check(prod(point[i] for i in t)) for t in terms])
        weights = fit(matrix, decoded, meter)
        if weights and any(weights[1:]):
            return _coordinate(problem.variable_names, terms, weights)
    return None


def _degree(node):
    if node[0] in ("var", "const"):
        return int(node[0] == "var")
    a, b = _degree(node[1]), _degree(node[2])
    return a+b if node[0] == "mul" else max(a, b)


def _search(problem, budget, options, meter):
    names = problem.variable_names
    if not 1 <= len(names) <= 4 or not 6 <= len(problem.train_x) <= 64:
        raise ValueError("expected 1–4 variables and 6–64 rows")
    xs = [tuple(meter.check(_integer(r[n])) for n in names) for r in problem.train_x]
    if len(set(xs)) != len(xs):
        raise ValueError("repeated input")
    if any(abs(x) > budget.max_coordinate for point in xs for x in point):
        raise SparseLimitExceeded
    ys = [meter.check(_integer(y)) for y in problem.train_y]
    remaining = budget.transfer_attempts
    for index, coefficients in enumerate(options["operators"]):
        if not remaining:
            break
        remaining -= 1
        if len(coefficients)-1 > budget.max_degree:
            continue
        decoded = []
        for y in ys:
            decoder = _decode_bracket if options.get("decoder") == "bracket" else _decode
            q = decoder(coefficients, y, meter)
            if q is None:
                break
            decoded.append(q)
        if len(decoded) != len(ys):
            continue
        degree = budget.max_degree//(len(coefficients)-1)
        coordinate = _recover(problem, xs, decoded, degree, meter)
        procedure = None
        if not coordinate and remaining and options.get("procedures"):
            # Invoke prior RDTE II procedures on the decoded observations.
            # Both levels debit the same attempt and work allowances.
            if meter.used == meter.cap:
                raise Exhausted
            cap = replace(budget, transfer_attempts=remaining, domain_work=meter.cap-meter.used)
            result = _inverse.propose(replace(problem, train_y=tuple(decoded)), cap,
                                      dict(procedures=options["procedures"], expand=False, depth=4))
            trace = dict(result["trace"])
            meter.used += trace["inverse_work"]
            remaining -= trace["inverse_transfers"]
            if result["status"] == "UNRESOLVED_BUDGET":
                raise Exhausted
            if result["status"] == "RESOURCE_LIMIT":
                raise SparseLimitExceeded
            if result["candidate"] and _degree(result["candidate"]["program"]) <= degree:
                coordinate = result["candidate"]["program"]
                procedure = result["candidate"]["parameters"]
        if not coordinate:
            continue
        program = ("const", coefficients[-1])
        for c in reversed(coefficients[:-1]):
            program = ("mul", program, coordinate)
            if c:
                program = ("add", program, ("const", c))
        meter.charge()
        if not all(_execute(program, r, meter.limits) == y for r, y in zip(problem.train_x, ys)):
            raise ValueError("invalid forward reconstruction")
        return dict(strategy="operator", family="induced_inverse", program=program,
                    formula=expression_text(program), work_bound=meter.used,
                    parameters=dict(index=index, coefficients=coefficients,
                                    coordinate=coordinate, procedure=procedure))
    return None


def propose(problem, budget, options):
    validate_options(options)
    meter = Meter(budget)
    candidate = None
    try:
        candidate = _search(problem, budget, options, meter)
        status = "CANDIDATE" if candidate else "NO_FIT"
    except Exhausted:
        status = "UNRESOLVED_BUDGET"
    except SparseLimitExceeded:
        status = "RESOURCE_LIMIT"
    return dict(status=status, candidate=candidate, measurements=[],
                trace=[["operator_work", meter.used], ["operator", status]])
