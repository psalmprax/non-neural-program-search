from copy import deepcopy
from fractions import Fraction as F
from random import Random
import pytest
from scientia_x.computational_dag import compile_dag, verify
from scientia_x.gsma_rank_dag import optimize_rank_dag
from scientia_x.gsma_rank_portfolio import optimize_rank_portfolio


def product_fixture():
    return [[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),(0,1,0,1),(0,0,1,1)))]


def test_two_exact_orientations():
    rng=Random(17053)
    for _ in range(40):
        a=[[F(rng.randint(-3,3),rng.randint(1,3)) for k in range(2)] for i in range(3)]
        b=[[F(rng.randint(-3,3),rng.randint(1,3)) for j in range(3)] for k in range(2)]
        p=[[[i,j],str(c)] for i in range(3) for j in range(3)
           if (c:=sum((a[i][k]*b[k][j] for k in range(2)),F(0)))]
        for basis in ('column','row'):
            r=optimize_rank_dag(p,dimension=2,basis=basis)
            assert r['status']=='EXACT_PROOF' and r['basis']==basis
            assert verify(r['program'],p,dimension=2,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'
    with pytest.raises(ValueError): optimize_rank_dag([],dimension=2,basis=True)


def test_portfolio_can_improve_and_never_lose_to_verified_baseline():
    p=product_fixture()
    b=compile_dag(p,dimension=4)
    args=dict(dimension=4,expected_pin=b['program_pin'])
    r=optimize_rank_portfolio(p,b['program'],**args)
    assert r['status']=='EXACT_PROOF' and r['selected_cost']==3
    assert r['selected_cost']<r['baseline_cost']
    assert r['work']==r['baseline_verification_work']+r['rank_work']
    assert r['rank_work']==sum(t['work'] for t in r['rank_trials'])<=20000
    assert r==optimize_rank_portfolio(p,b['program'],**args)
    assert verify(r['program'],p,dimension=4,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'
    strong=optimize_rank_portfolio(p,r['program'],dimension=4,expected_pin=r['program_pin'])
    assert strong['selected_cost']==strong['baseline_cost']==3


def test_optional_exhaustion_preserves_baseline_and_counts_work():
    p=product_fixture(); b=compile_dag(p,dimension=4)
    args=dict(dimension=4,expected_pin=b['program_pin'])
    base=optimize_rank_portfolio(p,b['program'],**args,max_rank_ops=0)
    assert base['selected_origin']=='baseline' and base['rank_work']==0
    v=base['baseline_verification_work']
    for cap in range(40):
        r=optimize_rank_portfolio(p,b['program'],**args,max_ops=v+cap,max_rank_ops=cap)
        assert r['status']=='EXACT_PROOF' and r['program_pin']==b['program_pin']
        assert r['work']<=v+cap and r['rank_work']<=cap
        assert r['work']==v+r['rank_work']
    failed=optimize_rank_portfolio(p,b['program'],**args,max_ops=v-1)
    assert failed['status']=='UNRESOLVED' and 'program' not in failed and not failed['rank_trials']


def test_false_and_tampered_baseline_never_authorize_exploration(monkeypatch):
    from scientia_x import gsma_rank_portfolio as module
    p=product_fixture(); b=compile_dag(p,dimension=4)
    def forbidden(*args,**kwargs): pytest.fail('unverified baseline reached optional search')
    monkeypatch.setattr(module,'optimize_rank_dag',forbidden)
    r=optimize_rank_portfolio([],b['program'],dimension=4,expected_pin=b['program_pin'])
    assert r['status']=='REJECTED' and 'program' not in r and not r['rank_trials']
    with pytest.raises(ValueError): optimize_rank_portfolio(p,b['program'],dimension=4,expected_pin='f'*64)
    with pytest.raises(ValueError): optimize_rank_portfolio(p,b['program'],dimension=4,expected_pin=b['program_pin'],max_rank_ops=True)
