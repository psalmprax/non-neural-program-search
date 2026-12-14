from random import Random
from itertools import product
from copy import deepcopy
import pytest
from scientia_x.dag_rewrite import optimize_dag
from scientia_x.computational_dag import verify, pin


def test_whole_dag_factorization_and_proof():
    # xy+xz+wy+wz. Exact factorization is (x+w)(y+z).
    p = [[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),
                                        (0,1,0,1),(0,0,1,1)))]
    r = optimize_dag(p,dimension=4)
    assert r['status']=='EXACT_PROOF'
    assert r['selected_cost'] <= r['fixed_cost'] <= r['expanded_cost']
    assert verify(r['program'],p,dimension=4,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'
    assert verify(r['program'],[],dimension=4,expected_pin=r['program_pin'])['status']=='REJECTED'
    assert r == optimize_dag(p,dimension=4)


def test_development_controls_and_caps():
    rng = Random(17045)
    basis = [e for e in product(range(3),repeat=3) if sum(e)<=4]
    for _ in range(16):
        p = [[list(e),str(rng.choice((-2,-1,1,2)))] for e in sorted(rng.sample(basis,6))]
        r = optimize_dag(p,dimension=3,max_states=8,max_candidates=24)
        assert r['status']=='EXACT_PROOF'
        assert r['selected_cost'] <= r['fixed_cost'] <= r['expanded_cost']
        assert r['work']<=100000 and r['states']<=8 and r['rewrite_candidates']<=24
        assert verify(r['program'],p,dimension=3,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'


def test_budget_abstention_and_invalid_inputs():
    p = [[[0,1],'1'],[[1,0],'1']]
    r = optimize_dag(p,dimension=2,max_ops=1)
    assert r['status']=='UNRESOLVED' and 'program' not in r
    with pytest.raises(ValueError):
        optimize_dag(p[::-1],dimension=2)
    with pytest.raises(ValueError):
        optimize_dag(p,dimension=2,max_states=-1)
    with pytest.raises(ValueError):
        optimize_dag(p,dimension=True)


@pytest.mark.parametrize('p',[[],[[[0,0],'3/2']],[[[2,1],'-2/3']]])
def test_zero_constant_and_monomial(p):
    r = optimize_dag(p,dimension=2)
    assert r['status']=='EXACT_PROOF'
    assert r['selected_cost']<=r['expanded_cost']


def test_separable_rank_one_baseline_and_exact_rejection():
    from fractions import Fraction as F
    from scientia_x._dag_separable import separable_factors
    from scientia_x._rational_kernel import Budget
    rng = Random(17046)

    def multiply(a,b):
        result = {}
        for e,c in a.items():
            for f,v in b.items():
                g = tuple(x+y for x,y in zip(e,f))
                result[g] = result.get(g,F(0))+c*v
        return {e:c for e,c in result.items() if c}

    for _ in range(100):
        a = {(0,0):F(rng.choice([-3,-2,1,2]),rng.randint(1,5)),
             (1,0):F(rng.choice([-3,-2,1,2]),rng.randint(1,5))}
        b = {(0,0):F(rng.choice([-3,-2,1,2]),rng.randint(1,5)),
             (0,1):F(rng.choice([-3,-2,1,2]),rng.randint(1,5))}
        p = multiply(a,b)
        found = list(separable_factors(p,2,Budget(100000)))
        assert len(found)==1 and multiply(*found[0])==p
        bad = dict(p); bad[(1,1)] += F(1,17)
        if not bad[(1,1)]: del bad[(1,1)]
        assert not list(separable_factors(bad,2,Budget(100000)))
        missing = dict(p); del missing[(1,1)]
        assert not list(separable_factors(missing,2,Budget(100000)))
    with pytest.raises(ArithmeticError):
        list(separable_factors(p,2,Budget(1)))

    p = [[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),
                                        (0,1,0,1),(0,0,1,1)))]
    report = optimize_dag(p,dimension=4)
    assert report['status']=='EXACT_PROOF'
    assert report['selected_cost'] <= report['factor_cost'] == 3
    assert report['factor_cost'] <= report['fixed_cost']
    assert verify(report['program'],p,dimension=4,
                  expected_pin=report['program_pin'])['status']=='EXACT_PROOF'


def test_explicit_baseline_only_and_bounded_search_modes():
    p = [[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),
                                        (0,1,0,1),(0,0,1,1)))]
    for limits in ({'max_states':0},{'max_candidates':0}):
        base = optimize_dag(p,dimension=4,**limits)
        assert base['status']=='EXACT_PROOF' and base['reason']=='verified_baseline_only'
        assert base['selected_cost']==base['factor_cost']==3
        assert base['states']==base['rewrite_candidates']==base['rewrite_work']==0
        assert base['verification_reused'] and base['final_replay_work']==0
        assert verify(base['program'],p,dimension=4,expected_pin=base['program_pin'])['status']=='EXACT_PROOF'
        assert base['work']==base['baseline_work']+base['factor_work']
        limited = optimize_dag(p,dimension=4,max_states=4,max_candidates=12)
        assert limited['status']=='EXACT_PROOF' and limited['selected_cost']<=base['selected_cost']
        assert limited['states']<=4 and limited['rewrite_candidates']<=12
        assert limited['work']>=base['work']
    denied = optimize_dag(p,dimension=4,max_states=0,max_ops=1)
    assert denied['status']=='UNRESOLVED' and 'program' not in denied
