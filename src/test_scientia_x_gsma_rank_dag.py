from fractions import Fraction as F
from random import Random
import pytest
from scientia_x.gsma_rank_dag import optimize_rank_dag
from scientia_x.gsma_rank import verify_rank
from scientia_x.computational_dag import verify


def check(p,d,**kwargs):
    r=optimize_rank_dag(p,dimension=d,**kwargs)
    assert r['status']=='EXACT_PROOF'
    assert r['selected_cost']<=r['expanded_cost']
    v=verify(r['program'],p,dimension=d,expected_pin=r['program_pin'])
    assert v['status']=='EXACT_PROOF' and v['arithmetic_cost']==r['selected_cost']
    for cut in r['partitions']:
        if 'certificate' in cut:
            c=verify_rank(p,cut['certificate'],dimension=d,mask=cut['mask'])
            assert c['status']=='EXACT_RANK' and c['rank']==cut['rank']
    return r


def test_exact_factor_and_partition_order():
    p=[[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),(0,1,0,1),(0,0,1,1)))]
    r=check(p,4)
    assert r['selected_cost']==3 and r['selected_mask']==9
    assert r['compiled_candidates']==7
    assert r==optimize_rank_dag(p,dimension=4)
    assert verify(r['program'],[],dimension=4,expected_pin=r['program_pin'])['status']=='REJECTED'


def test_rank_two_and_rational_development_cases():
    rng=Random(17052)
    for _ in range(30):
        # Rank at most two, exact replay regardless of cancellation.
        a=[[F(rng.randint(-3,3),rng.randint(1,3)) for k in range(2)] for i in range(4)]
        b=[[F(rng.randint(-3,3),rng.randint(1,3)) for j in range(4)] for k in range(2)]
        p=[[[i,j],str(c)] for i in range(4) for j in range(4)
           if (c:=sum((a[i][k]*b[k][j] for k in range(2)),F(0)))]
        r=check(p,2)
        assert r['partitions'][0]['rank']<=2
    for p in ([],[[[0,0],'3/2']],[[[1,2],'-2/3']]):
        check(p,2)


def test_deferred_and_cumulative_budget():
    p=[[[0,0],'1'],[[0,1],'2'],[[1,0],'3'],[[1,1],'7']]
    base=check(p,2,max_partitions=0)
    assert base['partitions'][0]['status']=='DEFERRED' and base['compiled_candidates']==0
    rank_only=check(p,2,max_candidates=0)
    assert rank_only['partitions'][0]['status']=='CERTIFIED_DEFERRED'
    r=check(p,2)
    for cap in (1,base['work']-1,r['work']-1):
        limited=optimize_rank_dag(p,dimension=2,max_ops=cap)
        assert limited['work']<=cap
        if limited['status']=='EXACT_PROOF':
            assert verify(limited['program'],p,dimension=2,expected_pin=limited['program_pin'])['status']=='EXACT_PROOF'
        else:
            assert 'program' not in limited
    assert optimize_rank_dag(p,dimension=2,max_ops=r['work'])==r
    for kw in ({'max_partitions':True},{'max_candidates':8},{'max_ops':0}):
        with pytest.raises(ValueError): optimize_rank_dag(p,dimension=2,**kw)
