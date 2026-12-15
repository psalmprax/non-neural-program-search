"""Independent exact grid controls; no shared symbolic proof kernel."""
import hashlib
import itertools
import json
from math import comb
from random import Random

import pytest
from scientia_x import dag_grid_verifier as grid


def pin(program):
    return hashlib.sha256(json.dumps(program, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True).encode('ascii')).hexdigest()


def program_for(terms, dimension):
    """Independent fixture builder for a canonical hash-consed DAG."""
    instructions, index = [], {}

    def emit(*row):
        if row not in index:
            index[row] = len(instructions)
            instructions.append(list(row))
        return index[row]

    def binary(op, a, b):
        return emit(op, *sorted((a, b)))

    roots = []
    for powers, coefficient in terms:
        factors = []
        for axis, power in enumerate(powers):
            if power:
                variable = emit('var', axis)
                root = variable
                for _ in range(power-1):
                    root = binary('mul', root, variable)
                factors.append(root)
        if coefficient != '1' or not factors:
            factors.append(emit('const', coefficient))
        root = factors[0]
        for factor in factors[1:]:
            root = binary('mul', root, factor)
        roots.append(root)
    if not roots:
        roots.append(emit('const', '0'))
    output = roots[0]
    for root in roots[1:]:
        output = binary('add', output, root)
    return dict(schema='rme-arithmetic-dag-v1', dimension=dimension,
                instructions=instructions, output=output)


def test_total_degree_grid_proves_under_previous_cartesian_budget():
    polynomial = sorted([[list(6 if i == axis else 0 for i in range(4)), '1']
                         for axis in range(4)])
    program = program_for(polynomial, 4)
    receipt = grid.verify_grid(program, polynomial, pin(program), max_work=12000)
    assert receipt['status'] == 'EXACT_GRID_PROOF'
    assert receipt['points'] == comb(10, 4) == 210
    assert receipt['work'] == 210*(len(program['instructions'])+4*6)
    assert receipt['work'] <= 12000
    assert 7**4*(len(program['instructions'])+4*6) > 12000
    assert grid.verify_grid(program, polynomial, pin(program),
                            max_work=receipt['work']-1)['status'] == 'UNRESOLVED'
    wrong = [term[:] for term in polynomial]
    wrong[0] = [wrong[0][0], '2']
    assert grid.verify_grid(program, wrong, pin(program), max_work=12000)['status'] == 'COUNTEREXAMPLE'


def test_pin_binds_executed_snapshot(monkeypatch):
    program = program_for([[[0], '1']], 1)
    modified = program_for([[[0], '2']], 1)
    modified_pin = pin(modified)
    original_dumps = json.dumps

    def mutate(value, *args, **kwargs):
        # Deterministic mutation at the boundary between validation and pinning.
        program['instructions'][0][1] = '2'
        return original_dumps(value, *args, **kwargs)

    monkeypatch.setattr(grid.json, 'dumps', mutate)
    with pytest.raises(ValueError, match='pin mismatch'):
        grid.verify_grid(program, [[[0], '1']], modified_pin)
    assert program['instructions'][0][1] == '2'


def test_random_exact_polynomials_and_changed_targets():
    rng = Random(2048)
    for dimension in range(1, 5):
        exponents = [e for e in itertools.product(range(4), repeat=dimension) if sum(e) <= 3]
        for _ in range(12):
            terms = [[list(e), rng.choice(['1', '-2', '1/3', '-5/7'])]
                     for e in sorted(rng.sample(exponents, min(5, len(exponents))))]
            program = program_for(terms, dimension)
            receipt = grid.verify_grid(program, terms, pin(program))
            assert receipt['status'] == 'EXACT_GRID_PROOF'
            assert receipt['points'] <= comb(3+dimension, dimension)
            changed = terms[1:]
            assert grid.verify_grid(program, changed, pin(program))['status'] == 'COUNTEREXAMPLE'


def test_mixed_axis_and_total_degree_bounds():
    terms = [[[0, 0, 2], '1'], [[0, 1, 0], '1'], [[4, 0, 0], '1']]
    program = program_for(terms, 3)
    result = grid.verify_grid(program, terms, pin(program))
    points = sum(sum(p) <= 4 for p in itertools.product(range(5), range(2), range(3)))
    assert result['status'] == 'EXACT_GRID_PROOF' and result['points'] == points
    # The polynomial vanishes at all points of total degree < 4, but not at
    # x=4. An undersized simplex would incorrectly accept it as zero.
    vanishing = [[[1], '-6'], [[2], '11'], [[3], '-6'], [[4], '1']]
    program = program_for(vanishing, 1)
    result = grid.verify_grid(program, [], pin(program))
    assert result['status'] == 'COUNTEREXAMPLE' and result['witness'] == [4]


