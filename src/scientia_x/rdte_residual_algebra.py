"""RDTE V.2 development candidate: bounded residual monomial factoring.

Uses V.1's exact counterexample/repair and the existing PCRG/DAG verifier.
A smaller exact algebraic correction is not a discovered empirical law.
"""
from itertools import permutations
from ._rational_kernel import MAX_OPS, Budget, _poly, _json, _snapshot, _pin
from .computational_dag import compile_dag, verify
from ._dag_separable import separable_factors
from .dag_grid_verifier import verify_grid
from .obstruction_reasoning import diagnose
from .reasoning_graph import audit, node


def _factors(terms, dimension, budget):
    """One global factor, or at most one positive-exponent group per axis."""
    def factor(group):
        budget.charge(len(group)*dimension)
        common = tuple(min(e[i] for e in group) for i in range(dimension))
        if len(group) < 2 or not any(common):
            return None
        reduced = [[list(a-b for a,b in zip(e, common)), str(terms[e])]
                   for e in sorted(group)]
        _poly(reduced, dimension)
        return ['mul', [[list(common), '1']], reduced]

    global_factor = factor(terms)
    if global_factor is not None:
        yield global_factor
        return
    for axis in range(dimension):
        budget.charge(len(terms))
        group = [e for e in terms if e[axis]]
        if not 2 <= len(group) < len(terms):
            continue
        candidate = factor(group)
        if candidate is not None:
            remaining = [[list(e), str(terms[e])] for e in sorted(terms) if not e[axis]]
            yield ['add', remaining, candidate]


def _horner(terms, dimension, axes, budget):
    budget.charge(len(terms)*(dimension+1))
    if not axes:
        return [[list(e), str(terms[e])] for e in sorted(terms)]
    axis, *rest = axes
    groups = {}
    for e, value in terms.items():
        reduced = e[:axis] + (0,) + e[axis+1:]
        groups.setdefault(e[axis], {})[reduced] = value
    exponents = sorted(groups, reverse=True)
    def monomial(power):
        return [[[power if i == axis else 0 for i in range(dimension)], '1']]
    def multiply(expr, power):
        if not power:
            return expr
        factor = monomial(power)
        if expr == [[[0]*dimension, '1']]:
            return factor
        return ['mul', expr, factor]
    result = _horner(groups[exponents[0]], dimension, rest, budget)
    previous = exponents[0]
    for k in exponents[1:]:
        result = ['add', multiply(result, previous-k),
                  _horner(groups[k], dimension, rest, budget)]
        previous = k
    return multiply(result, previous)


