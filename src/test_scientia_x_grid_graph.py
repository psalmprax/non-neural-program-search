"""Independent exact grid certificates can be replayed as proof graph nodes."""
import pytest
from scientia_x import reasoning_graph as graph
from scientia_x.computational_dag import compile_dag
from scientia_x.rdte_residual_algebra import synthesize


def _claim(left, right):
    return graph.node('claim', dict(dimension=2, left=left, right=right))


def _certificate(claim, program, mode='auto'):
    return graph.node('grid_identity', dict(program=program['program'],
                     program_pin=program['program_pin'], grid_mode=mode), [claim['id']])


def test_grid_graph_proof_rejection_revocation_and_budget():
    terms = [[[0, 1], '1'], [[1, 0], '1']]
    program = compile_dag(terms, dimension=2)
    claim = _claim(terms, terms)
    for mode in ('degree', 'support', 'auto'):
        proof = _certificate(claim, program, mode)
        checked = graph.audit([claim, proof])
        assert checked['statuses'][proof['id']] == 'EXACT_PROOF'
        assert checked['conclusions'][proof['id']] == claim['id']
        assert graph.audit([proof, claim]) == checked
        assert graph.audit([claim, proof], revoked_ids=[claim['id']])['statuses'][proof['id']] == 'QUARANTINED'
        assert graph.audit([claim, proof], max_ops=1)['statuses'][proof['id']] == 'BUDGET_EXHAUSTED'
        wrong = _claim(terms, [])
        bad = _certificate(wrong, program, mode)
        assert graph.audit([wrong, bad])['statuses'][bad['id']] == 'REJECTED'


def test_grid_graph_requires_canonical_leaf_and_commitment():
    terms = [[[1, 0], '1']]
    program = compile_dag(terms, dimension=2)
    claim = _claim(terms, terms)
    bad = _certificate(claim, dict(program, program_pin='0'*64))
    with pytest.raises(ValueError, match='commitment'):
        graph.audit([claim, bad], revoked_ids=[claim['id']])
    bad = _certificate(claim, program, 'invalid')
    with pytest.raises(ValueError, match='grid mode'):
        graph.audit([claim, bad])
    expression = _claim(terms, ['add', terms, []])
    bad = _certificate(expression, program)
    with pytest.raises(ValueError, match='polynomial'):
        graph.audit([expression, bad])


def test_grid_graph_transitivity_and_replayed_synthesis():
    terms = [[[1, 2], '1'], [[2, 1], '1']]
    original = _claim(terms, [])
    result = synthesize(original, independent=True, independent_grid_mode='auto')
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    nodes = result['independent_grid_nodes']
    assert len(nodes) == 3
    checked = graph.audit(nodes)
    assert all(checked['statuses'][n['id']] == 'EXACT_PROOF' for n in nodes[1:])
    assert checked['work'] == sum(r['work'] for r in result['independent_grid'])
    assert {n['payload']['program_pin'] for n in nodes[1:]} == {p['pin'] for p in result['programs']}
    target = _claim(terms, terms)
    transitive = graph.node('transitive', {}, [target['id'], nodes[1]['id'], nodes[2]['id']])
    assert graph.audit(nodes+[transitive])['statuses'][transitive['id']] == 'EXACT_PROOF'
    assert graph.audit(nodes+[transitive], revoked_ids=[nodes[1]['id']])['statuses'][transitive['id']] == 'QUARANTINED'


def test_grid_replay_does_not_use_primary_polynomial_evaluator(monkeypatch):
    terms = [[[0, 1], '2'], [[1, 0], '1/3']]
    program = compile_dag(terms, dimension=2)
    claim = _claim(terms, terms)
    proof = _certificate(claim, program)

    def forbidden(*args, **kwargs):
        pytest.fail('primary symbolic evaluator reached')

    monkeypatch.setattr(graph, '_verify_dag', forbidden)
    monkeypatch.setattr(graph, '_normal', forbidden)
    checked = graph.audit([claim, proof])
    assert checked['statuses'][proof['id']] == 'EXACT_PROOF'
