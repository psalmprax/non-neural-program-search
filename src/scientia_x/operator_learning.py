"""Induce exact recovery operators from demonstrations and reprove them on load.

A learned polynomial becomes a candidate feature for subsequent inductions.
Only a bounded set of polynomial maps on natural numbers is supported.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import combinations, combinations_with_replacement
import json
from pathlib import Path

from ._operator import Exhausted, Meter, evaluate, fit, valid
from ._sparse import SparseLimitExceeded
from .discovery import _integer
from .lean_operator import verify_operator
from .portfolio import DiscoveryBudget
from .proposers import _canonical_json, _tuple_tree


def _terms(operators, meter):
    """Cold monomial dictionary plus new features and their pairwise products."""
    terms = [(0,)*i + (1,) for i in range(1, 8)]
    atoms = (terms[0], *operators)
    for p in operators:
        if p not in terms:
            terms.append(p)
    for p, q in combinations_with_replacement(atoms, 2):
        if len(p)+len(q) > 9:
            continue
        meter.charge()
        product = [0]*(len(p)+len(q)-1)
        for i, a in enumerate(p):
            for j, b in enumerate(q):
                product[i+j] = meter.check(product[i+j] + meter.check(a*b))
        if tuple(product) not in terms:
            terms.append(tuple(product))
        if len(terms) >= 20:
            break
    return terms


def _infer(pairs, operators, meter):
    """Reject underdetermined proposals and disagreements between sparse bases."""
    check = meter.check
    xs, ys = zip(*pairs)
    if len(xs) >= 10:
        rows = [[check(x**i) for i in range(8)] for x in xs]
        coef = fit(rows, ys, meter)
        if coef:
            while coef and not coef[-1]:
                coef = coef[:-1]
            if valid(coef):
                return coef, ("dense",)
        return None
    if len(xs) < 5:
        return None
    columns = []
    terms = _terms(operators, meter)
    for poly in terms:
        meter.charge()
        columns.append([evaluate(poly, x, check) for x in xs])
    found = {}
    for i, j in combinations(range(len(terms)), 2):
        matrix = [(1, a, b) for a, b in zip(columns[i], columns[j])]
        weights = fit(matrix, ys, meter)
        if weights is None:
            continue
        coef = [weights[0]] + [0]*7
        for weight, term in zip(weights[1:], (terms[i], terms[j])):
            for k, c in enumerate(term):
                coef[k] = check(coef[k] + check(weight*c))
        while coef and not coef[-1]:
            coef.pop()
        if valid(coef):
            found.setdefault(tuple(coef), ("span", i, j, weights))
            if len(found) > 1:
                return None
    return next(iter(found.items()), None)


@dataclass(frozen=True)
class Operator:
    pairs: tuple
    coefficients: tuple
    derivation: tuple
    work: int
    proof_sha256: str


def _induce(pairs, operators, budget):
    if (not 5 <= len(pairs) <= 64 or len({x for x, _ in pairs}) != len(pairs)
            or any(type(x) is not int or type(y) is not int or not 0 <= x <= budget.max_coordinate
                   or abs(y) >= 2**53 for x, y in pairs)):
        raise ValueError("invalid or duplicate demonstration points")
    meter = Meter(budget)
    try:
        for x, y in pairs:
            meter.check(x)
            meter.check(y)
        fit_result = _infer(pairs, operators, meter)
        if fit_result is None:
            raise ValueError("no unique supported recovery operator")
        coefficients, derivation = fit_result
        if len(coefficients)-1 > budget.max_degree:
            raise ValueError("operator exceeds degree limit")
        for x, y in pairs:
            meter.charge()
            if evaluate(coefficients, x, meter.check) != y:
                raise ValueError("operator verification failed")
    except (Exhausted, SparseLimitExceeded) as exc:
        raise ValueError("operator induction budget exhausted") from exc
    if coefficients in operators:
        raise ValueError("operator already learned")
    proof = verify_operator(coefficients)
    if proof["status"] != "VERIFIED":
        raise ValueError(f'operator proof failed ({proof["status"]})')
    return Operator(pairs, coefficients, derivation, meter.used, proof["source_sha256"])


@dataclass(frozen=True)
class OperatorLibrary:
    entries: tuple[Operator, ...] = ()

    @property
    def coefficients(self):
        return tuple(op.coefficients for op in self.entries)

    def learn(self, demonstration, *, budget=DiscoveryBudget()):
        """Propose an immutable extension using only univariate calibration pairs."""
        if (len(self.entries) >= 8 or len(demonstration.variable_names) != 1
                or len(demonstration.train_x) > 64 or demonstration.metadata.get("missing")):
            raise ValueError("expected univariate demonstration and available library capacity")
        name, = demonstration.variable_names
        pairs = tuple((_integer(row[name]), _integer(y))
                      for row, y in zip(demonstration.train_x, demonstration.train_y, strict=True))
        op = _induce(pairs, self.coefficients, budget)
        return OperatorLibrary(self.entries + (op,))

    def options(self):
        return {"operators": self.coefficients}

    def save(self, path):
        raw = _canonical_json(dict(schema=1, **asdict(self))).encode()
        Path(path).write_bytes(raw)
        return sha256(raw).hexdigest()


def load(path, expected_digest):
    """Rebuild the dictionary in order. Never trust a saved proof flag."""
    with Path(path).open("rb") as stream:
        raw = stream.read(131073)
    if len(raw) > 131072 or sha256(raw).hexdigest() != expected_digest:
        raise ValueError("oversized or unpinned operator library")
    data = json.loads(raw)
    if data["schema"] != 1 or len(data["entries"]) > 8:
        raise ValueError("invalid operator library")
    library = OperatorLibrary()
    for entry in data["entries"]:
        pairs = _tuple_tree(entry["pairs"])
        op = _induce(pairs, library.coefficients, DiscoveryBudget(max_coordinate=2**53-1))
        if _canonical_json(asdict(op)) != _canonical_json(entry):
            raise ValueError("operator replay mismatch")
        library = OperatorLibrary(library.entries + (op,))
    return library
