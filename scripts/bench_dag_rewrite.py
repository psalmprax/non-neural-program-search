"""Matched development-only DAG optimizer cost comparison.

Every arm receives the same sparse polynomial, arithmetic budget and exact
evaluation points. Acquisition includes proposal, compilation and replay.
Python allocation peaks (tracemalloc) are not process RSS; instrumentation
affects measured times. No independent generalization or break-even claim.
"""
from fractions import Fraction
from itertools import permutations, product
from random import Random
from time import perf_counter_ns, process_time_ns
import json
import tracemalloc

from scientia_x._dag_separable import separable_factors
from scientia_x._rational_kernel import Budget, MAX_OPS, _json, _poly
from scientia_x.computational_dag import compile_dag, verify
from scientia_x.dag_rewrite import _fixed, _multiply, optimize_dag
from scientia_x.gsma_rank_dag import optimize_rank_dag
from scientia_x.gsma_rank_portfolio import optimize_rank_portfolio
from scientia_x.reasoning_graph import node
from scientia_x.representation_search import _leaf, optimize

ARMS = ('expanded_cse', 'fixed_horner_cse', 'separable_cse',
        'adaptive_tree_cse', 'baseline_only_dag', 'limited_dag_rewrite', 'direct_dag_rewrite', 'rank_informed_dag', 'rank_row_dag', 'rank_portfolio_dag')
REPEATS = 4


def acquire(p, d, arm):
    """Independent per-arm acquisition under the same counted work cap."""
    if arm in ('rank_informed_dag','rank_row_dag'):
        return optimize_rank_dag(p, dimension=d, max_ops=MAX_OPS,
                                 basis='row' if arm=='rank_row_dag' else 'column')
    if arm == 'rank_portfolio_dag':
        # Charge the conventional baseline acquisition too, not just its replay.
        base = acquire(p,d,'separable_cse')
        remaining = MAX_OPS-base['work']
        if base['status']!='EXACT_PROOF' or not remaining:
            return dict(status='UNRESOLVED',work=base['work'])
        result = optimize_rank_portfolio(p,base['program'],dimension=d,
                                         expected_pin=base['program_pin'],
                                         max_ops=remaining,max_rank_ops=20000)
        result['work'] += base['work']
        if result['status']=='EXACT_PROOF' and result['selected_cost']>base['selected_cost']:
            raise AssertionError('verified baseline regressed')
        return result
    caps = {'baseline_only_dag': (0,0), 'limited_dag_rewrite': (4,12),
            'direct_dag_rewrite': (16,48)}
    if arm in caps:
        states, candidates = caps[arm]
        return optimize_dag(p, dimension=d, max_ops=MAX_OPS,
                            max_states=states, max_candidates=candidates)
    budget = Budget(MAX_OPS)
    out = dict(status='UNRESOLVED', work=0)
    best = None

    def offer(expr):
        nonlocal best
        budget.charge(1)
        remaining = budget.limit-budget.used
        if not remaining:
            raise ArithmeticError('compilation budget')
        try:
            c = compile_dag(expr, dimension=d, max_ops=remaining)
        except ValueError:
            return
        budget.charge(c['work'])
        if c['status'] != 'COMPILED':
            raise ArithmeticError('compilation unresolved')
        key = (c['shared_cost'], len(_json(c['program'])), _json(expr))
        if best is None or key < best[0]:
            best = key,c

    try:
        if arm == 'adaptive_tree_cse':
            r = optimize(node('claim',dict(dimension=d,left=p,right=p)),
                         max_ops=budget.limit)
            budget.charge(r['work'])
            if r['status'] != 'EXACT_PROOF':
                return out
            offer(r['expression'])
        elif arm in ('expanded_cse','fixed_horner_cse','separable_cse'):
            offer(p)
            if arm != 'expanded_cse':
                poly = _poly(p,d)
                for order in permutations(range(d)):
                    offer(_fixed(poly,order,d,budget))
                if arm == 'separable_cse':
                    for left,right in separable_factors(poly,d,budget):
                        a,b = _leaf(left),_leaf(right)
                        try:
                            _poly(a,d); _poly(b,d)
                        except ValueError:
                            continue
                        offer(_multiply(a,b,d))
        else:
            raise ValueError('unknown arm')
        remaining = budget.limit-budget.used
        if best is None or not remaining:
            return out
        c = best[1]
        v = verify(c['program'],p,dimension=d,
                   expected_pin=c['program_pin'],max_ops=remaining)
        budget.charge(v['work'])
        if v['status'] != 'EXACT_PROOF':
            return out
        if v['arithmetic_cost'] != c['shared_cost']:
            raise AssertionError('cost disagreement')
        out.update(status='EXACT_PROOF', program=c['program'],
                   program_pin=c['program_pin'], selected_cost=v['arithmetic_cost'],
                   storage_bytes=len(_json(c['program'])),
                   verification_work=v['work'])
        return out
    except ArithmeticError:
        return out
    finally:
        out['work'] = budget.used


