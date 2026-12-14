"""Bounded rational evaluation of a replayed GSMA DAG selection.

A selected root is not the whole claim unless it is the DAG output.
No external execution, arbitrary code, permanent pruning or proof invention.
Selection replay and its resource costs are required on every call.
"""
from fractions import Fraction
from hashlib import sha256
import json
from ._rational_kernel import MAX_OPS, _bounded, _int, _json, _q
from .gsma_index import MAX_WORK, WorkLimit, _Budget
from .gsma_dag import select_verified_dag


def _evaluate_point(program, indices, coordinates, budget, bits):
    """Evaluate one closure using a fresh value map and shared budget."""
    values = {}

    def bounded(value):
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > bits:
            raise ArithmeticError('coefficient limit')
        return value

    for value in coordinates:
        bounded(value)
    for i in indices:
        budget.charge()
        row = program['instructions'][i]
        op = row[0]
        if op == 'var':
            value = coordinates[row[1]]
        elif op == 'const':
            value = _q(row[1])
        elif op == 'neg':
            value = -values[row[1]]
        elif op == 'add':
            value = values[row[1]] + values[row[2]]
        elif op == 'mul':
            value = values[row[1]] * values[row[2]]
        else:
            raise AssertionError('verified instruction invariant')
        values[i] = bounded(value)
    return values


def evaluate_selection(program, expression, receipt, *, dimension, expected_pin,
                       root, point, k=8, max_ops=MAX_OPS, max_index_work=MAX_WORK,
                       max_query_work=MAX_WORK, max_eval_work=1024, max_bits=4096):
    """Evaluate selected roots and their complete prerequisite closure.

    Points are canonical bounded rational strings, not floats. Count one
    evaluation work unit per visited instruction and bound intermediate
    rational numerator/denominator bit lengths. These are not OS limits.
    Caller must provide stable, already authorized inputs while copying.
    """
    d = _int(dimension, 1, 4)
    bits = _int(max_bits, 1, 4096)
    budget = _Budget(_int(max_eval_work, 1, 1024))
    if type(point) is not list or len(point) != d:
        raise ValueError('invalid evaluation point')
    coordinates = tuple(_q(x) for x in point)
    _bounded(program); _bounded(expression); _bounded(receipt)
    program = json.loads(_json(program))
    expression = json.loads(_json(expression))
    receipt = json.loads(_json(receipt))
    point_pin = sha256(_json([str(x) for x in coordinates])).hexdigest()
    checked = select_verified_dag(program, expression, dimension=d,
                                  expected_pin=expected_pin, root=root, k=k,
                                  max_ops=max_ops, max_index_work=max_index_work,
                                  max_query_work=max_query_work)
    out = dict(status='UNRESOLVED', scope='selected_root_evaluation_only',
               program_pin=expected_pin, claim_pin=checked['claim_pin'],
               point_pin=point_pin, selection_status=checked['status'],
               selection_work={name: checked[name] for name in
                               ('verification_work','adapter_work','index_build_work','query_work')
                               if name in checked},
               max_eval_work=max_eval_work, max_bits=bits, evaluation_work=0)
    if checked['status'] != 'SELECTED':
        out['status'] = checked['status']
        out['reason'] = 'selection_not_verified'
        return out
    if _json(checked) != _json(receipt):
        out.update(status='REJECTED', reason='selection_receipt_mismatch')
        return out
    out['selection_pin'] = sha256(_json(checked)).hexdigest()
    selected = checked['selection']
    # Use recomputed, not caller-provided, identifiers; indices increase in
    # dependency order, and all dependencies are included by the index.
    indices = sorted(int(key[1:]) for key in selected['closure'])
    roots = [root] + [int(item['id'][1:]) for item in selected['optional']]
    try:
        values = _evaluate_point(program, indices, coordinates, budget, bits)
        out.update(status='EVALUATED', reason='selected_roots_evaluated',
                   values=[{'id':f'i{i:04d}', 'value':str(values[i])} for i in roots],
                   evaluated_instructions=len(values),
                   whole_output_evaluated=program['output'] in roots)
    except WorkLimit:
        out['reason'] = 'evaluation_budget'
    except ArithmeticError:
        out['reason'] = 'coefficient_limit'
    finally:
        out['evaluation_work'] = budget.used
    return out


