"""Production-path regression controls for commitment consistency and grid routing."""
import pytest
from scientia_x import computational_dag as dag, reasoning_graph as graph
from scientia_x import rdte_residual_algebra as algebra
from scientia_x import obstruction_reasoning as obstruction


def test_primary_dag_pin_binds_evaluated_snapshot(monkeypatch):
    program = dag.compile_dag([[[0], '1']], dimension=1)
    rows = program['program']['instructions']
    original_pin = dag.pin

    def mutate(value):
        digest = original_pin(value)
        rows[0][1] = '2'
        return digest

    monkeypatch.setattr(dag, 'pin', mutate)
    receipt = dag.verify(program['program'], [[[0], '2']], dimension=1,
                         expected_pin=program['program_pin'])
    assert receipt['status'] == 'REJECTED'
    assert rows[0][1] == '2'


def test_graph_commitment_binds_replayed_claim(monkeypatch):
    claim = graph.node('claim', dict(dimension=1, left=[[[0], '1']], right=[]))
    proof = graph.node('identity', {}, [claim['id']])
    original_node = graph.node

    def mutate(kind, payload, dependencies=()):
        record = original_node(kind, payload, dependencies)
        if kind == 'identity':
            claim['payload']['right'] = [[[0], '1']]
        return record

    monkeypatch.setattr(graph, 'node', mutate)
    receipt = graph.audit([claim, proof])
    assert receipt['statuses'][proof['id']] == 'REJECTED'
    assert claim['payload']['right'] == [[[0], '1']]


def test_obstruction_claim_snapshot_retains_original_falsification(monkeypatch):
    claim = graph.node('claim', dict(dimension=1, left=[[[0], '1']], right=[]))
    original_node = obstruction.node

    def mutate(kind, payload, dependencies=()):
        record = original_node(kind, payload, dependencies)
        if kind == 'claim':
            claim['payload']['right'] = [[[0], '1']]
        return record

    monkeypatch.setattr(obstruction, 'node', mutate)
    result = obstruction.diagnose(claim)
    assert result['status'] == 'EXACT_COUNTEREXAMPLE'
    assert result['repair_status'] == 'EXACT_PROOF'
    assert graph.audit(result['nodes'])['statuses'][result['nodes'][-1]['id']] == 'EXACT_COUNTEREXAMPLE'
    assert claim['payload']['right'] == [[[0], '1']]


def test_independent_grid_mode_in_real_synthesis():
    residual = sorted([[[0,0,6], '1'], [[6,0,0], '1'], [[1,1,0], '1'], [[2,1,0], '1']])
    claim = graph.node('claim', dict(dimension=3, left=residual, right=[]))
    baseline = algebra.synthesize(claim, search='portfolio', independent=True)
    automatic = algebra.synthesize(claim, search='portfolio', independent=True,
                                   independent_grid_mode='auto')
    assert baseline['status'] == automatic['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert baseline['programs'] == automatic['programs']
    assert automatic['original']['status'] == 'EXACT_COUNTEREXAMPLE'
    assert all(r['status'] == 'EXACT_GRID_PROOF' for r in automatic['independent_grid'])
    assert any(r['selected_grid'] == 'support' for r in automatic['independent_grid'])
    assert automatic['work'] < baseline['work']
    tight = automatic['work']
    assert algebra.synthesize(claim, search='portfolio', independent=True,
                              independent_grid_mode='auto', max_ops=tight)['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert algebra.synthesize(claim, search='portfolio', independent=True,
                              max_ops=tight)['status'] == 'UNRESOLVED'
    assert algebra.synthesize(claim, search='portfolio', independent=True,
                              independent_grid_mode='support', max_ops=1)['status'] == 'UNRESOLVED_BUDGET'
    with pytest.raises(ValueError):
        algebra.synthesize(claim, independent_grid_mode='auto')
    with pytest.raises(ValueError):
        algebra.synthesize(claim, independent=True, independent_grid_mode='invalid')


def test_bounded_snapshot_rejects_noncanonical_values():
    from scientia_x._rational_kernel import _snapshot
    original = {'a': [[1, 'a', None, True]]}
    copy = _snapshot(original)
    assert copy == original and copy is not original and copy['a'][0] is not original['a'][0]
    for value in ((1,), {'a': object()}, {'a': 'x'*513}, [0]*1025, {'a': 1<<65}):
        with pytest.raises(ValueError):
            _snapshot(value)
    cycle = []
    cycle.append(cycle)
    with pytest.raises(ValueError):
        _snapshot(cycle)


def test_audit_freezes_validated_trust_pins(monkeypatch):
    trusted = ['a'*64]
    evidence = graph.node('evidence', dict(pin='b'*64, scope='statistical'))
    original_pin = graph._pin

    def mutate(value):
        valid = original_pin(value)
        if value == 'a'*64:
            trusted[0] = 'b'*64
        return valid

    monkeypatch.setattr(graph, '_pin', mutate)
    assert graph.audit([evidence], trusted_pins=trusted)['statuses'][evidence['id']] == 'UNRESOLVED'
    assert trusted == ['b'*64]


def test_synthesis_keeps_original_claim_after_diagnosis(monkeypatch):
    residual = [[[1,2], '1'], [[2,1], '1']]
    claim = graph.node('claim', dict(dimension=2, left=residual, right=[]))
    original_diagnose = algebra.diagnose

    def mutate(value, **kwargs):
        result = original_diagnose(value, **kwargs)
        claim['payload']['right'] = residual
        return result

    monkeypatch.setattr(algebra, 'diagnose', mutate)
    result = algebra.synthesize(claim, independent=True)
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert result['original']['nodes'][0]['payload']['right'] == []
    assert graph.audit(result['repair_nodes'])['statuses'][result['repair_nodes'][-1]['id']] == 'EXACT_PROOF'
    assert claim['payload']['right'] == residual
