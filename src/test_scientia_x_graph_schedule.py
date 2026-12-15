"""Preserve sorted readiness waves and exact budget allocation."""
from random import Random
import pytest
from scientia_x import reasoning_graph as graph
from scientia_x import rme_state as state


def _scan_layers(table):
    remaining, done = set(table), set()
    while remaining:
        ready = sorted(i for i in remaining if all(d in done for d in table[i]['dependencies']))
        if not ready:
            raise ValueError('cyclic graph')
        yield ready
        done.update(ready)
        remaining.difference_update(ready)


def test_indexed_layers_match_scan_and_reject_cycles():
    rng = Random(2601)
    for size in (1, 2, 8, 32, 128, 256):
        for _ in range(12):
            keys = rng.sample(range(10000), size)
            table = {}
            for i, key in enumerate(keys):
                count = rng.randrange(min(i, 8)+1)
                table[key] = dict(dependencies=rng.sample(keys[:i], count))
            assert list(graph._dependency_layers(table)) == list(_scan_layers(table))
    cycle = {0: dict(dependencies=[1]), 1: dict(dependencies=[0])}
    with pytest.raises(ValueError, match='cyclic'):
        list(graph._dependency_layers(cycle))
    partial = cycle | {2: dict(dependencies=[])}
    layers = graph._dependency_layers(partial)
    assert next(layers) == [2]
    with pytest.raises(ValueError, match='cyclic'):
        next(layers)


def _proof_chain(length):
    # Distinct but equal constant expressions; each transitive proof depends
    # on the preceding proof and a new identity, producing a deep valid DAG.
    # Keep each expression shallow while making its representation distinct.
    exprs = [[[[0], '1']]] + [
        ['add', [[[0], str(i+2)]], [[[0], str(-i-1)]]]
        for i in range(length)]
    nodes = {}
    def add(kind, payload, dependencies=()):
        n = graph.node(kind, payload, dependencies)
        nodes[n['id']] = n
        return n['id']
    initial = add('claim', dict(dimension=1, left=exprs[0], right=exprs[0]))
    previous = add('identity', {}, [initial])
    for i in range(length):
        local = add('claim', dict(dimension=1, left=exprs[i], right=exprs[i+1]))
        step = add('identity', {}, [local])
        target = add('claim', dict(dimension=1, left=exprs[0], right=exprs[i+1]))
        previous = add('transitive', {}, [target, previous, step])
    return list(nodes.values()), previous


def test_audit_receipt_and_recurrent_snapshot_compatibility(monkeypatch):
    nodes, last = _proof_chain(60)
    assert len(nodes) <= graph.MAX_NODES
    indexed = graph.audit(nodes)
    assert indexed['statuses'][last] == 'EXACT_PROOF'
    expected = {}
    for limit in (1, 20, 200, indexed['work']-1, indexed['work'], 100000):
        expected[limit] = graph.audit(nodes, max_ops=limit)
    snapshot, receipt = state.advance(None, None, nodes)
    with monkeypatch.context() as m:
        m.setattr(graph, '_dependency_layers', _scan_layers)
        for limit, result in expected.items():
            old = graph.audit(list(reversed(nodes)), max_ops=limit)
            assert old == result
            assert list(old['statuses']) == list(result['statuses'])
        assert state.advance(None, None, nodes) == (snapshot, receipt)
        assert state.replay_chain([snapshot], state.pin(snapshot), trust_history=[()]) == receipt
