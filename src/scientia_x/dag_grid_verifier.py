"""Independent bounded exact rational-grid verification of polynomial DAGs.

The intersection of individual degree bounds and a total degree bound
is a finite downward-closed set S of integer exponent vectors. Evaluating
on S is unisolvent over Q: the multivariate falling-factorial basis has
a triangular evaluation matrix (order by total degree) with nonzero
diagonal. Thus equality on S proves the bounded polynomial identity.
This checker shares neither the symbolic expansion kernel nor its evaluator.
No claims outside the finite rational polynomial instruction grammar.
"""
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
import re


def _grid_count(bounds, total):
    # Coefficients count bounded exponent vectors by total degree. Truncate
    # after each convolution; no point list or full Cartesian product.
    counts = [1]
    for bound in bounds:
        expanded = [0]*min(total+1, len(counts)+bound)
        for degree, count in enumerate(counts):
            for k in range(min(bound, total-degree)+1):
                expanded[degree+k] += count
        counts = expanded
    return sum(counts)


def _grid_points(bounds, total, prefix=()):
    if len(prefix) == len(bounds):
        yield prefix
        return
    for k in range(min(bounds[len(prefix)], total)+1):
        yield from _grid_points(bounds, total-k, prefix+(k,))


def verify_grid(program, polynomial, expected_pin, *, max_work=200000):
    if type(max_work) is not int or not 1 <= max_work <= 2_000_000:
        raise ValueError('invalid grid work limit')
    if type(program) is not dict:
        raise ValueError('invalid DAG envelope')
    program = program.copy()
    if (set(program) != {'schema', 'dimension', 'instructions', 'output'}
            or type(program['schema']) is not str or program['schema'] != 'rme-arithmetic-dag-v1'):
        raise ValueError('invalid DAG envelope')
    d, rows, out = program['dimension'], program['instructions'], program['output']
    if (type(d) is not int or not 1 <= d <= 4 or type(rows) is not list
            or not 1 <= len(rows) <= 1024 or type(out) is not int or not 0 <= out < len(rows)):
        raise ValueError('invalid DAG dimension or instruction count')

    def rational(v):
        if type(v) is not str or not re.fullmatch(r'-?(0|[1-9][0-9]{0,17})(/[1-9][0-9]{0,17})?', v):
            raise ValueError('invalid rational literal')
        q = Fraction(v)
        if str(q) != v:
            raise ValueError('noncanonical rational')
        return q

    rows = tuple(rows)
    if not 1 <= len(rows) <= 1024 or not 0 <= out < len(rows):
        raise ValueError('invalid DAG instruction snapshot')
    degrees, total_degrees, operations, refs, seen, canonical = [], [], [], [], set(), []
    zero = (0,)*d
    for i, row in enumerate(rows):
        if type(row) is not list or not 2 <= len(row) <= 3:
            raise ValueError('invalid instruction')
        row = tuple(row)
        if not 2 <= len(row) <= 3 or type(row[0]) is not str:
            raise ValueError('invalid instruction snapshot')
        op = row[0]
        if op == 'const' and len(row) == 2:
            value = rational(row[1]); degree = zero; dependencies = (); total_degree = 0
        elif op == 'var' and len(row) == 2 and type(row[1]) is int and 0 <= row[1] < d:
            value = row[1]; degree = tuple(int(j == value) for j in range(d)); dependencies = (); total_degree = 1
        elif op in ('add', 'mul', 'neg') and len(row) == (2 if op == 'neg' else 3):
            dependencies = tuple(row[1:])
            if any(type(j) is not int or not 0 <= j < i for j in dependencies) or dependencies != tuple(sorted(dependencies)):
                raise ValueError('invalid DAG references')
            value = dependencies
            degree = degrees[value[0]] if op == 'neg' else tuple(
                (max(a, b) if op == 'add' else a+b)
                for a, b in zip(degrees[value[0]], degrees[value[1]]))
            a = total_degrees[value[0]]
            total_degree = a if op == 'neg' else (
                max(a, total_degrees[value[1]]) if op == 'add' else a+total_degrees[value[1]])
        else:
            raise ValueError('unknown instruction')
        if row in seen:
            raise ValueError('duplicate instruction')
        seen.add(row); refs.append(dependencies); canonical.append(row)
        degrees.append(degree); total_degrees.append(total_degree); operations.append((op, value))
    reachable, stack = set(), [out]
    while stack:
        j = stack.pop()
        if j not in reachable:
            reachable.add(j); stack.extend(refs[j])
    if len(reachable) != len(rows):
        raise ValueError('unreachable instruction')
    # Authenticate the same validated immutable row values used for execution,
    # never serialize the original caller-owned nested instruction lists again.
    snapshot = dict(schema='rme-arithmetic-dag-v1', dimension=d,
                    instructions=canonical, output=out)
    raw = json.dumps(snapshot, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    if type(expected_pin) is not str or sha256(raw).hexdigest() != expected_pin:
        raise ValueError('DAG pin mismatch')
    if type(polynomial) is not list or len(polynomial) > 64:
        raise ValueError('polynomial term limit')
    polynomial = tuple(polynomial)
    if len(polynomial) > 64:
        raise ValueError('polynomial term limit')
    terms, prior = [], None
    for term in polynomial:
        if type(term) is not list or len(term) != 2:
            raise ValueError('invalid polynomial term')
        term = tuple(term)
        if len(term) != 2 or type(term[0]) is not list or len(term[0]) != d:
            raise ValueError('invalid polynomial term snapshot')
        e = tuple(term[0]); coeff = rational(term[1])
        if (len(e) != d or any(type(k) is not int or not 0 <= k <= 6 for k in e) or sum(e) > 6
                or not coeff or prior is not None and e <= prior):
            raise ValueError('noncanonical polynomial')
        terms.append((e, coeff)); prior = e
    bound = tuple(max(degrees[out][i], max((e[i] for e, _ in terms), default=0)) for i in range(d))
    total = min(sum(bound), max(total_degrees[out], max((sum(e) for e, _ in terms), default=0)))
    cost = sum(op in ('add', 'mul', 'neg') for op, _ in operations)
    # Bound point count and meter scalar arithmetic evaluations separately
    # from validation. Intermediate rationals have a conservative bit cap.
    per_point = len(rows)+len(terms)*(d+2)
    if max(bound) > 12 or _grid_count(bound, total)*per_point > max_work:
        return dict(status='UNRESOLVED', work=0, points=0, arithmetic_cost=cost)
    done = 0
    for point in _grid_points(bound, total):
        values = []
        for op, value in operations:
            if op == 'const': v = value
            elif op == 'var': v = Fraction(point[value])
            elif op == 'add': v = values[value[0]] + values[value[1]]
            elif op == 'mul': v = values[value[0]] * values[value[1]]
            else: v = -values[value[0]]
            if max(v.numerator.bit_length(), v.denominator.bit_length()) > 4096:
                return dict(status='UNRESOLVED', work=(done+1)*per_point,
                            points=done, arithmetic_cost=cost)
            values.append(v)
        target = sum((c*prod(x**k for x, k in zip(point, e)) for e, c in terms), Fraction(0))
        done += 1
        if values[out] != target:
            return dict(status='COUNTEREXAMPLE', work=done*per_point, points=done,
                        arithmetic_cost=cost, witness=list(point))
    return dict(status='EXACT_GRID_PROOF', work=done*per_point, points=done,
                arithmetic_cost=cost)
