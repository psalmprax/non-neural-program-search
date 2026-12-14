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