def evaluate_batch(program, expression, receipt, *, dimension, expected_pin,
                   root, points, k=8, max_ops=MAX_OPS, max_index_work=MAX_WORK,
                   max_query_work=MAX_WORK, max_eval_work=65536, max_bits=4096,
                   max_result_bytes=1048576):
    """Replay once per bounded batch; evaluate each point with fresh values.

    No reusable trust token or persistent cache. The evaluation budget is
    cumulative across points, and the result byte limit covers canonical
    JSON of the rows list (not the small fixed-size metadata envelope).
    A failure exposes no point values, including earlier completed rows.
    Caller must provide stable, already authorized inputs while copying.
    """
    d = _int(dimension, 1, 4)
    bits = _int(max_bits, 1, 4096)
    budget = _Budget(_int(max_eval_work, 1, 65536))
    byte_limit = _int(max_result_bytes, 2, 1048576)
    if type(points) is not list or not 1 <= len(points) <= 64:
        raise ValueError('invalid batch size')
    coordinates = []
    for point in points:
        if type(point) is not list or len(point) != d:
            raise ValueError('invalid evaluation point')
        coordinates.append(tuple(_q(x) for x in point))
    _bounded(program); _bounded(expression); _bounded(receipt)
    program = json.loads(_json(program))
    expression = json.loads(_json(expression))
    receipt = json.loads(_json(receipt))
    batch_pin = sha256(_json([[str(x) for x in point] for point in coordinates])).hexdigest()
    checked = select_verified_dag(program, expression, dimension=d,
                                  expected_pin=expected_pin, root=root, k=k,
                                  max_ops=max_ops, max_index_work=max_index_work,
                                  max_query_work=max_query_work)
    out = dict(status='UNRESOLVED', scope='selected_root_batch_evaluation_only',
               program_pin=expected_pin, claim_pin=checked['claim_pin'],
               batch_pin=batch_pin, point_count=len(coordinates),
               selection_status=checked['status'],
               selection_work={name: checked[name] for name in
                               ('verification_work','adapter_work','index_build_work','query_work')
                               if name in checked},
               max_eval_work=max_eval_work, max_bits=bits,
               max_result_bytes=byte_limit, evaluation_work=0)
    if checked['status'] != 'SELECTED':
        out.update(status=checked['status'], reason='selection_not_verified')
        return out
    if _json(checked) != _json(receipt):
        out.update(status='REJECTED', reason='selection_receipt_mismatch')
        return out
    out['selection_pin'] = sha256(_json(checked)).hexdigest()
    selected = checked['selection']
    indices = sorted(int(key[1:]) for key in selected['closure'])
    roots = [root] + [int(item['id'][1:]) for item in selected['optional']]
    rows, encoded_bytes = [], 2
    try:
        for point in coordinates:
            values = _evaluate_point(program, indices, point, budget, bits)
            row = [{'id':f'i{i:04d}', 'value':str(values[i])} for i in roots]
            added = len(_json(row)) + bool(rows)
            if encoded_bytes + added > byte_limit:
                out['reason'] = 'result_byte_limit'
                return out
            rows.append(row)
            encoded_bytes += added
        out.update(status='EVALUATED', reason='selected_roots_batch_evaluated',
                   rows=rows, result_bytes=encoded_bytes,
                   evaluated_instructions=budget.used,
                   whole_output_evaluated=program['output'] in roots)
    except WorkLimit:
        out['reason'] = 'evaluation_budget'
    except ArithmeticError:
        out['reason'] = 'coefficient_limit'
    finally:
        out['evaluation_work'] = budget.used
    return out
