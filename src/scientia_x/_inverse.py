"""Bounded synthesis of data-dependent inverse procedures for integer tables.

A procedure can peel off a generated factor with a newly inferred remainder,
take an exact square root, or solve an affine terminal. Execution refits every
constant. No coefficients, examples, variables or executable code are imported.
"""

from collections import deque
from math import gcd, isqrt

from ._sparse import SparseLimitExceeded, SparseLimits
from .discovery import _execute, _integer
from .operation_memory import _bounded
from .proposers import _tuple_tree, expression_text


class _Exhausted(Exception):
    pass


def bound_options(options):
    """Bound even malformed, cyclic or exponentially shared input before JSON."""
    if options is None:
        return
    if type(options) is not dict or len(options) > 5:
        raise ValueError("invalid inverse options")
    left = 2048

    def visit(value, depth):
        nonlocal left
        left -= 1
        if left < 0 or depth > 8:
            raise ValueError("oversized inverse options")
        if type(value) in (tuple, list):
            for part in value:
                visit(part, depth+1)
        elif not (type(value) in (bool, int) and abs(value) <= 1_000_000
                  or type(value) is str and len(value) <= 16):
            raise ValueError("invalid inverse option")

    for key, value in options.items():
        visit(key, 0)
        visit(value, 0)


def _factor(tree, names, depth=0):
    """Compile a positional expression. Leaves reference input slots only."""
    if type(tree) is int and 0 <= tree < len(names):
        return ("var", names[tree])
    if (depth >= 3 or type(tree) is not tuple or len(tree) != 3
            or tree[0] not in ("add", "sub", "mul")):
        raise ValueError("invalid factor expression")
    return tree[0], _factor(tree[1], names, depth+1), _factor(tree[2], names, depth+1)


def _validate(recipe, width):
    if not isinstance(recipe, tuple) or not 1 <= len(recipe) <= 5:
        raise ValueError("invalid procedure length")
    for step in recipe[:-1]:
        if step == ("sqrt",):
            continue
        if not isinstance(step, tuple) or len(step) != 2 or step[0] != "peel":
            raise ValueError("unknown instruction")
        _factor(step[1], tuple(range(width)))
    end = recipe[-1]
    if (not isinstance(end, tuple) or len(end) != 2 or end[0] != "affine"
            or type(end[1]) is not int or not 0 <= end[1] < width):
        raise ValueError("invalid terminal")


def assemble(recipe, coefficients, names):
    """Independently invert the recorded steps to recover a forward polynomial."""
    recipe = _tuple_tree(recipe)
    _validate(recipe, len(names))
    if (len(coefficients) != 2 + sum(s[0] == "peel" for s in recipe)
            or any(type(c) is not int or c.bit_length() > 256 for c in coefficients)):
        raise ValueError("invalid fitted coefficients")
    slope, offset = coefficients[-2:]
    if slope == 0:
        raise ValueError("degenerate terminal")
    expr = ("var", names[recipe[-1][1]])
    if slope != 1:
        expr = ("mul", ("const", slope), expr)
    if offset:
        expr = ("add", expr, ("const", offset))
    shifts = iter(reversed(coefficients[:-2]))
    for op in reversed(recipe[:-1]):
        if op[0] == "sqrt":
            expr = ("mul", expr, expr)
        else:
            expr = ("mul", _factor(op[1], names), expr)
            shift = next(shifts)
            if shift:
                expr = ("add", expr, ("const", shift))
    return _bounded(expr, names)


