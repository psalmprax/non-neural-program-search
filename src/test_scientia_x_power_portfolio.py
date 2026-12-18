"""Bounded power lowering and verified direct DAG optimization."""
from itertools import combinations

import pytest
from scientia_x import computational_dag as dag, rdte_residual_algebra as algebra
from scientia_x.dag_grid_verifier import verify_grid
from scientia_x.reasoning_graph import audit, node


def test_power_lowering_exact_for_bounded_exponents():
    x = [[[1], '1']]
    for k, expected in enumerate((0, 0, 1, 2, 2, 3, 3)):
        terms = [[[k], '1']]
        for expression in (terms, ['pow', x, k]):
            c = dag.compile_dag(expression, dimension=1, power_strategy='binary')
            assert c['status'] == 'COMPILED'
            assert c['shared_cost'] == expected
            assert dag.verify(c['program'], terms, dimension=1,
                              expected_pin=c['program_pin'])['status'] == 'EXACT_PROOF'
            assert verify_grid(c['program'], terms, c['program_pin'])['status'] == 'EXACT_GRID_PROOF'
    with pytest.raises(ValueError):
        dag.compile_dag(x, dimension=1, power_strategy='unknown')


def test_dag_portfolio_finds_gain_without_shared_factor():
    terms = [[[6], '1']]
    claim = node('claim', dict(dimension=1, left=terms, right=[]))
    assert algebra.synthesize(claim)['status'] == 'NO_SHARED_FACTOR'
    result = algebra.synthesize(claim, search='dag_portfolio', independent=True,
                                independent_grid_mode='auto')
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    assert result['costs'] == [5, 3] and result['power_strategy'] == 'binary'
    assert result['original']['status'] == 'EXACT_COUNTEREXAMPLE'
    assert audit(result['repair_nodes'])['statuses'][result['repair_nodes'][-1]['id']] == 'EXACT_PROOF'
    replay = audit(result['independent_grid_nodes'])
    assert all(replay['statuses'][p['id']] == 'EXACT_PROOF' for p in result['independent_grid_nodes'][1:])
    assert algebra.synthesize(claim, search='dag_portfolio', independent=True,
                              independent_grid_mode='auto') == result
    assert algebra.synthesize(claim, search='dag_portfolio', max_ops=10)['status'] == 'UNRESOLVED'


def test_portfolio_retains_baseline_and_exact_replay_on_all_power_subsets():
    # All 63 nonempty subsets of powers 1..6; exact signed coefficients.
    for size in range(1, 7):
        for powers in combinations(range(1, 7), size):
            terms = [[[k], '1' if k % 2 else '-2/3'] for k in powers]
            claim = node('claim', dict(dimension=1, left=terms, right=[]))
            result = algebra.synthesize(claim, search='dag_portfolio', independent=True)
            assert result['status'] in ('EXACT_COMPRESSED_REPAIR', 'EXACT_NO_COST_GAIN')
            assert result['costs'][1] <= result['costs'][0]
            assert all(r['status'] == 'EXACT_GRID_PROOF' for r in result['independent_grid'])
            assert result['work'] <= 100000


def test_dag_portfolio_rejects_bad_binary_compiler(monkeypatch):
    terms = [[[6], '1']]
    claim = node('claim', dict(dimension=1, left=terms, right=[]))
    original = dag.compile_dag
    def corrupt(expression, **kwargs):
        if kwargs.get('power_strategy') == 'binary':
            return original([], **kwargs)
        return original(expression, **kwargs)
    monkeypatch.setattr(algebra, 'compile_dag', corrupt)
    result = algebra.synthesize(claim, search='dag_portfolio', independent=True)
    assert result['status'] == 'UNRESOLVED' and 'programs' not in result


def test_direct_portfolio_reuses_only_invocation_local_primary_proof(monkeypatch):
    terms = [[[2], '1']]
    claim = node('claim', dict(dimension=1, left=terms, right=[]))
    primary_calls, grid_calls = [], []
    original_primary, original_grid = algebra.verify, algebra.verify_grid

    def counted_primary(program, expression, **kwargs):
        primary_calls.append(kwargs['expected_pin'])
        return original_primary(program, expression, **kwargs)

    def counted_grid(program, expression, pin, **kwargs):
        grid_calls.append(pin)
        return original_grid(program, expression, pin, **kwargs)

    monkeypatch.setattr(algebra, 'verify', counted_primary)
    monkeypatch.setattr(algebra, 'verify_grid', counted_grid)
    first = algebra.synthesize(claim, search='dag_portfolio', independent=True)
    assert first['status'] == 'EXACT_NO_COST_GAIN'
    assert first['costs'] == [1, 1]
    assert len(primary_calls) == 1
    assert len(grid_calls) == 2
    assert first['programs'][0] == first['programs'][1]
    assert all(r['status'] == 'EXACT_GRID_PROOF' for r in first['independent_grid'])
    second = algebra.synthesize(claim, search='dag_portfolio', independent=True)
    assert second == first
    assert len(primary_calls) == 2 and len(grid_calls) == 4


