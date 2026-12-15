from scientia_x.reasoning_graph import audit, node
from scientia_x.rdte_residual_algebra import synthesize


def test_exact_shared_factor_and_counterexample_retained():
    residual = [[[1, 2], '1'], [[2, 1], '1']]
    claim = node('claim', dict(dimension=2, left=residual, right=[]))
    result = synthesize(claim)
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert result['costs'][1] < result['costs'][0]
    assert result['original']['status'] == 'EXACT_COUNTEREXAMPLE'
    proof = result['repair_nodes'][-1]
    assert audit(result['repair_nodes'])['statuses'][proof['id']] == 'EXACT_PROOF'
    assert result['work'] <= 100000
    assert synthesize(claim, max_ops=1)['status'] == 'UNRESOLVED_BUDGET'


def test_no_factor_and_original_identity():
    claim = node('claim', dict(dimension=2, left=[[[0, 1], '1'], [[1, 0], '1']], right=[]))
    assert synthesize(claim)['status'] == 'NO_SHARED_FACTOR'
    identity = node('claim', dict(dimension=2, left=[], right=[]))
    assert synthesize(identity)['status'] == 'UNRESOLVED'


def test_dag_cost_independently_recomputed_and_bad_compiler_rejected(monkeypatch):
    from scientia_x import rdte_residual_algebra as algebra
    from scientia_x.computational_dag import compile_dag, verify
    residual = [[[1, 2], '1'], [[2, 1], '1']]
    claim = node('claim', dict(dimension=2, left=residual, right=[]))
    result = algebra.synthesize(claim)
    assert result['costs'] == [5, 3]
    for cost, compiled in zip(result['costs'], result['programs']):
        receipt = verify(compiled['program'], residual, dimension=2,
                         expected_pin=compiled['pin'])
        assert receipt['status'] == 'EXACT_PROOF'
        assert receipt['arithmetic_cost'] == cost

    def wrong(*args, **kwargs):
        return compile_dag([], **kwargs)

    monkeypatch.setattr(algebra, 'compile_dag', wrong)
    assert algebra.synthesize(claim)['status'] == 'UNRESOLVED'


def test_group_factor_with_unshared_term():
    # z + x*y^2 + x^2*y has no common monomial across all terms.
    residual = [[[0, 0, 1], '1'], [[1, 2, 0], '1'], [[2, 1, 0], '1']]
    claim = node('claim', dict(dimension=3, left=residual, right=[]))
    result = synthesize(claim)
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert result['costs'] == [6, 4]
    assert result['original']['status'] == 'EXACT_COUNTEREXAMPLE'
    assert audit(result['repair_nodes'])['statuses'][result['repair_nodes'][-1]['id']] == 'EXACT_PROOF'
    assert result == synthesize(claim)
    assert synthesize(claim, max_ops=10)['status'] == 'UNRESOLVED'


def test_verified_fixed_order_horner_portfolio():
    residual = [[[0, 1, 0, 1], '1'], [[0, 1, 1, 0], '1'],
                [[1, 0, 0, 1], '1'], [[1, 0, 1, 0], '1']]
    claim = node('claim', dict(dimension=4, left=residual, right=[]))
    old = synthesize(claim)
    result = synthesize(claim, search='portfolio')
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert result['costs'][0] == old['costs'][0]
    assert result['costs'][1] < old['costs'][1]
    assert audit(result['repair_nodes'])['statuses'][result['repair_nodes'][-1]['id']] == 'EXACT_PROOF'
    assert result == synthesize(claim, search='portfolio')
    assert synthesize(claim, search='portfolio', max_ops=10)['status'] == 'UNRESOLVED'


def test_independent_grid_checker_and_recurrent_authenticated_replay(tmp_path):
    import pytest
    from scientia_x.dag_grid_verifier import verify_grid
    from scientia_x.rme_state import advance, pin, persist, sign_checkpoint, recover_authenticated
    residual = [[[0, 1, 0, 1], '1'], [[0, 1, 1, 0], '1'],
                [[1, 0, 0, 1], '1'], [[1, 0, 1, 0], '1']]
    claim = node('claim', dict(dimension=4, left=residual, right=[]))
    candidate = synthesize(claim, search='portfolio')
    for cost, compiled in zip(candidate['costs'], candidate['programs']):
        result = verify_grid(compiled['program'], residual, compiled['pin'])
        assert result['status'] == 'EXACT_GRID_PROOF'
        assert result['points'] == 11 and result['arithmetic_cost'] == cost
        assert verify_grid(compiled['program'], [], compiled['pin'])['status'] == 'COUNTEREXAMPLE'
        assert verify_grid(compiled['program'], residual, compiled['pin'], max_work=1)['status'] == 'UNRESOLVED'
        with pytest.raises(ValueError, match='pin'):
            verify_grid(compiled['program'], residual, '0'*64)
    root, _ = advance(None, None, candidate['original']['nodes'])
    head, receipt = advance(root, pin(root), candidate['repair_nodes'])
    assert receipt['statuses'][candidate['original']['nodes'][-1]['id']] == 'EXACT_COUNTEREXAMPLE'
    for raw in (root, head):
        persist(tmp_path, raw, pin(raw))
    key, stream = b'z'*32, 'f'*64
    ticket = sign_checkpoint(pin(head), stream=stream, epoch=2, trust_history=[(), ()], key=key)
    assert recover_authenticated(tmp_path, ticket, stream=stream, minimum_epoch=2,
                                 minimum_head=pin(root), trust_history=[(), ()], key=key) == (head, receipt)


def test_separable_portfolio_and_mandatory_independent_replay(monkeypatch):
    from scientia_x import rdte_residual_algebra as algebra
    residual = [[[0, 1, 0, 1], '1'], [[0, 1, 1, 0], '1'],
                [[1, 0, 0, 1], '1'], [[1, 0, 1, 0], '1']]
    claim = node('claim', dict(dimension=4, left=residual, right=[]))
    result = algebra.synthesize(claim, search='portfolio', independent=True)
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert result['costs'] == [7, 3]
    assert [r['status'] for r in result['independent_grid']] == ['EXACT_GRID_PROOF']*2
    assert result['work'] <= 100000
    assert result['work'] > algebra.synthesize(claim, search='portfolio')['work']
    monkeypatch.setattr(algebra, 'verify_grid', lambda *args, **kw: dict(status='COUNTEREXAMPLE', work=1))
    refused = algebra.synthesize(claim, search='portfolio', independent=True)
    assert refused['status'] == 'UNRESOLVED' and 'programs' not in refused
