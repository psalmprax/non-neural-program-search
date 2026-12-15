"""GSMA scheduling over a pinned, exactly verified arithmetic DAG.

Selection metadata is not a proof, execution plan, or pruning certificate.
Only already authorized input may be supplied. A stable local snapshot is
required during input serialization; no filesystem or network isolation.
"""
from hashlib import sha256
import json
from ._rational_kernel import MAX_OPS, _bounded, _int, _json
from .computational_dag import verify
from .gsma_index import MAX_WORK, Object, StructuralIndex, WorkLimit, _Budget


def select_verified_dag(program, expression, *, dimension, expected_pin, root,
                        k=8, max_ops=MAX_OPS, max_index_work=MAX_WORK,
                        max_query_work=MAX_WORK):
    """Verify first, then retrieve structural neighbors of one instruction.

    Arithmetic replay, index construction and selection use separate counted
    budgets. Index budget includes adapter traversal. Serialization, sorting
    and allocation are bounded structurally but not fully metered.
    """
    d = _int(dimension, 1, 4)
    _int(k, 0, 64)
    _int(root, 0, 1023)
    adapter = _Budget(max_index_work)
    _Budget(max_query_work)
    _bounded(program)
    _bounded(expression)
    program = json.loads(_json(program))
    expression = json.loads(_json(expression))
    checked = verify(program, expression, dimension=d, expected_pin=expected_pin,
                     max_ops=max_ops)
    out = dict(status='UNRESOLVED', program_pin=expected_pin,
               claim_pin=sha256(_json([d, expression])).hexdigest(),
               verification_status=checked['status'],
               verification_work=checked['work'], scope='verified_dag_scheduling_only',
               query=dict(root=root, k=k, max_ops=max_ops, max_index_work=max_index_work,
                          max_query_work=max_query_work))
    if checked['status'] != 'EXACT_PROOF':
        if checked['status'] == 'REJECTED':
            out['status'] = 'REJECTED'
        return out
    rows = program['instructions']
    _int(root, 0, len(rows)-1)
    objects, support = [], []
    def key(i):
        return f'i{i:04d}'
    try:
        for i, row in enumerate(rows):
            op = row[0]
            refs = row[1:] if op in ('add', 'mul', 'neg') else []
            adapter.charge(1 + len(refs))
            if op == 'var':
                variables = {row[1]}
            else:
                variables = set()
                for ref in refs:
                    adapter.charge(len(support[ref]))
                    variables.update(support[ref])
            support.append(variables)
            tags = ('op:' + op,) + tuple(f'var:{v}' for v in sorted(variables))
            objects.append(Object(key(i), f'Q:dag:{d}', tags,
                                  tuple(key(j) for j in sorted(set(refs)))))
    except WorkLimit:
        out.update(reason='index_budget', adapter_work=adapter.used, index_build_work=0)
        return out
    remaining = adapter.limit - adapter.used
    if not remaining:
        out.update(reason='index_budget', adapter_work=adapter.used, index_build_work=0)
        return out
    try:
        index = StructuralIndex(objects, max_work=remaining)
    except WorkLimit as exc:
        out.update(reason='index_budget', adapter_work=adapter.used,
                   index_build_work=exc.used)
        return out
    out.update(adapter_work=adapter.used, index_build_work=index.build_work)
    selected = index.select(key(root), k=k, max_work=max_query_work)
    out['query_work'] = selected['work']
    if selected['status'] != 'SELECTED':
        out['reason'] = 'query_budget'
        return out
    out.update(status='SELECTED', selection=selected)
    return out


def replay_selection(program, expression, receipt, *, dimension, expected_pin,
                     root, k=8, max_ops=MAX_OPS, max_index_work=MAX_WORK,
                     max_query_work=MAX_WORK):
    """Recompute selection against externally supplied claim, pin and limits."""
    _bounded(receipt)
    actual = select_verified_dag(program, expression, dimension=dimension,
                                 expected_pin=expected_pin, root=root, k=k,
                                 max_ops=max_ops, max_index_work=max_index_work,
                                 max_query_work=max_query_work)
    return actual['status'] == 'SELECTED' and _json(actual) == _json(receipt)