@pytest.mark.parametrize('corruption', ['distinct_program', 'wrong_pin', 'bool_operand', 'invalid_pin'])
def test_direct_portfolio_cache_does_not_accept_forged_candidate(monkeypatch, corruption):
    terms = [[[2], '1']]
    claim = node('claim', dict(dimension=1, left=terms, right=[]))
    original = dag.compile_dag

    def corrupt(expression, **kwargs):
        result = original(expression, **kwargs)
        if kwargs.get('power_strategy') == 'binary':
            if corruption == 'distinct_program':
                result['program'] = original([[[1], '1']], **kwargs)['program']
            elif corruption == 'wrong_pin':
                result['program_pin'] = '0'*64
            elif corruption == 'bool_operand':
                result['program']['instructions'][-1][1] = False
            else:
                result['program_pin'] = []
        return result

    monkeypatch.setattr(algebra, 'compile_dag', corrupt)
    result = algebra.synthesize(claim, search='dag_portfolio', independent=True)
    assert result['status'] == 'UNRESOLVED'
    assert 'programs' not in result and 'independent_grid' not in result


@pytest.mark.parametrize('search', ['factor', 'portfolio', 'dag_portfolio'])
@pytest.mark.parametrize('terms', [
    [[[2], '1'], [[3], '-2/3'], [[4], '1']],
    [[[1], '1'], [[2], '1']],
])
def test_streamed_winner_matches_full_verified_candidate_order(monkeypatch, search, terms):
    claim = node('claim', dict(dimension=1, left=terms, right=[]))
    compiled_candidates = []
    original = dag.compile_dag

    def record(expression, **kwargs):
        compiled = original(expression, **kwargs)
        assert compiled['status'] == 'COMPILED'
        compiled_candidates.append((expression, kwargs.get('power_strategy', 'linear'), compiled))
        return compiled

    monkeypatch.setattr(algebra, 'compile_dag', record)
    result = algebra.synthesize(claim, search=search, independent=True)
    assert result['status'] in ('EXACT_COMPRESSED_REPAIR', 'EXACT_NO_COST_GAIN')
    residual = result['original']['residual']
    verified_costs = []
    for _, _, compiled in compiled_candidates:
        checked = dag.verify(compiled['program'], residual, dimension=1,
                             expected_pin=compiled['program_pin'])
        assert checked['status'] == 'EXACT_PROOF'
        verified_costs.append(checked['arithmetic_cost'])
    first = 0 if search == 'dag_portfolio' else 1
    winner = min(range(first, len(verified_costs)), key=lambda i: (verified_costs[i], i))
    expression, strategy, selected = compiled_candidates[winner]
    assert result['factor'] == expression
    assert result['costs'] == [verified_costs[0], verified_costs[winner]]
    assert result['programs'][1] == dict(program=selected['program'], pin=selected['program_pin'])
    assert all(r['status'] == 'EXACT_GRID_PROOF' for r in result['independent_grid'])
    if search == 'dag_portfolio':
        assert result['power_strategy'] == strategy


def test_shared_power_lowering_exact_for_all_target_subsets():
    for mask in range(32):
        exponents = [1] + [k for k in range(2, 7) if mask & (1 << (k - 2))]
        terms = [[[k], '1'] for k in exponents]
        result = dag.compile_dag(terms, dimension=1, power_strategy='shared')
        assert result['status'] == 'COMPILED'
        program, pin = result['program'], result['program_pin']
        assert dag.verify(program, terms, dimension=1, expected_pin=pin)['status'] == 'EXACT_PROOF'
        assert verify_grid(program, terms, pin)['status'] == 'EXACT_GRID_PROOF'


def test_shared_power_lowering_accounts_for_planning_and_respects_budget():
    terms = [[[k], '1'] for k in (1, 3, 5)]
    binary = dag.compile_dag(terms, dimension=1, power_strategy='binary')
    shared = dag.compile_dag(terms, dimension=1, power_strategy='shared')
    assert (binary['shared_cost'], binary['work']) == (6, 11)
    assert (shared['shared_cost'], shared['work']) == (5, 10)
    assert dag.compile_dag(terms, dimension=1, power_strategy='shared',
                           max_ops=9)['status'] == 'UNRESOLVED'
