"""Bounded hash-consed rational arithmetic DAG, with exact polynomial replay.

Canonical instruction forms and deterministic compilation, not a canonical
representation of all equivalent polynomials. No arbitrary code execution.
"""
from hashlib import sha256
from fractions import Fraction
from ._rational_kernel import (_bounded, _json, _expr, _int, _q, _pin, _normal,
                               _combine, Budget, MAX_OPS, _snapshot)

MAX_INSTRUCTIONS = 1024

# Shortest chains for target subsets of powers 2 through 6.
_POWER_CHAINS = (
    (),  # mask 0
    ((1, 1),),  # mask 1
    ((1, 1), (1, 2),),  # mask 2
    ((1, 1), (1, 2),),  # mask 3
    ((1, 1), (2, 2),),  # mask 4
    ((1, 1), (2, 2),),  # mask 5
    ((1, 1), (1, 2), (1, 3),),  # mask 6
    ((1, 1), (1, 2), (1, 3),),  # mask 7
    ((1, 1), (1, 2), (2, 3),),  # mask 8
    ((1, 1), (1, 2), (2, 3),),  # mask 9
    ((1, 1), (1, 2), (2, 3),),  # mask 10
    ((1, 1), (1, 2), (2, 3),),  # mask 11
    ((1, 1), (2, 2), (1, 4),),  # mask 12
    ((1, 1), (2, 2), (1, 4),),  # mask 13
    ((1, 1), (1, 2), (1, 3), (1, 4),),  # mask 14
    ((1, 1), (1, 2), (1, 3), (1, 4),),  # mask 15
    ((1, 1), (1, 2), (3, 3),),  # mask 16
    ((1, 1), (1, 2), (3, 3),),  # mask 17
    ((1, 1), (1, 2), (3, 3),),  # mask 18
    ((1, 1), (1, 2), (3, 3),),  # mask 19
    ((1, 1), (2, 2), (2, 4),),  # mask 20
    ((1, 1), (2, 2), (2, 4),),  # mask 21
    ((1, 1), (1, 2), (1, 3), (2, 4),),  # mask 22
    ((1, 1), (1, 2), (1, 3), (2, 4),),  # mask 23
    ((1, 1), (1, 2), (2, 3), (1, 5),),  # mask 24
    ((1, 1), (1, 2), (2, 3), (1, 5),),  # mask 25
    ((1, 1), (1, 2), (2, 3), (1, 5),),  # mask 26
    ((1, 1), (1, 2), (2, 3), (1, 5),),  # mask 27
    ((1, 1), (2, 2), (1, 4), (1, 5),),  # mask 28
    ((1, 1), (2, 2), (1, 4), (1, 5),),  # mask 29
    ((1, 1), (1, 2), (1, 3), (1, 4), (1, 5),),  # mask 30
    ((1, 1), (1, 2), (1, 3), (1, 4), (1, 5),),  # mask 31
)


def pin(program):
    _bounded(program)
    return sha256(_json(program)).hexdigest()