def test_degenerate_constant_and_malformed_programs():
    for terms in ([], [[[0, 0], '-5/7']]):
        program = program_for(terms, 2)
        result = grid.verify_grid(program, terms, pin(program))
        assert result['status'] == 'EXACT_GRID_PROOF' and result['points'] == 1
    program = program_for([[[1], '1']], 1)
    with pytest.raises(ValueError):
        grid.verify_grid(program, [[[True], '1']], pin(program))
    program['instructions'][0][1] = True
    with pytest.raises(ValueError):
        grid.verify_grid(program, [[[1], '1']], pin(program))


def test_support_grid_sparse_powers_and_budget():
    terms = sorted([[list(6 if i == axis else 0 for i in range(4)), '1']
                    for axis in range(4)])
    program = program_for(terms, 4)
    result = grid.verify_grid(program, terms, pin(program), max_work=5000, grid_mode='support')
    assert result['status'] == 'EXACT_GRID_PROOF'
    assert result['points'] == 25
    assert 0 < result['planning_work'] < result['work'] <= 5000
    assert result['work'] < grid.verify_grid(program, terms, pin(program))['work']
    assert grid.verify_grid(program, terms, pin(program), max_work=1, grid_mode='support')['status'] == 'UNRESOLVED'
    assert grid.verify_grid(program, terms[1:], pin(program), grid_mode='support')['status'] == 'COUNTEREXAMPLE'


def test_support_grid_products_and_exact_fallback():
    # Product support must include every mixed-variable monomial, not just
    # the union of the supports of its factors.
    terms = [[[0, 2], '1'], [[1, 1], '2'], [[2, 0], '1']]
    program = dict(schema='rme-arithmetic-dag-v1', dimension=2,
                   instructions=[['var', 0], ['var', 1], ['add', 0, 1], ['mul', 2, 2]], output=3)
    result = grid.verify_grid(program, terms, pin(program), grid_mode='support')
    assert result['status'] == 'EXACT_GRID_PROOF' and result['points'] == 6
    wrong = [terms[0], [[1, 1], '1'], terms[2]]
    assert grid.verify_grid(program, wrong, pin(program), grid_mode='support')['status'] == 'COUNTEREXAMPLE'
    # Force the bounded planner to fall back, without changing proof semantics.
    result = grid.verify_grid(program, terms, pin(program), grid_mode='support', max_boxes=1)
    assert result['status'] == 'EXACT_GRID_PROOF' and result['support_fallback']
    assert result['points'] == 6


def test_support_grid_randomized_controls():
    rng = Random(1117)
    for dimension in range(1, 5):
        exponents = [e for e in itertools.product(range(4), repeat=dimension) if sum(e) <= 3]
        for _ in range(10):
            terms = [[list(e), rng.choice(['1', '-2', '1/3', '-5/7'])]
                     for e in sorted(rng.sample(exponents, min(5, len(exponents))))]
            program = program_for(terms, dimension)
            result = grid.verify_grid(program, terms, pin(program), grid_mode='support')
            assert result['status'] == 'EXACT_GRID_PROOF'
            assert result['points'] <= grid.verify_grid(program, terms, pin(program))['points']
            assert grid.verify_grid(program, terms[1:], pin(program), grid_mode='support')['status'] == 'COUNTEREXAMPLE'
    with pytest.raises(ValueError):
        grid.verify_grid(program, terms, pin(program), grid_mode='unknown')


def test_auto_grid_preserves_exact_degree_budget():
    terms = [[[0, 0, 2], '1'], [[0, 1, 0], '1'], [[4, 0, 0], '1']]
    program = program_for(terms, 3)
    baseline = grid.verify_grid(program, terms, pin(program))
    result = grid.verify_grid(program, terms, pin(program), grid_mode='auto',
                              max_work=baseline['work'])
    assert result['status'] == 'EXACT_GRID_PROOF'
    assert result['selected_grid'] == 'degree'
    assert result['planning_work'] == 0
    assert result['work'] == baseline['work']


def test_auto_grid_recovers_sparse_proof_under_tighter_budget():
    terms = sorted([[list(6 if i == axis else 0 for i in range(4)), '1']
                    for axis in range(4)])
    program = program_for(terms, 4)
    result = grid.verify_grid(program, terms, pin(program), grid_mode='auto', max_work=5000)
    assert result['status'] == 'EXACT_GRID_PROOF'
    assert result['selected_grid'] == 'support' and result['points'] == 25
    assert 0 < result['planning_work'] < result['work'] <= 5000
    assert grid.verify_grid(program, terms[1:], pin(program), grid_mode='auto',
                            max_work=5000)['status'] == 'COUNTEREXAMPLE'


