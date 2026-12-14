"""Necessary modular equality checks; never proof of a rational identity."""

PRIME = 65521  # prime; coefficients with noninvertible denominator abstain


def residues(poly, budget):
    terms = []
    for e, c in poly.items():
        budget.charge(1)
        n, d = c.numerator % PRIME, c.denominator % PRIME
        if not d:
            return None
        if d != 1:
            # Charge a fixed conservative exponentiation allowance for this prime.
            budget.charge(32)
            n = n * pow(d, PRIME-2, PRIME) % PRIME
        terms.append((e, n))
    return terms


def powers(x, budget):
    budget.charge(6)
    row = [1]
    for _ in range(6):
        row.append(row[-1] * x % PRIME)
    return row


def evaluate(terms, table, budget):
    result = 0
    for e, c in terms:
        budget.charge(1 + sum(bool(k) for k in e))
        for row, k in zip(table, e):
            if k:
                c = c * row[k] % PRIME
        result = (result + c) % PRIME
    return result


class BindingScreen:
    """Two deterministic modular points. Missing residues disable the screen.

    Equal rational polynomials over the localized ring must agree at these
    points. A mismatch is a sound rejection, a match is not a proof.
    Counted field work is a model, not machine instruction or CPU accounting.
    """
    def __init__(self, target, pool, dimension, budget):
        self.points = []
        target = residues(target, budget)
        if target is None:
            return
        pool = [residues(a, budget) for a in pool]
        for point in (tuple(range(1, dimension+1)), (0,)*dimension):
            table = [powers(x, budget) for x in point]
            expected = evaluate(target, table, budget)
            values = [None if a is None else powers(evaluate(a, table, budget), budget)
                      for a in pool]
            self.points.append((expected, values))

    def rejects(self, source, ids, budget):
        if source is None:
            return False
        for expected, values in self.points:
            budget.charge(1)
            table = [values[i] for i in ids]
            if any(row is None for row in table):
                continue
            if evaluate(source, table, budget) != expected:
                return True
        return False
