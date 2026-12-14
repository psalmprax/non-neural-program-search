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
        optimize_dag(p,dimension=2,max_states=0)
    with pytest.raises(ValueError):
        optimize_dag(p,dimension=True)


@pytest.mark.parametrize('p',[[],[[[0,0],'3/2']],[[[2,1],'-2/3']]])
def test_zero_constant_and_monomial(p):
    r = optimize_dag(p,dimension=2)
    assert r['status']=='EXACT_PROOF'
    assert r['selected_cost']<=r['expanded_cost']
