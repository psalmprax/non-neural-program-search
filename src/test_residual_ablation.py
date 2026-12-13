"""Independent production-verifier checks for the bounded ablation."""
import pytest
from scripts.bench_residual_ablation import ARMS, LIMITS, ROWS, search, targets
from scientia_x import verify_polynomial_equivalence


def ast(expr):
    if expr[0] == 'var':
        return ('var', ('x', 'y')[expr[1]])
    if expr[0] == 'const':
        return expr
    return (expr[0], ast(expr[1]), ast(expr[2]))


def test_exact_target_family_and_budget_guard():
    cases = targets()
    assert len(cases) == 112
    for arm in ARMS:
        result = search(cases[0][0], arm, 1)
        assert result['status'] == 'WORK_LIMIT'
        assert result['work'] == result['evaluations'] == result['probes'] == 0
    with pytest.raises(ValueError):
        search((0.5,) * len(ROWS), 'raw_forward', 5000)
    with pytest.raises(ValueError):
        search(cases[0][0], 'raw_forward', True)


@pytest.mark.parametrize('arm', tuple(ARMS))
def test_matched_controls_and_production_verifier(arm):
    solved = 0
    for values, reference in targets():
        result = search(values, arm, 12500)
        assert result['work'] <= 12500
        assert result['work'] >= 0
        if result['program'] is not None:
            assert result['status'] == 'FIT'
            verdict = verify_polynomial_equivalence(
                ast(result['program']), ast(reference), variables=('x', 'y'))
            assert verdict.status == 'VERIFIED_EQUIVALENT'
            solved += 1
        else:
            assert result['status'] in ('WORK_LIMIT', 'NO_FIT')
        if 'inverse' not in arm:
            assert result['probes'] == 0
        if arm.startswith('raw'):
            assert result['duplicates'] == 0
    expected = dict(raw_forward=44, dedup_forward=57, raw_inverse=106,
                    dedup_inverse=112, raw_mul_first=46, dedup_mul_first=60)
    assert solved == expected[arm]


def test_no_fit_outside_grammar():
    # A fourth-degree polynomial is distinguishable on the five-point grid,
    # and cannot occur in a five-node grammar with at most three leaves.
    values = tuple(x**4 for x, y in ROWS)
    for arm in ARMS:
        result = search(values, arm, 1000000)
        assert result['program'] is None
        assert result['status'] == 'NO_FIT'
