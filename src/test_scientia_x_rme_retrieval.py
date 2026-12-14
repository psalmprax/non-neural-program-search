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