def evaluate(program, point):
    """Execute a previously checked DAG at bounded development coordinates."""
    values = []
    for row in program['instructions']:
        op = row[0]
        if op == 'const':
            value = Fraction(row[1])
        elif op == 'var':
            value = Fraction(point[row[1]])
        elif op == 'neg':
            value = -values[row[1]]
        elif op == 'add':
            value = values[row[1]] + values[row[2]]
        elif op == 'mul':
            value = values[row[1]] * values[row[2]]
        else:
            raise AssertionError('unexpected instruction')
        values.append(value)
    return values[program['output']]


def direct(p, point):
    from math import prod
    return sum((Fraction(c)*prod(x**k for x,k in zip(point,e))
                for e,c in p), Fraction(0))


def measured(fn):
    tracemalloc.start()
    start, cpu = perf_counter_ns(), process_time_ns()
    try:
        result = fn()
        wall_ns, cpu_ns = perf_counter_ns()-start, process_time_ns()-cpu
        _, peak = tracemalloc.get_traced_memory()
        return result, dict(wall_ns=wall_ns,cpu_ns=cpu_ns,python_peak_bytes=peak)
    finally:
        tracemalloc.stop()


def cases():
    rng = Random(17043)
    basis = [e for e in product(range(3),repeat=3) if sum(e)<=4]
    # The exact prior 60 development polynomials, not independent families.
    for i in range(60):
        p = [[list(e),str(rng.choice([-2,-1,1,2]))]
             for e in sorted(rng.sample(basis,8))]
        yield f'prior-{i:02d}',3,p
    # Positive separability controls, deliberately constructed products.
    rng = Random(17046)
    for i in range(8):
        left = [((0,0),rng.choice((-3,-2,1,2))),((1,0),rng.choice((-3,-2,1,2))),
                ((0,1),rng.choice((-3,-2,1,2)))]
        right = [(0,rng.choice((-3,-2,1,2))),(1,rng.choice((-3,-2,1,2)))]
        p = [[list((*e,k)),str(c*v)] for e,c in left for k,v in right]
        yield f'product-{i:02d}',3,sorted(p)


def run():
    rows = []
    for i,(tag,d,p) in enumerate(cases()):
        rng = Random(18000+i)
        points = [tuple(rng.randint(-3,3) for _ in range(d)) for _ in range(16)]
        expected = [direct(p,x) for x in points]
        arms = {}
        # Rotate execution order to limit systematic first-arm effects.
        order = ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
        for arm in order:
            r, acquisition = measured(lambda: acquire(p,d,arm))
            result = dict(status=r['status'],work=r['work'],acquisition=acquisition)
            if r['status'] == 'EXACT_PROOF':
                # Replay again outside measured acquisition before any timing.
                v = verify(r['program'],p,dimension=d,expected_pin=r['program_pin'])
                if v['status'] != 'EXACT_PROOF':
                    raise AssertionError('replay failed')
                def repeat():
                    return [evaluate(r['program'],x) for _ in range(REPEATS) for x in points]
                values, evaluation = measured(repeat)
                if values != expected*REPEATS:
                    raise AssertionError('exact point evaluation failed')
                result.update(cost=v['arithmetic_cost'],storage_bytes=r['storage_bytes'],
                              verification_work=r['verification_work'],evaluation=evaluation,
                              evaluations=len(values),program_pin=r['program_pin'])
            arms[arm] = result
        rows.append(dict(case=tag,dimension=d,polynomial=p,arms=arms))
    summary = {}
    for arm in ARMS:
        all_rows = [r['arms'][arm] for r in rows]
        ok = [r for r in all_rows if r['status']=='EXACT_PROOF']
        summary[arm] = dict(completed=len(ok),attempts=len(all_rows),
                            work=sum(r['work'] for r in all_rows),
                            acquisition_wall_ns=sum(r['acquisition']['wall_ns'] for r in all_rows),
                            acquisition_cpu_ns=sum(r['acquisition']['cpu_ns'] for r in all_rows),
                            acquisition_python_peak_bytes=max(r['acquisition']['python_peak_bytes'] for r in all_rows),
                            arithmetic_cost_completed=sum(r['cost'] for r in ok),
                            storage_bytes_completed=sum(r['storage_bytes'] for r in ok),
                            evaluation_wall_ns=sum(r['evaluation']['wall_ns'] for r in ok),
                            evaluation_cpu_ns=sum(r['evaluation']['cpu_ns'] for r in ok),
                            evaluation_python_peak_bytes=max((r['evaluation']['python_peak_bytes'] for r in ok),default=0),
                            evaluations=sum(r['evaluations'] for r in ok))
    common = [r for r in rows if all(a['status']=='EXACT_PROOF' for a in r['arms'].values())]
    paired = {arm:sum(r['arms'][arm]['cost'] for r in common) for arm in ARMS}
    if not common:
        raise AssertionError('no matched completed cases')
    return dict(schema=1,work_cap=MAX_OPS,cases=len(rows),common_completed=len(common),
                common_arithmetic_costs=paired,summary=summary,rows=rows,
                limitations='Development-only. Counted work is not wall time. Python allocation peaks are not RSS; instrumentation affects timing. Compare costs only on common completed cases. No general factorization or independent verification claim.')


if __name__ == '__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
