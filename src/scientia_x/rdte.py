"""Exact representation discovery for small integer polynomial systems.

A coordinate t = sum(v_i * x_i**p) is inferred from axis restrictions.
Mixed measurements can refute the inferred model. A successful fit certifies
consistency on those rows, not a global law for an unknown oracle.
"""

from __future__ import annotations

import re
from fractions import Fraction
from itertools import combinations, islice, product, zip_longest
from math import isqrt, lcm

from ._coordinate_edits import EDITS, variants
from ._sparse import SparseLimitExceeded, SparseLimits
from .axiom_quotient import canonical
from .discovery import _execute, _integer
from .proposers import _tuple_tree, expression_complexity, expression_text


def design(width):
    """Origin, three probes per axis and two mixed probes."""
    if type(width) is not int or not 1 <= width <= 16:
        raise ValueError("expected 1–16 axes")
    axes = tuple(tuple(d if i == j else 0 for j in range(width))
                 for i in range(width) for d in (1, 2, 3))
    # Give every axis a value outside 0..3. If only one input matters,
    # repeating its four nodes lets every lifted cubic interpolate the data.
    mixed = ((4,), (-1,)) if width == 1 else (
        (1,)*width, tuple(-1 - j % 3 for j in range(width)))
    return ((0,)*width, *axes, *mixed)


class _Limit(Exception):
    pass


class _Work:
    def __init__(self, budget, max_bits):
        if type(budget) is not int or not 1 <= budget <= 1_000_000:
            raise ValueError("invalid work budget")
        if type(max_bits) is not int or not 1 <= max_bits <= 4096:
            raise ValueError("invalid bit limit")
        self.used, self.limit = 0, budget
        self.trials = 0
        self.check = SparseLimits(max_bits).check

    def charge(self, n=1):
        if self.used + n > self.limit:
            raise _Limit
        self.used += n


def _rows(rows):
    items = tuple(islice(rows, 257))
    if not 1 <= len(items) <= 256:
        raise ValueError("expected 1–256 observations")
    width = len(items[0][0])
    if not 1 <= width <= 16:
        raise ValueError("unsupported width")
    result = {}
    for point, y in items:
        point = tuple(point)
        if (len(point) != width or type(y) is not int or abs(y) >= 2**53
                or any(type(x) is not int or abs(x) > 10**6 for x in point)
                or point in result):
            raise ValueError("expected unique bounded integer observations")
        result[point] = y
    return result


def _fit(pairs, work):
    """Newton interpolation on four coordinates and exact residual checks."""
    values = {}
    for t, y in pairs:
        work.charge()
        if values.setdefault(t, y) != y:
            return None
    if len(values) < 4:
        return None
    nodes = sorted(values)[:4]
    check = work.check
    c = [Fraction(values[t]) for t in nodes]
    for k in (1, 2, 3):
        for i in range(3, k-1, -1):
            c[i] = check((c[i] - c[i-1]) / (nodes[i] - nodes[i-k]))
    for i in (2, 1, 0):
        for j in range(i, 3):
            c[j] = check(c[j] - nodes[i]*c[j+1])
    for t, y in values.items():
        prediction = c[3]
        for a in reversed(c[:3]):
            prediction = check(prediction*t + a)
        if prediction != y:
            return None
    return tuple(c)


