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