def synthesize(claim, *, max_ops=MAX_OPS, search='factor', independent=False,
               independent_grid_mode='degree'):
    """Retain the original falsification and compare bounded verified DAG forms.

    Independent verification may explicitly select degree, support or auto;
    degree remains the default. All selected proof work shares max_ops.
    dag_portfolio additionally compares binary power lowering of the
    expanded residual and every proposed algebraic expression.
    """
    if (search not in ('factor', 'portfolio', 'dag_portfolio') or type(independent) is not bool
            or type(independent_grid_mode) is not str
            or independent_grid_mode not in ('degree', 'support', 'auto')
            or not independent and independent_grid_mode != 'degree'):
        raise ValueError('invalid residual search')
    budget = Budget(max_ops)
    if max_ops < 2:
        return dict(status='UNRESOLVED_BUDGET', work=0)
    claim = _snapshot(claim)
    original = diagnose(claim, max_ops=max_ops//2)
    budget.charge(original['work'])
    result = dict(status='UNRESOLVED', original=original, work=budget.used)
    if original['repair_status'] != 'EXACT_PROOF':
        return result
    residual = original['residual']
    dimension = claim['payload']['dimension']
    try:
        terms = _poly(residual, dimension)
        candidates = list(_factors(terms, dimension, budget))
        if search in ('portfolio', 'dag_portfolio'):
            # Include all fixed variable orders, deduplicated before replay.
            # Ignore syntactically invalid deep candidates rather than claim
            # completeness outside the bounded expression grammar.
            from ._rational_kernel import _expr
            seen = {_json(residual), *(_json(c) for c in candidates)}
            # Reuse RME1's exact coefficient-matrix rank-one baseline. A
            # disjoint-variable product can beat every fixed Horner order.
            for left, right in separable_factors(terms, dimension, budget):
                candidate = ['mul', [[list(e), str(left[e])] for e in sorted(left)],
                             [[list(e), str(right[e])] for e in sorted(right)]]
                try:
                    _expr(candidate, dimension)
                except ValueError:
                    continue
                wire = _json(candidate)
                if wire not in seen:
                    seen.add(wire)
                    candidates.append(candidate)
            for order in permutations(range(dimension)):
                candidate = _horner(terms, dimension, order, budget)
                try:
                    _expr(candidate, dimension)
                except ValueError:
                    continue
                wire = _json(candidate)
                if wire not in seen:
                    seen.add(wire)
                    candidates.append(candidate)
        if not candidates and search != 'dag_portfolio':
            result['status'] = 'NO_SHARED_FACTOR'
            return result
        # Retain only the baseline and best eligible verified executable.
        baseline = best = None
        # Only the opt-in direct portfolio reuses exact primary proofs.
        verified_programs = {} if search == 'dag_portfolio' else None
        variants = [(expression, 'linear') for expression in (residual, *candidates)]
        if search == 'dag_portfolio':
            variants += [(expression, 'binary') for expression in (residual, *candidates)]
        for index, (expression, power_strategy) in enumerate(variants):
            remaining = budget.limit-budget.used
            if remaining < 1:
                return result
            options = dict(dimension=dimension, max_ops=remaining)
            if power_strategy != 'linear':
                options['power_strategy'] = power_strategy
            compiled = compile_dag(expression, **options)
            budget.charge(compiled['work'])
            if compiled['status'] != 'COMPILED':
                return result
            program, program_pin = compiled['program'], compiled['program_pin']
            key = None
            if verified_programs is not None:
                # Match exact captured bytes AND commitment, not an asserted
                # compiler pin or Python equality (bool compares equal to int).
                program = _snapshot(program)
                if not _pin(program_pin):
                    return result
                wire = _json(program)
                # Bound retained key bytes and meter lookup work in 256-byte
                # units. Compilation remains charged even for cache hits.
                budget.charge((len(wire)+255)//256)
                key = (program_pin, wire)
            if key is not None and key in verified_programs:
                cost = verified_programs[key]
            else:
                remaining = budget.limit-budget.used
                if remaining < 1:
                    return result
                # Recompute the executed DAG against the original residual.
                # Compiler status and its cost field are not proof evidence.
                verified = verify(program, residual, dimension=dimension,
                                  expected_pin=program_pin, max_ops=remaining)
                budget.charge(verified['work'])
                if verified['status'] != 'EXACT_PROOF':
                    return result
                cost = verified['arithmetic_cost']
                if key is not None:
                    verified_programs[key] = cost
            entry = (cost, dict(program=program, pin=program_pin),
                     expression, power_strategy)
            if index == 0:
                baseline = entry
            # The expanded baseline is eligible only in the direct-DAG
            # portfolio. Strict comparison preserves the earliest tie.
            if (index or search == 'dag_portfolio') and (best is None or cost < best[0]):
                best = entry
            # A losing candidate needs no retained decoded program. Exact
            # cache keys, when enabled, remain available until synthesis ends.
            del entry, program, compiled
        if baseline is None or best is None:
            return result
        factor, selected_power_strategy = best[2:]
        costs, programs = [baseline[0], best[0]], [baseline[1], best[1]]
        grid_receipts = []
        if independent:
            # Both executable representations must independently prove the
            # residual, and their grid work consumes the same budget.
            for cost, compiled in zip(costs, programs):
                remaining = budget.limit-budget.used
                if remaining < 1:
                    return result
                checked_grid = verify_grid(compiled['program'], residual, compiled['pin'],
                                           max_work=remaining, grid_mode=independent_grid_mode)
                budget.charge(checked_grid['work'])
                if checked_grid['status'] != 'EXACT_GRID_PROOF' or checked_grid['arithmetic_cost'] != cost:
                    return result
                grid_receipts.append(checked_grid)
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
        if independent:
            # Persist the proof inputs, not an asserted status. These records
            # can be audited independently or appended to a recurrent graph.
            grid_claim = node('claim', dict(dimension=dimension, left=residual, right=residual))
            grid_nodes = {grid_claim['id']: grid_claim}
            for compiled in programs:
                certificate = node('grid_identity', dict(program=compiled['program'],
                                   program_pin=compiled['pin'], grid_mode=independent_grid_mode),
                                   [grid_claim['id']])
                grid_nodes[certificate['id']] = certificate
        result.update(status='EXACT_COMPRESSED_REPAIR' if costs[1] < costs[0]
                      else 'EXACT_NO_COST_GAIN', factor=factor, costs=costs,
                      repair_nodes=[corrected, proof], programs=programs)
        if search == 'dag_portfolio':
            result['power_strategy'] = selected_power_strategy
        if independent:
            result['independent_grid'] = grid_receipts
            result['independent_grid_nodes'] = list(grid_nodes.values())
        return result
    except (ValueError, ArithmeticError):
        return result
    finally:
        result['work'] = budget.used
