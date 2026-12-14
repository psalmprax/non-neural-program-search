from copy import deepcopy
import pytest
from scientia_x.computational_dag import verify
from scientia_x.rme_operator import _digest
from scientia_x.rme_retrieval import retrieve_operator
from test_scientia_x_rme_operator import fixture, square_target, X, Y, SOURCE


def catalog():
    op,p=fixture()
    entries=[dict(operator=op,operator_pin=p)]
    return entries,_digest(entries)


def test_automatic_shift_binding_and_exact_replay():
    entries,p=catalog()
    a=[[[0,0],'1'],[[1,0],'1']]
    target=square_target(a,Y)
    r=retrieve_operator(target,entries,dimension=2,expected_catalog_pin=p)
    assert r['status']=='EXACT_PROOF' and r['selected_origin']=='operator'
    assert r['selected_cost']<r['baseline_cost'] and r['replayed']>0
    assert square_target(*r['binding'])==target
    assert verify(r['program'],target,dimension=2,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'
    assert r==retrieve_operator(target,entries,dimension=2,expected_catalog_pin=p)
    assert r['work']==r['baseline_work']+r['search_work']


def test_custom_pool_and_explicit_deferral():
    entries,p=catalog()
    a=[[[0,0],'3/2'],[[1,0],'2']]
    b=[[[0,1],'-3']]
    target=square_target(a,b)
    r=retrieve_operator(target,entries,dimension=2,expected_catalog_pin=p,argument_pool=[a,b])
    assert r['status']=='EXACT_PROOF' and r['selected_origin']=='operator'
    assert r['bindings']==4 and r['matches']==2 and r['replayed']==2
    assert r['search_status']=='POOL_EXHAUSTED'
    miss=retrieve_operator(target,entries,dimension=2,expected_catalog_pin=p,argument_pool=[X,Y])
    assert miss['status']=='EXACT_PROOF' and miss['matches']==0 and miss['selected_origin']=='expanded_cse'
    capped=retrieve_operator(target,entries,dimension=2,expected_catalog_pin=p,argument_pool=[a,b],max_bindings=1)
    assert capped['bindings']==1 and capped['search_status']=='CAPPED_OR_UNRESOLVED'


def test_budget_preserves_baseline_and_no_partial_program():
    entries,p=catalog(); args=dict(dimension=2,expected_catalog_pin=p,argument_pool=[X,Y])
    base=retrieve_operator(SOURCE,entries,**args,max_search_ops=0)
    assert base['status']=='EXACT_PROOF' and base['search_status']=='DEFERRED'
    for cap in range(1,base['work']):
        r=retrieve_operator(SOURCE,entries,**args,max_ops=cap)
        assert r['status']=='UNRESOLVED' and 'program' not in r and r['work']<=cap
    for cap in range(81):
        r=retrieve_operator(SOURCE,entries,**args,max_ops=base['work']+cap,max_search_ops=cap)
        assert r['status']=='EXACT_PROOF' and r['selected_cost']<=base['selected_cost']
        assert r['work']<=base['work']+cap and r['search_work']<=cap
        assert r['work']==r['baseline_work']+r['search_work']
        assert verify(r['program'],SOURCE,dimension=2,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'


def test_forged_catalog_and_bad_types():
    entries,p=catalog(); forged=deepcopy(entries)
    forged[0]['operator']['source']=X
    forged[0]['operator_pin']=_digest(forged[0]['operator'])
    with pytest.raises(ValueError): retrieve_operator(X,forged,dimension=2,expected_catalog_pin=p)
    r=retrieve_operator(X,forged,dimension=2,expected_catalog_pin=_digest(forged))
    assert r['status']=='EXACT_PROOF' and r['selected_origin']=='expanded_cse'
    assert r['operator_reports'][0]['status']=='REJECTED' and r['bindings']==0
    for kwargs in ({'max_bindings':True},{'argument_pool':[X,X]},{'argument_pool':[]},{'max_search_ops':-1}):
        with pytest.raises(ValueError): retrieve_operator(SOURCE,entries,dimension=2,expected_catalog_pin=p,**kwargs)
    with pytest.raises(ValueError): retrieve_operator(SOURCE,entries*2,dimension=2,expected_catalog_pin=_digest(entries*2))



def test_screen_matches_exhaustive_and_exact_cap():
    from fractions import Fraction
    from random import Random
    entries,p=catalog(); rng=Random(17055)
    for _ in range(50):
        a=[[[0,0],str(rng.choice((-2,-1,1,2)))],[[1,0],str(Fraction(rng.choice((1,2,3)),rng.choice((1,2,3))))]]
        b=[[[0,1],str(rng.choice((-2,-1,1,2)))]]
        pool=[X,Y,a,b] if b!=Y else [X,Y,a]
        target=square_target(a,b)
        args=dict(dimension=2,expected_catalog_pin=p,argument_pool=pool,max_bindings=len(pool)**2)
        full=retrieve_operator(target,entries,**args,screen=False)
        fast=retrieve_operator(target,entries,**args)
        assert fast['search_status']==full['search_status']=='POOL_EXHAUSTED'
        assert fast['bindings']==full['bindings']==len(pool)**2
        assert fast['matches']==full['matches'] and fast['replayed']==full['replayed']
        assert fast['program_pin']==full['program_pin']
        assert fast['exact_checks']+fast['screened_out']==fast['bindings']
    with pytest.raises(ValueError): retrieve_operator(SOURCE,entries,dimension=2,expected_catalog_pin=p,screen=1)


def test_modular_collision_and_noninvertible_denominator():
    from scientia_x._rme_binding_screen import PRIME
    from scientia_x.computational_dag import compile_dag
    from scientia_x.rme_operator import certify_operator
    x=[[[1],'1']]
    c=compile_dag(x,dimension=1)
    r=certify_operator(x,c['program'],arity=1,expected_pin=c['program_pin'])
    entries=[dict(operator=r['operator'],operator_pin=r['operator_pin'])]; p=_digest(entries)
    # Distinct polynomial, identical residues at every point: must not be accepted.
    shifted=[[[0],str(PRIME)],[[1],'1']]
    result=retrieve_operator(shifted,entries,dimension=1,expected_catalog_pin=p,argument_pool=[x])
    assert result['screened_out']==0 and result['exact_checks']==1 and result['matches']==0
    assert result['selected_origin']=='expanded_cse'
    # Denominator divisible by the screening prime must fall back to exact matching.
    rational=[[[1],f'1/{PRIME}']]
    result=retrieve_operator(rational,entries,dimension=1,expected_catalog_pin=p,argument_pool=[x,rational])
    assert result['search_status']=='POOL_EXHAUSTED' and result['matches']==1 and result['exact_checks']==2
    assert result['screened_out']==0
    # Noninvertible source denominator, but cancellation produces encodable target.
    c=compile_dag(rational,dimension=1)
    r=certify_operator(rational,c['program'],arity=1,expected_pin=c['program_pin'])
    entries=[dict(operator=r['operator'],operator_pin=r['operator_pin'])]
    result=retrieve_operator(x,entries,dimension=1,expected_catalog_pin=_digest(entries),argument_pool=[[[[1],str(PRIME)]]])
    assert result['matches']==1 and result['screened_out']==0


def test_representation_failure_does_not_stop_later_bindings():
    from scientia_x.computational_dag import compile_dag
    from scientia_x.rme_operator import certify_operator
    source=[[[6],'1']]; x=[[[1],'1']]
    c=compile_dag(source,dimension=1)
    r=certify_operator(source,c['program'],arity=1,expected_pin=c['program_pin'])
    entries=[dict(operator=r['operator'],operator_pin=r['operator_pin'])]
    for screen in (False,True):
        result=retrieve_operator(source,entries,dimension=1,expected_catalog_pin=_digest(entries),argument_pool=[source,x],screen=screen,max_bindings=2)
        assert result['status']=='EXACT_PROOF' and result['bindings']==2
        assert result['unresolved_bindings']==1 and result['matches']==1 and result['replayed']==1
        assert result['search_status']=='CAPPED_OR_UNRESOLVED'
        assert verify(result['program'],source,dimension=1,expected_pin=result['program_pin'])['status']=='EXACT_PROOF'


def test_round_robin_and_boundaries_multiple_entries():
    from scientia_x.computational_dag import compile_dag
    from scientia_x.rme_operator import certify_operator
    entries,_=catalog()
    c=compile_dag(X,dimension=2)
    r=certify_operator(X,c['program'],arity=2,expected_pin=c['program_pin'])
    entries.append(dict(operator=r['operator'],operator_pin=r['operator_pin']))
    args=dict(dimension=2,expected_catalog_pin=_digest(entries),argument_pool=[X,Y],screen=False)
    r=retrieve_operator(X,entries,**args,max_bindings=2)
    assert r['bindings']==2 and r['matches']==1 and r['replayed']==1
    full=retrieve_operator(X,entries,**args,max_bindings=8)
    assert full['bindings']==8 and full['search_status']=='POOL_EXHAUSTED'
    assert full['matches']==2