def compile_dag(expression, *, dimension, max_ops=MAX_OPS, power_strategy='linear'):
    """Lower tree to arithmetic instructions and share identical instructions.

    unshared_cost counts arithmetic emissions before hash-consing (power
    lowering already reuses its base). It is not a measured runtime.
    Binary lowering is optional; the linear default preserves existing pins. Shared lowering jointly plans
    exponents within each sparse polynomial leaf.
    """
    if type(power_strategy) is not str or power_strategy not in ('linear', 'binary', 'shared'):
        raise ValueError('invalid power strategy')
    d = _int(dimension, 1, 4)
    _bounded(expression)
    expr = _expr(expression, d)
    budget = Budget(max_ops)
    instructions, cache = [], {}
    unshared = 0

    def emit(op, *args):
        nonlocal unshared
        budget.charge(1)
        if op in ('add', 'mul'):
            args = tuple(sorted(args))
        if op in ('add', 'mul', 'neg'):
            unshared += 1
        key = (op, *args)
        if key not in cache:
            if len(instructions) >= MAX_INSTRUCTIONS:
                raise ArithmeticError('instruction limit')
            cache[key] = len(instructions)
            instructions.append(list(key))
        return cache[key]

    def power(base, k):
        if power_strategy in ('binary', 'shared') and k > 1:
            if k % 2:
                return emit('mul', power(base, k-1), base)
            half = power(base, k//2)
            return emit('mul', half, half)
        acc = base
        for _ in range(k - 1):
            acc = emit('mul', acc, base)
        return acc

    def lower(e):
        budget.charge(1)
        op = e[0]
        if op == 'poly':
            per_axis = {}
            if power_strategy == 'shared':
                masks = [0] * d
                for exponents, _ in e[1]:
                    for j, k in enumerate(exponents):
                        budget.charge(1)
                        if k > 1:
                            masks[j] |= 1 << (k - 2)
                for j, mask in enumerate(masks):
                    if mask:
                        powers = {1: emit('var', j)}
                        for a, b in _POWER_CHAINS[mask]:
                            powers[a + b] = emit('mul', powers[a], powers[b])
                        per_axis[j] = powers
            terms = []
            for exponents, coeff in e[1]:
                factors = [per_axis[j][k] if j in per_axis else power(emit('var', j), k)
                           for j, k in enumerate(exponents) if k]
                if coeff != 1 or not factors:
                    factors.append(emit('const', str(coeff)))
                acc = factors[0]
                for f in factors[1:]:
                    acc = emit('mul', acc, f)
                terms.append(acc)
            if not terms:
                return emit('const', '0')
            acc = terms[0]
            for t in terms[1:]:
                acc = emit('add', acc, t)
            return acc
        if op == 'pow':
            return emit('const', '1') if e[2] == 0 else power(lower(e[1]), e[2])
        if op == 'neg':
            return emit('neg', lower(e[1]))
        return emit(op, lower(e[1]), lower(e[2]))

    try:
        output = lower(expr)
        program = dict(schema='rme-arithmetic-dag-v1', dimension=d,
                       instructions=instructions, output=output)
        return dict(status='COMPILED', program=program, program_pin=pin(program),
                    work=budget.used, unshared_cost=unshared,
                    shared_cost=sum(i[0] in ('add', 'mul', 'neg') for i in instructions))
    except (ArithmeticError, ValueError):
        return dict(status='UNRESOLVED', work=budget.used)


def _validate(program):
    _bounded(program)
    if (type(program) is not dict or set(program) != {'schema', 'dimension', 'instructions', 'output'}
            or program['schema'] != 'rme-arithmetic-dag-v1'):
        raise ValueError('invalid program schema')
    d = _int(program['dimension'], 1, 4)
    ins = program['instructions']
    if type(ins) is not list or not 1 <= len(ins) <= MAX_INSTRUCTIONS:
        raise ValueError('instruction limit')
    output = _int(program['output'], 0, len(ins)-1)
    seen, deps = set(), []
    for i, row in enumerate(ins):
        if type(row) is not list or not row or type(row[0]) is not str:
            raise ValueError('invalid instruction')
        op = row[0]
        if op == 'const' and len(row) == 2:
            _q(row[1]); refs = ()
        elif op == 'var' and len(row) == 2:
            _int(row[1], 0, d-1); refs = ()
        elif op == 'neg' and len(row) == 2:
            refs = (_int(row[1], 0, i-1),)
        elif op in ('add', 'mul') and len(row) == 3:
            refs = tuple(_int(j, 0, i-1) for j in row[1:])
            if refs != tuple(sorted(refs)):
                raise ValueError('noncanonical operand order')
        else:
            raise ValueError('unknown instruction or invalid arity')
        key = tuple(row)
        if key in seen:
            raise ValueError('duplicate instruction')
        seen.add(key); deps.append(refs)
    reachable, stack = set(), [output]
    while stack:
        i = stack.pop()
        if i not in reachable:
            reachable.add(i); stack.extend(deps[i])
    if len(reachable) != len(ins):
        raise ValueError('unused instruction')
    return d, ins, output


def verify(program, expression, *, dimension, expected_pin, max_ops=MAX_OPS):
    """Recompute DAG polynomial and compare to independently supplied expression.

    Pin authenticates nothing by itself: caller retains expected pin externally.
    Cost is recomputed from validated instructions, never taken from producer.
    """
    program = _snapshot(program)
    expression = _snapshot(expression)
    d, ins, output = _validate(program)
    if not _pin(expected_pin) or pin(program) != expected_pin:
        raise ValueError('program commitment mismatch')
    if d != _int(dimension, 1, 4):
        raise ValueError('dimension mismatch')
    _bounded(expression)
    expr = _expr(expression, d)
    budget = Budget(max_ops)
    # Determine the final consumer of each validated instruction. Retain the
    # output for the comparison even if it has no downstream consumer.
    last_use = [-1]*len(ins)
    for i, row in enumerate(ins):
        if row[0] in ('add', 'mul', 'neg'):
            for ref in row[1:]:
                last_use[ref] = i
    values = []
    cost = sum(i[0] in ('add', 'mul', 'neg') for i in ins)
    try:
        for i, row in enumerate(ins):
            budget.charge(1)
            op = row[0]
            if op == 'const':
                q = _q(row[1]); p = {(0,)*d:q} if q else {}
            elif op == 'var':
                e = tuple(int(j == row[1]) for j in range(d)); p = {e:Fraction(1)}
            elif op == 'neg':
                budget.charge(len(values[row[1]]))
                p = {e:-c for e,c in values[row[1]].items()}
            else:
                p = _combine(values[row[1]], values[row[2]], op, budget)
            values.append(p)
            if op in ('add', 'mul', 'neg'):
                for ref in row[1:]:
                    if last_use[ref] == i:
                        values[ref] = None
        status = 'EXACT_PROOF' if values[output] == _normal(expr, d, budget) else 'REJECTED'
    except ArithmeticError:
        status = 'BUDGET_EXHAUSTED'
    return dict(status=status, work=budget.used, arithmetic_cost=cost,
                program_pin=expected_pin, instruction_count=len(ins))