def test_auto_grid_fallback_reserves_degree_evaluation():
    terms = [[[0, 2], '1'], [[1, 1], '2'], [[2, 0], '1']]
    program = dict(schema='rme-arithmetic-dag-v1', dimension=2,
                   instructions=[['var', 0], ['var', 1], ['add', 0, 1], ['mul', 2, 2]], output=3)
    baseline = grid.verify_grid(program, terms, pin(program))
    # One unit of slack cannot finish support planning; retain degree proof.
    result = grid.verify_grid(program, terms, pin(program), grid_mode='auto',
                              max_work=baseline['work']+1)
    assert result['status'] == 'EXACT_GRID_PROOF'
    assert result['selected_grid'] == 'degree' and result['support_fallback']
    assert result['planning_work'] == 1 and result['work'] == baseline['work']+1
    limited = grid.verify_grid(program, terms, pin(program), grid_mode='auto', max_boxes=1)
    assert limited['status'] == 'EXACT_GRID_PROOF' and limited['support_fallback']
    assert limited['selected_grid'] == 'degree'
    assert limited['work'] <= baseline['work'] + baseline['work']//8


def test_auto_grid_matches_seeded_degree_proofs_and_bounds_overhead():
    rng = Random(661)
    for dimension in range(1, 5):
        exponents = [e for e in itertools.product(range(4), repeat=dimension) if sum(e) <= 3]
        for _ in range(12):
            terms = [[list(e), rng.choice(['1', '-2', '1/3', '-5/7'])]
                     for e in sorted(rng.sample(exponents, min(5, len(exponents))))]
            program = program_for(terms, dimension)
            baseline = grid.verify_grid(program, terms, pin(program))
            cap = baseline['work'] + baseline['work']//8
            result = grid.verify_grid(program, terms, pin(program), grid_mode='auto', max_work=cap)
            assert result['status'] == baseline['status'] == 'EXACT_GRID_PROOF'
            assert result['work'] <= cap
            assert result['planning_work'] <= baseline['work']//8
            assert result['points'] <= baseline['points']
            assert grid.verify_grid(program, terms[1:], pin(program), grid_mode='auto')['status'] == 'COUNTEREXAMPLE'


def test_exact_cancellation_recovers_low_degree_proof():
    # The high-degree subtree remains in the pinned executable DAG.
    rows = [['var', 0], ['mul', 0, 0], ['mul', 1, 1], ['mul', 2, 2],
            ['mul', 3, 3], ['neg', 4], ['add', 4, 5], ['add', 0, 6]]
    program = dict(schema='rme-arithmetic-dag-v1', dimension=1,
                   instructions=rows, output=7)
    terms = [[[1], '1']]
    for mode in ('degree', 'support', 'auto'):
        result = grid.verify_grid(program, terms, pin(program), grid_mode=mode, max_work=100)
        assert result['status'] == 'EXACT_GRID_PROOF'
        assert result['points'] == 2 and result['arithmetic_cost'] == 7
        assert grid.verify_grid(program, [], pin(program), grid_mode=mode)['status'] == 'COUNTEREXAMPLE'
    # Negating a different subtree is not cancellation.
    rows[5][1] = 3
    assert grid.verify_grid(program, terms, pin(program))['status'] == 'UNRESOLVED'


def test_zero_product_and_nested_signed_aliases():
    rows = [['var', 0], ['mul', 0, 0], ['mul', 1, 1], ['mul', 2, 2],
            ['mul', 3, 3], ['neg', 4], ['neg', 5], ['add', 5, 6],
            ['const', '0'], ['mul', 4, 8], ['add', 7, 9], ['add', 0, 10]]
    program = dict(schema='rme-arithmetic-dag-v1', dimension=1,
                   instructions=rows, output=11)
    for mode in ('degree', 'support', 'auto'):
        result = grid.verify_grid(program, [[[1], '1']], pin(program), grid_mode=mode)
        assert result['status'] == 'EXACT_GRID_PROOF' and result['points'] == 2
        assert result['arithmetic_cost'] == 10
    # Nonzero multiplication must not be considered a zero product.
    rows[8][1] = '1'
    assert grid.verify_grid(program, [[[1], '1']], pin(program))['status'] == 'UNRESOLVED'


def test_cancellation_retains_intermediate_bit_checks():
    rows = [['const', '2']]
    for i in range(13):
        rows.append(['mul', i, i])
    rows.extend([['neg', 13], ['add', 13, 14]])
    program = dict(schema='rme-arithmetic-dag-v1', dimension=1,
                   instructions=rows, output=15)
    for mode in ('degree', 'support', 'auto'):
        result = grid.verify_grid(program, [], pin(program), grid_mode=mode)
        assert result['status'] == 'UNRESOLVED' and result['points'] == 0
        assert result['work'] >= len(rows)
