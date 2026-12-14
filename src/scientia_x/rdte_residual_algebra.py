"""RDTE V.2 development candidate: extract a shared monomial from a residual.

Uses V.1's exact counterexample/repair and the existing PCRG/DAG verifier.
A smaller exact algebraic correction is not a discovered empirical law.
"""
from ._rational_kernel import MAX_OPS, Budget, _poly
from .computational_dag import compile_dag
from .obstruction_reasoning import diagnose
from .reasoning_graph import audit, node


def synthesize(claim, *, max_ops=MAX_OPS):
    """Retain the original falsification and compare two verified DAG forms."""
    budget = Budget(max_ops)
    if max_ops < 2:
        return dict(status='UNRESOLVED_BUDGET', work=0)
    original = diagnose(claim, max_ops=max_ops//2)
    budget.charge(original['work'])
    result = dict(status='UNRESOLVED', original=original, work=budget.used)
    if original['repair_status'] != 'EXACT_PROOF':
        return result
    residual = original['residual']
    dimension = claim['payload']['dimension']
    try:
        terms = _poly(residual, dimension)
        budget.charge(len(terms)*dimension)
        common = tuple(min(e[i] for e in terms) for i in range(dimension))
        if not any(common) or len(terms) < 2:
            result['status'] = 'NO_SHARED_FACTOR'
            return result
        reduced = [[list(a-b for a,b in zip(e, common)), str(c)]
                   for e,c in sorted(terms.items())]
        factor = ['mul', [[list(common), '1']], reduced]
        _poly(reduced, dimension)
        costs = []
        for expression in (residual, factor):
            remaining = budget.limit-budget.used
            if remaining < 1:
                return result
            compiled = compile_dag(expression, dimension=dimension, max_ops=remaining)
            budget.charge(compiled['work'])
            if compiled['status'] != 'COMPILED':
                return result
            costs.append(compiled['shared_cost'])
        corrected = node('claim', dict(dimension=dimension, left=claim['payload']['left'],
                         right=['add', claim['payload']['right'], factor]))
        proof = node('identity', {}, [corrected['id']])
        remaining = budget.limit-budget.used
        if remaining < 1:
            return result
        checked = audit([corrected, proof], max_ops=remaining)
        budget.charge(checked['work'])
        if checked['statuses'][proof['id']] != 'EXACT_PROOF':
            return result
        result.update(status='EXACT_COMPRESSED_REPAIR' if costs[1] < costs[0]
                      else 'EXACT_NO_COST_GAIN', factor=factor, costs=costs,
                      repair_nodes=[corrected, proof])
        return result
    except (ValueError, ArithmeticError):
        return result
    finally:
        result['work'] = budget.used