def _trees(width, nodes):
    """Generate binary expression trees by size, modulo commutative swaps.

    Opposite subtraction orders induce the same residue constraint.
    """
    levels = {1: list(range(width))}
    yield from levels[1]
    for size in range(3, nodes+1, 2):
        level = levels[size] = []
        for left in range(1, size//2+1, 2):
            right = size-1-left
            for i, a in enumerate(levels[left]):
                for j, b in enumerate(levels[right]):
                    if left == right and i > j:
                        continue
                    for op in ("add", "sub", "mul"):
                        if a == b and op != "mul":
                            continue
                        node = (op, a, b)
                        level.append(node)
                        yield node


def _remainder(pairs, radius, check):
    """Unique b in [-radius,radius] with y = b mod |u| for every (u,y).

    Combine noncoprime congruences. A zero factor fixes b directly. Stop
    growing the modulus as soon as the bounded interval is unambiguous.
    """
    value, modulus = 0, 1
    for u, y in pairs:
        m = abs(u)
        if not m:
            return y if abs(y) <= radius else None
        g = gcd(m, modulus)
        diff = check(y - value)
        if diff % g:
            return None
        m //= g
        if m > 1:
            k = check((diff//g)*pow(modulus//g, -1, m)) % m
            value = check(value + check(modulus*k))
            modulus = check(modulus*m)
        if modulus > 2*radius:
            break
    lo = value - ((value + radius)//modulus)*modulus
    return lo if -radius <= lo <= radius < lo+modulus else None


class Search:
    def __init__(self, problem, budget, options):
        self.names = problem.variable_names
        self.width = len(self.names)
        if not 1 <= self.width <= 6 or not 6 <= len(problem.train_x) <= 64:
            raise ValueError("expected 1–6 variables and 6–64 rows")
        if set(options) - {"nodes", "depth", "radius", "procedures", "expand"}:
            raise ValueError("unknown inverse option")
        self.nodes = options.get("nodes", 5)
        self.depth = options.get("depth", 3)
        self.radius = options.get("radius", 32)
        self.expand = options.get("expand", True)
        if (type(self.nodes) is not int or self.nodes not in (1, 3, 5, 7)
                or type(self.depth) is not int or not 0 <= self.depth <= 4
                or type(self.radius) is not int or not 0 <= self.radius <= 1_000_000
                or type(self.expand) is not bool):
            raise ValueError("invalid synthesis bound")
        raw = options.get("procedures", [])
        if not isinstance(raw, list) or len(raw) > 16:
            raise ValueError("invalid procedure library")
        self.recipes = tuple(map(_tuple_tree, raw))
        for recipe in self.recipes:
            _validate(recipe, self.width)
        self.used, self.limit = 0, budget.domain_work
        self.transfers, self.transfer_cap = 0, min(256, budget.transfer_attempts)
        self.limits = SparseLimits(min(4096, budget.max_bits), budget.max_coordinate)
        self.check = self.limits.check
        self.rows = tuple({n: self.check(_integer(row[n])) for n in self.names}
                          for row in problem.train_x)
        if any(abs(x) > budget.max_coordinate for r in self.rows for x in r.values()):
            raise SparseLimitExceeded
        if len({tuple(r.values()) for r in self.rows}) != len(self.rows):
            raise ValueError("repeated input")
        self.initial = tuple((i, self.check(_integer(y))) for i, y in enumerate(problem.train_y))
        self.cache = {}

    def charge(self):
        if self.used >= self.limit:
            raise _Exhausted
        self.used += 1

    def feature(self, tree):
        if tree not in self.cache:
            self.charge()
            program = _factor(tree, self.names)
            self.cache[tree] = tuple(_execute(program, r, self.limits) for r in self.rows)
        return self.cache[tree]

    def reduce(self, step, data):
        self.charge()
        if step[0] == "sqrt":
            if any(y < 0 or isqrt(y)**2 != y for _, y in data):
                return None
            return tuple((i, isqrt(y)) for i, y in data), ()
        values = self.feature(step[1])
        shift = _remainder(((values[i], y) for i, y in data), self.radius, self.check)
        if shift is None:
            return None
        child = []
        # Verify the full table, including rows skipped by early CRT exit.
        for i, y in data:
            u = values[i]
            if u == 0:
                if y != shift:
                    return None
                continue
            q, r = divmod(self.check(y-shift), u)
            if r:
                return None
            child.append((i, q))
        if len(child) < 4 or len({values[i] for i, _ in data}) < 2:
            return None
        return tuple(child), (shift,)

    def affine(self, data, index):
        self.charge()
        x = self.feature(index)
        start, y0 = data[0]
        for i, y in data[1:]:
            if x[i] == x[start]:
                continue
            slope, rem = divmod(self.check(y-y0), self.check(x[i]-x[start]))
            if rem or not slope:
                return None
            offset = self.check(y0 - self.check(slope*x[start]))
            if all(self.check(self.check(slope*x[j]) + offset) == t for j, t in data):
                return slope, offset
            return None
        return None

    def finish(self, recipe, fields, reused):
        self.charge()
        try:
            expr = assemble(recipe, fields, self.names)
        except ValueError:
            return None
        if not all(_execute(expr, self.rows[i], self.limits) == y for i, y in self.initial):
            return None
        return dict(strategy="inverse", family="inverse_program", program=expr,
                    formula=expression_text(expr), work_bound=self.used,
                    parameters=dict(procedure=recipe, coefficients=fields, reused_steps=reused))

    def apply(self, prefix, fields, data, procedure):
        for op in procedure[:-1]:
            result = self.reduce(op, data)
            if result is None:
                return None
            data, shifts = result
            fields += shifts
        fit = self.affine(data, procedure[-1][1])
        if fit is not None:
            return self.finish(prefix+procedure, fields+fit, len(procedure))
        return None

    def complete(self, prefix, fields, data):
        # A previous solver can be a subroutine of a new solver, even when
        # coefficient values, column names and the outer law have changed.
        for recipe in self.recipes:
            if self.transfers >= self.transfer_cap:
                break
            if len(prefix)+len(recipe) <= self.depth+1:
                self.transfers += 1
                found = self.apply(prefix, fields, data, recipe)
                if found is not None:
                    return found
        if self.expand:
            for index in range(self.width):
                fit = self.affine(data, index)
                if fit is not None:
                    found = self.finish(prefix+(("affine", index),), fields+fit, 0)
                    if found is not None:
                        return found
        return None

    def search(self):
        found = self.complete((), (), self.initial)
        if found is not None or not self.expand or not self.depth:
            return found
        queue = deque([((), (), self.initial)])
        seen = {self.initial}
        while queue:
            prefix, fields, data = queue.popleft()
            for step in _steps(self.width, self.nodes):
                reduced = self.reduce(step, data)
                if reduced is None:
                    continue
                child, shifts = reduced
                # Equal reduced rows can share subsequent search. Retain the
                # first derivation and check it on all original rows.
                if child in seen:
                    continue
                seen.add(child)
                state = (prefix+(step,), fields+shifts, child)
                found = self.complete(*state)
                if found is not None:
                    return found
                if len(prefix)+1 < self.depth:
                    queue.append(state)
        return None


def _steps(width, nodes):
    yield ("sqrt",)
    for tree in _trees(width, nodes):
        yield ("peel", tree)


def propose(problem, budget, options):
    """Count vector operations across failed, transferred and synthesized branches."""
    search = None
    candidate = None
    try:
        search = Search(problem, budget, options)
        candidate = search.search()
        status = "CANDIDATE" if candidate is not None else "NO_FIT"
    except _Exhausted:
        status = "UNRESOLVED_BUDGET"
    except SparseLimitExceeded:
        status = "RESOURCE_LIMIT"
    trace = [["inverse_work", search.used if search else 0],
             ["inverse_transfers", search.transfers if search else 0], ["inverse", status]]
    return dict(status=status, candidate=candidate, trace=trace, measurements=[])


def check_candidate(candidate, names, program):
    params = candidate["parameters"]
    return assemble(params["procedure"], params["coefficients"], names) == program