def _root(n, degree):
    if degree == 1:
        return n
    if degree == 2:
        if n < 0:
            return None
        root = isqrt(n)
        return root if root**2 == n else None
    lo, hi = 0, 1 << ((abs(n).bit_length()+2)//3)
    while hi-lo > 1:
        m = (lo+hi)//2
        if m**3 <= abs(n):
            lo = m
        else:
            hi = m
    if lo**3 == abs(n):
        return lo if n >= 0 else -lo
    return None


def _directions(axes, work):
    # The coefficient at order k on axis i is c_k * v_i**k. Clear
    # denominators and remove the common content before extracting roots.
    for degree in (3, 1, 2):
        column = [axis[degree] for axis in axes]
        if not any(column):
            continue
        den = work.check(lcm(*(x.denominator for x in column)))
        ints = [work.check(int(x * den)) for x in column]
        primitive = canonical(ints)
        roots = [_root(v, degree) for v in primitive]
        if None in roots:
            return
        if degree != 2:
            yield tuple(roots)
            return
        # A purely even outer law loses signs. Resolve them with mixed rows
        # or abstain when multiple sign patterns survive.
        free = [i for i, x in enumerate(roots) if x][1:]
        for signs in product((-1, 1), repeat=len(free)):
            direction = roots.copy()
            for i, sign in zip(free, signs):
                direction[i] *= sign
            yield tuple(direction)
        return


def _invariants(direction, power):
    pivot = next(i for i, x in enumerate(direction) if x)
    kernel = []
    for i, x in enumerate(direction):
        if i != pivot:
            v = [0]*len(direction)
            v[pivot], v[i] = -x, direction[pivot]
            kernel.append(list(canonical(v)))
    return dict(lifted_kernel=kernel, sign_flips=power % 2 == 0,
                swaps=[[i, j] for i, j in combinations(range(len(direction)), 2)
                       if direction[i] == direction[j]])


def _recover(data, powers, work):
    width = len(next(iter(data)))
    probes = design(width)[:1+3*width]
    if not all(point in data for point in probes) or len(data) <= len(probes):
        return "UNSUPPORTED", None, None
    if width > 1 and not any(sum(v != 0 for v in x) > 1 for x in data):
        return "UNSUPPORTED", None, None
    if len(set(data.values())) == 1:
        return "AMBIGUOUS", None, None
    solution = witness = None
    for p in powers:
        axes = []
        for i in range(width):
            points = (probes[0], *probes[1+3*i:4+3*i])
            axes.append(_fit(((x[i]**p, data[x]) for x in points), work))
        for direction in _directions(axes, work):
            work.charge()
            # Recover P from one nonconstant restriction, then challenge
            # that same P on every other axis and on the mixed probes.
            k = next(i for i, v in enumerate(direction) if v)
            coeff = [work.check(a/direction[k]**j) for j, a in enumerate(axes[k])]
            for pt, y in data.items():
                work.charge()
                z = work.check(sum(v*x**p for v, x in zip(direction, pt)))
                prediction = coeff[3]
                for a in reversed(coeff[:3]):
                    prediction = work.check(prediction*z + a)
                if prediction != y:
                    if witness is None:
                        witness = dict(point=list(pt), observed=y, predicted=str(prediction),
                                       direction=list(direction), power=p,
                                       coefficients=list(map(str, coeff)))
                    break
            else:
                if solution is not None:
                    return "AMBIGUOUS", None, None
                solution = dict(direction=list(direction), power=p,
                                coefficients=list(map(str, coeff)), invariants=_invariants(direction, p))
    if solution:
        return "CONSISTENT", solution, None
    return "INCONSISTENT", None, witness


def _validate_powers(powers):
    if (not isinstance(powers, (tuple, list)) or not 1 <= len(powers) <= 3
            or any(type(p) is not int or p not in (1, 2, 3) for p in powers)
            or len(set(powers)) != len(powers)):
        raise ValueError("powers must be distinct integers from 1 to 3")


def recover(rows, *, budget=4096, powers=(1,), max_bits=512):
    """Recover a primitive direction of unknown magnitude, outside any catalogue."""
    data = _rows(rows)
    work = _Work(budget, max_bits)
    witness = None
    _validate_powers(powers)
    try:
        for pt, y in data.items():
            for n in (*pt, y):
                work.check(n)
        status, solution, witness = _recover(data, powers, work)
    except _Limit:
        status, solution = "UNRESOLVED_BUDGET", None
    except SparseLimitExceeded:
        status, solution = "RESOURCE_LIMIT", None
    return dict(status=status, work_used=work.used, scope="observed_rows", obstruction=witness,
                **(solution or dict(direction=None, coefficients=None)))


def verify(report, training, evaluation):
    """Independently check the claimed invariants and expand the outer law."""
    train, test = _rows(training), _rows(evaluation)
    if train.keys() & test.keys() or len(next(iter(train))) != len(next(iter(test))):
        raise ValueError("need disjoint observations of identical width")
    if report["status"] != "CONSISTENT":
        if report["coefficients"] is not None or report["direction"] is not None:
            raise ValueError("invalid abstention")
        return "ABSTAIN"
    v, p = report["direction"], report["power"]
    if (type(p) is not int or not 1 <= p <= 3 or len(v) != len(next(iter(train)))
            or any(type(x) is not int or x.bit_length() > 4096 for x in v)
            or canonical(v) != tuple(v) or report["invariants"] != _invariants(v, p)
            or len(report["coefficients"]) != 4
            or any(type(s) is not str or len(s) > 2500
                   or not re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", s)
                   for s in report["coefficients"])):
        raise ValueError("invalid transformation")
    for row in report["invariants"]["lifted_kernel"]:
        if sum(a*b for a, b in zip(row, v)):
            raise ValueError("invalid invariant")
    coeff = tuple(map(Fraction, report["coefficients"]))

    def matches(rows):
        for x, y in rows.items():
            z = sum(x[j]**p * v[j] for j in range(len(x)))
            if sum(c*z**i for i, c in enumerate(coeff)) != y:
                return False
        return True

    if not matches(train):
        return "TRAINING_MISMATCH"
    return "EVALUATION_MATCH" if matches(test) else "EVALUATION_MISMATCH"


def _projection(names, v, p):
    terms = []
    for name, weight in zip(names, v):
        if not weight:
            continue
        x = term = ("var", name)
        for _ in range(p-1):
            term = ("mul", term, x)
        terms.append(term if weight == 1 else ("mul", ("const", weight), term))
    out = terms[0]
    for term in terms[1:]:
        out = ("add", out, term)
    return out


def _program(coordinate, coefficients):
    coeff = list(map(Fraction, coefficients))
    if len(coeff) != 4 or any(c.denominator != 1 for c in coeff):
        return None
    while coeff and not coeff[-1]:
        coeff.pop()
    if len(coeff) < 2:
        return None
    expr = ("const", int(coeff.pop()))
    for c in reversed(coeff):
        expr = coordinate if expr == ("const", 1) else ("mul", expr, coordinate)
        if c:
            expr = ("add", expr, ("const", int(c)))
    return expr


def _candidate(coordinate, coefficients, cost, transformation=None):
    program = _program(coordinate, coefficients)
    if program is None:
        return None
    params = dict(coordinate=coordinate, coefficients=coefficients, transformation=transformation)
    return dict(strategy="rdte", family="derived_coordinate" if transformation else "composition",
                program=program, formula=expression_text(program), work_bound=cost, parameters=params)


def _coordinates(library, names, edits, attempts):
    if not edits:
        for op in islice(library._instances(names), min(64, attempts)):
            yield "identity", op
        return
    # Keep one cheap raw proposal per family ahead of a growing library.
    raw = set()
    if edits[0] == "identity":
        for edit in edits[1:]:
            for op in variants(names, None, edit, 1):
                raw.add(op)
                yield edit, op
    # Give the preferred family a short head start, then share remaining
    # slots. Every family draws from the same frozen library.
    streams = [variants(names, library, edit, min(256, attempts)) for edit in edits]
    if edits[0] == "identity":
        # Preserve a short path to prior solutions as the library grows.
        for op in islice(streams[0], 12):
            yield "identity", op
    first = int(edits[0] == "identity")
    if first < len(edits):
        for op in islice(streams[first], 4):
            if op not in raw:
                yield edits[first], op
    for batch in zip_longest(*streams):
        for edit, op in zip(edits, batch):
            if op is not None and op not in raw:
                yield edit, op


def _reuse(library, names, data, budget, work, edits):
    # Proved operations form new coordinate maps. The outer polynomial
    # is inferred afresh, even when the source and target axes differ.
    if not budget.transfer_attempts or len(data) < 5:
        return None
    limits = SparseLimits(budget.max_bits)
    stream = _coordinates(library, names, edits, budget.transfer_attempts)
    for edit, op in islice(stream, min(256, budget.transfer_attempts)):
        work.charge(expression_complexity(op))
        work.trials += 1
        try:
            coeff = _fit(((_execute(op, dict(zip(names, pt)), limits), y)
                          for pt, y in data.items()), work)
        except SparseLimitExceeded:
            continue
        if coeff:
            result = _candidate(op, list(map(str, coeff)), work.used)
            if result:
                if edits:
                    result["parameters"]["edit"] = edit
                return result
    return None


def propose(problem, reserved, budget, options, library, measure, policy):
    """Internal proposal for the isolated discover() worker."""
    if set(options) - {"powers", "edits"}:
        raise ValueError("unsupported representation options")
    powers = options.get("powers", [1, 2, 3])
    _validate_powers(powers)
    edits = options.get("edits", [])
    if (not isinstance(edits, list) or len(edits) > len(EDITS)
            or any(edit not in EDITS for edit in edits) or len(set(edits)) != len(edits)):
        raise ValueError("invalid edit order")
    names = problem.variable_names
    probes = design(len(names))
    data = _rows((tuple(_integer(row[n]) for n in names), _integer(y))
                 for row, y in zip(problem.train_x, problem.train_y))
    bits = min(4096, budget.max_bits)
    work = _Work(budget.domain_work, bits)
    trace = []

    def result(status, candidate=None):
        if edits:
            trace.append(["coordinate_trials", work.trials])
        trace.append(["rdte", status])
        return dict(status=status, candidate=candidate, trace=trace)

    try:
        if any(abs(x) > budget.max_coordinate for point in data for x in point):
            return result("RESOURCE_LIMIT")
        for point, y in data.items():
            for value in (*point, y):
                work.check(value)
        passive_status = "NO_FIT"
        # First use existing rows. Never pay for a design if a proved
        # operation already represents this task.
        if len(data) >= 1 + 3*len(names):
            initial = recover(data.items(), budget=work.limit, powers=powers, max_bits=bits)
            work.charge(initial["work_used"])
            if initial["status"] == "CONSISTENT":
                return _freeze(initial, names, work, result)
            if initial["status"] in ("UNRESOLVED_BUDGET", "RESOURCE_LIMIT"):
                return result(initial["status"])
            passive_status = initial["status"]
            trace.append(["axis", passive_status])
        candidate = _reuse(library, names, data, budget, work, edits)
        if candidate:
            return result("CANDIDATE", candidate)
        missing = [pt for pt in probes if pt not in data]
        if not missing or measure is None:
            return result(passive_status)
        if len(missing) > budget.max_queries:
            return result("QUERY_LIMIT")
        blocked = {tuple(r[n] for n in names) for r in reserved.train_x}
        if blocked.intersection(missing):
            return result("RESERVED_INPUT")
        if len(data) + len(missing) > 256 or any(
                abs(x) > budget.max_coordinate or x.bit_length() > bits for pt in missing for x in pt):
            return result("RESOURCE_LIMIT")
        if policy is not None and not policy.buy(len(missing)):
            return result("DECLINED_COST")
        if work.limit-work.used < 4*len(names)+len(probes)+1:
            return result("UNRESOLVED_BUDGET")
        for pt in missing:
            value = measure(dict(zip(names, pt)))
            if type(value) is not int or abs(value) >= 2**53:
                return result("INVALID_EVIDENCE")
            data[pt] = work.check(value)
        final = recover(data.items(), budget=work.limit-work.used, powers=powers, max_bits=bits)
        work.charge(final["work_used"])
        if final["status"] != "CONSISTENT":
            return result(final["status"])
        return _freeze(final, names, work, result)
    except _Limit:
        return result("UNRESOLVED_BUDGET")
    except SparseLimitExceeded:
        return result("RESOURCE_LIMIT")


def _freeze(report, names, work, result):
    projection = _projection(names, report["direction"], report["power"])
    candidate = _candidate(projection, report["coefficients"], work.used, report)
    return result("CANDIDATE", candidate) if candidate else result("NONINTEGRAL_COEFFICIENTS")


def check_candidate(candidate, names, program):
    """Bind the transformation to the AST that will be checked and executed."""
    params = candidate["parameters"]
    coordinate = _tuple_tree(params["coordinate"])
    report = params["transformation"]
    if report is not None:
        v, p = report["direction"], report["power"]
        if (len(v) != len(names) or canonical(v) != tuple(v) or p not in (1, 2, 3)
                or report["invariants"] != _invariants(v, p)
                or report["coefficients"] != params["coefficients"]
                or coordinate != _projection(names, v, p)):
            return False
    return program == _program(coordinate, params["coefficients"])


def remember(memory, problem, evidence, report):
    """Admit a whole proved map as a coordinate for subsequent generations."""
    from .api import replay

    if (evidence.reference is None or report.status != "VALIDATED"
            or report.candidate["strategy"] != "rdte" or not report.validation["proof"]
            or not replay(problem, evidence, report.certificate, report.digest)):
        raise ValueError("a replayable polynomial identity proof is required")
    memory.record(problem.problem_id, _tuple_tree(report.candidate["program"]),
                  variables=problem.variable_names, reference=evidence.reference,
                  domain="rdte")


def learn_sequence(memory, tasks, *, budget=None):
    """Extend the coordinate library after each proved training problem.

    Tasks are (problem, evidence) pairs with explicit reference identities.
    Holdout failures and unproved guesses never become new operations.
    Use fresh evaluation problems to measure generalization separately.
    """
    from .api import discover
    from .portfolio import DiscoveryBudget
    from .proposers import DiscoveryProblem

    tasks = tuple(islice(tasks, 17))
    if not 1 <= len(tasks) <= 16:
        raise ValueError("expected 1–16 training problems")
    ids = set(memory.source_info)
    for problem, evidence in tasks:
        if (problem.problem_id in ids or evidence.reference is None
                or not isinstance(evidence.holdout, DiscoveryProblem)):
            raise ValueError("need new source IDs, labelled splits and reference identities")
        ids.add(problem.problem_id)
    reports = []
    for problem, evidence in tasks:
        report = discover(problem, budget or DiscoveryBudget(), evidence,
                          strategy="rdte", library=memory)
        if report.status == "VALIDATED":
            remember(memory, problem, evidence, report)
        reports.append(report)
    return tuple(reports)
