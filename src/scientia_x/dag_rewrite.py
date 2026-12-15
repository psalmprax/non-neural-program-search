"""RME1-06: bounded whole-DAG-cost polynomial rewrite search.

Search conventional identities, not a new operator language. Each ranked
candidate is compiled to the existing hash-consed DAG. Independent-of-search
exact replay of the selected DAG is mandatory. Not a global optimum.
"""
from heapq import heappop, heappush
from itertools import permutations
from ._dag_separable import separable_factors

from ._rational_kernel import Budget, MAX_OPS, _bounded, _int, _json, _poly
from .computational_dag import compile_dag, verify
from .representation_search import _horner, _leaf


def _fixed(p, order, d, budget):
    budget.charge(1)
    if not order or len(p) <= 1:
        return _leaf(p)
    return _horner(p, order[0], lambda q: _fixed(q, order[1:], d, budget), d, budget)


def _var(j, d):
    return [[[int(k == j) for k in range(d)], '1']]


def _multiply(a, b, d):
    one = [[[0]*d, '1']]
    if a == one:
        return b
    if b == one:
        return a
    return ['mul', a, b]


def _rewrites(expr, d, budget):
    """Factor variable-bearing groups and structurally shared factors.

    Rewrite a subtree at a time; charge visits and polynomial scans.
    Whole-expression DAG cost, not local subtree cost, ranks the result.
    """
    budget.charge(1)
    if not expr or type(expr[0]) is list:
        p = _poly(expr, d)
        if len(p) < 2:
            return
        for j in range(d):
            budget.charge(1+len(p))
            divisible = {e:c for e,c in p.items() if e[j]}
            if len(divisible) < 2:
                continue
            residual = {e:c for e,c in p.items() if not e[j]}
            reduced = {tuple(k-int(i == j) for i,k in enumerate(e)):c
                       for e,c in divisible.items()}
            factored = _multiply(_var(j,d), _leaf(reduced), d)
            yield ['add', factored, _leaf(residual)] if residual else factored
        return
    op = expr[0]
    if op == 'add':
        a,b = expr[1:]
        if a and b and a[0] == b[0] == 'mul':
            for i in (1,2):
                for j in (1,2):
                    budget.charge(1)
                    if a[i] == b[j]:
                        yield _multiply(a[i], ['add',a[3-i],b[3-j]], d)
    if op in ('add','mul'):
        for i in (1,2):
            for child in _rewrites(expr[i],d,budget):
                result = expr[:]
                result[i] = child
                yield result
    elif op in ('neg','pow'):
        for child in _rewrites(expr[1],d,budget):
            result = expr[:]
            result[1] = child
            yield result


def optimize_dag(polynomial, *, dimension, max_ops=MAX_OPS, max_states=32,
                 max_candidates=96):
    """Return a verified selected DAG for a canonical sparse polynomial.

    Fixed-order Horner+CSE and expanded CSE are mandatory baselines.
    Zero states or candidates selects only the verified baseline portfolio.
    States/candidates bound only the rewrite search; compilation and replay
    share the work budget with baseline generation. An exhausted work
    budget returns no program. A capped search may return a verified result
    but makes no completeness/optimality claim.
    """
    d = _int(dimension,1,4)
    _bounded(polynomial)
    p = _poly(polynomial,d)
    max_states = _int(max_states,0,256)
    max_candidates = _int(max_candidates,0,512)
    budget = Budget(max_ops)
    out = dict(status='UNRESOLVED', scope='bounded_whole_dag_rewrite_search',
               reason='work_or_representation_limit', work=0, states=0,
               rewrite_candidates=0, search_truncated=False)
    seen, queue = set(), []
    best = None

    def offer(expr):
        nonlocal best
        budget.charge(1)
        try:
            _bounded(expr)
            key = _json(expr)
        except ValueError:
            return None
        if key in seen:
            return None
        # The grammar has its own depth/size bounds. Excluded proposals do
        # not constitute evidence of false identities.
        seen.add(key)
        remaining = budget.limit-budget.used
        if not remaining:
            raise ArithmeticError('work budget')
        try:
            c = compile_dag(expr,dimension=d,max_ops=remaining)
        except ValueError:
            return None
        budget.charge(c['work'])
        if c['status'] != 'COMPILED':
            # Do not silently drop a candidate because work ran out.
            raise ArithmeticError('compilation unresolved')
        score = (c['shared_cost'], len(_json(c['program'])), key)
        item = (score,expr,c)
        if best is None or score < best[0]:
            best = item
        heappush(queue,item)
        return c['shared_cost']

    def replay(item):
        remaining = budget.limit-budget.used
        if remaining < 1:
            raise ArithmeticError('verification budget')
        c = item[2]
        v = verify(c['program'],polynomial,dimension=d,
                   expected_pin=c['program_pin'],max_ops=remaining)
        budget.charge(v['work'])
        if v['status'] != 'EXACT_PROOF' or v['arithmetic_cost'] != c['shared_cost']:
            raise ArithmeticError('selected candidate did not replay')
        return v

    try:
        # Include ordinary CSE and all fixed global variable orders.
        expanded = offer(polynomial)
        if expanded is None:
            return out
        for order in permutations(range(d)):
            offer(_fixed(p,order,d,budget))
        fixed = best
        fixed_proof = replay(fixed)
        out['expanded_cost'] = expanded
        out['fixed_cost'] = fixed[0][0]
        out['baseline_work'] = budget.used
        factor_start = budget.used
        for left,right in separable_factors(p,d,budget):
            # A normalized factor may exceed the leaf encoding bounds.
            # Exclude it from this bounded language, never label it false.
            a,b = _leaf(left),_leaf(right)
            try:
                _poly(a,d); _poly(b,d)
            except ValueError:
                continue
            offer(_multiply(a,b,d))
        factor_best = best
        factor_proof = replay(factor_best) if factor_best is not fixed else fixed_proof
        out['factor_cost'] = factor_best[0][0]
        out['factor_work'] = budget.used-factor_start
        search_start = budget.used
        while queue and out['states'] < max_states and out['rewrite_candidates'] < max_candidates:
            _,expr,_ = heappop(queue)
            out['states'] += 1
            for candidate in _rewrites(expr,d,budget):
                if out['rewrite_candidates'] >= max_candidates:
                    out['search_truncated'] = True
                    break
                out['rewrite_candidates'] += 1
                offer(candidate)
        out['search_truncated'] |= bool(queue) or out['rewrite_candidates'] >= max_candidates
        out['rewrite_work'] = budget.used-search_start
        before = budget.used
        reused = best is factor_best
        proof = factor_proof if reused else replay(best)
        reason = 'verified_baseline_only' if not max_states or not max_candidates else 'verified_selected_program'
        out.update(status='EXACT_PROOF',reason=reason,
                   expression=best[1],program=best[2]['program'],
                   program_pin=best[2]['program_pin'],
                   selected_cost=proof['arithmetic_cost'],
                   storage_bytes=len(_json(best[2]['program'])),
                   verification_work=proof['work'], final_replay_work=budget.used-before,
                   verification_reused=reused)
        return out
    except (ArithmeticError,ValueError):
        return out
    finally:
        out['work'] = budget.used
