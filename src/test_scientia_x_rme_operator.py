from copy import deepcopy
from fractions import Fraction as F
from random import Random
import pytest
from scientia_x.computational_dag import compile_dag, verify
from scientia_x.gsma_rank_dag import optimize_rank_dag
from scientia_x.rme_operator import certify_operator, apply_operator, _digest

SOURCE = [[[0,2],'1'],[[1,1],'2'],[[2,0],'1']]
X = [[[1,0],'1']]
Y = [[[0,1],'1']]


def fixture():
    c=compile_dag(['pow',['add',X,Y],2],dimension=2)
    r=certify_operator(SOURCE,c['program'],arity=2,expected_pin=c['program_pin'])
    assert r['status']=='EXACT_PROOF'
    return r['operator'],r['operator_pin']


def square_target(a,b):
    p={}
    for e,c in a+b:
        k=tuple(e); p[k]=p.get(k,F(0))+F(c)
    q={}
    for e,c in p.items():
        for f,v in p.items():
            k=tuple(x+y for x,y in zip(e,f)); q[k]=q.get(k,F(0))+c*v
    return [[list(e),str(c)] for e,c in sorted(q.items()) if c]


def test_transfer_and_equal_library_control():
    op,p=fixture(); rng=Random(17054)
    for _ in range(50):
        a=[[[0,0],str(rng.randint(1,3))],[[1,0],str(rng.randint(1,3))]]
        b=[[[0,1],str(rng.randint(1,3))]]
        target=square_target(a,b)
        r=apply_operator(op,[a,b],target,dimension=2,expected_operator_pin=p)
        assert r['status']=='EXACT_PROOF' and r['selected_cost']<=r['baseline_cost']
        assert verify(r['program'],target,dimension=2,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'
        hand=compile_dag(['pow',['add',a,b],2],dimension=2)
        assert r['transfer_cost']==hand['shared_cost']
        assert verify(hand["program"],target,dimension=2,expected_pin=hand["program_pin"])["status"]=="EXACT_PROOF"
        assert r['work']==r['required_work']+r['transfer_work']
    assert r['selected_cost']<r['baseline_cost']


def test_existing_search_can_supply_operator():
    source=[[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),(0,1,0,1),(0,0,1,1)))]
    c=optimize_rank_dag(source,dimension=4)
    r=certify_operator(source,c['program'],arity=4,expected_pin=c['program_pin'])
    assert r['status']=='EXACT_PROOF'
    args=[X,Y,X,Y]
    target=SOURCE
    t=apply_operator(r['operator'],args,target,dimension=2,expected_operator_pin=r['operator_pin'])
    assert t['status']=='EXACT_PROOF' and t['selected_cost']==2
    assert verify(t['program'],target,dimension=2,expected_pin=t['program_pin'])['status']=='EXACT_PROOF'


def test_malformed_forged_and_unrelated_targets():
    op,p=fixture()
    r=apply_operator(op,[X,Y],[],dimension=2,expected_operator_pin=p)
    assert r['status']=='REJECTED' and 'program' not in r
    forged=deepcopy(op); forged['source']=X
    r=apply_operator(forged,[X,Y],X,dimension=2,expected_operator_pin=_digest(forged))
    assert r['status']=='REJECTED' and 'program' not in r
    with pytest.raises(ValueError): apply_operator(forged,[X,Y],SOURCE,dimension=2,expected_operator_pin=p)
    with pytest.raises(ValueError): apply_operator(op,[X],SOURCE,dimension=2,expected_operator_pin=p)
    with pytest.raises(ValueError): apply_operator(op,[X,[[[0,1],'2/2']]],SOURCE,dimension=2,expected_operator_pin=p)
    with pytest.raises(ValueError): apply_operator(op,[X,Y],SOURCE,dimension=True,expected_operator_pin=p)
    bad=certify_operator([],op['program'],arity=2,expected_pin=op['program_pin'])
    assert bad['status']=='REJECTED' and 'operator' not in bad


def test_budget_boundaries_and_baseline_fallback():
    op,p=fixture(); args=[X,Y]
    base=apply_operator(op,args,SOURCE,dimension=2,expected_operator_pin=p,max_transfer_ops=0)
    assert base['status']=='EXACT_PROOF' and base['transfer_work']==0
    for cap in range(1,base['required_work']):
        r=apply_operator(op,args,SOURCE,dimension=2,expected_operator_pin=p,max_ops=cap)
        assert r['status']=='UNRESOLVED' and 'program' not in r and r['work']<=cap
    full=apply_operator(op,args,SOURCE,dimension=2,expected_operator_pin=p)
    for cap in range(full['transfer_work']+1):
        r=apply_operator(op,args,SOURCE,dimension=2,expected_operator_pin=p,max_ops=base['work']+cap,max_transfer_ops=cap)
        assert r['status']=='EXACT_PROOF' and r['selected_cost']<=base['selected_cost']
        assert r['work']<=base['work']+cap and r['transfer_work']<=cap
        assert verify(r['program'],SOURCE,dimension=2,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'


def test_cancellation_constants_and_domain_refusal():
    op,p=fixture()
    r=apply_operator(op,[X,[[[1,0],'-1']]],[],dimension=2,expected_operator_pin=p)
    assert r['status']=='EXACT_PROOF' and r['selected_cost']==0 and r['selected_origin']=='expanded_cse'
    r=apply_operator(op,[[[[0],'1/2']],[[[0],'1/3']]],[[[0],'25/36']],dimension=1,expected_operator_pin=p)
    assert r['status']=='EXACT_PROOF' and r['selected_cost']==0
    with pytest.raises(ValueError):
        apply_operator(op,[['div',X,Y],Y],SOURCE,dimension=2,expected_operator_pin=p)
