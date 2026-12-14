from copy import deepcopy
import pytest
from scientia_x.computational_dag import compile_dag
from scientia_x.gsma_dag import select_verified_dag, replay_selection

X = [[[1,0,0],'1']]
Y = [[[0,1,0],'1']]
Z = [[[0,0,1],'1']]
EXPR = ['add',['mul',X,Y],['mul',X,Z]]


def fixture():
    c = compile_dag(EXPR,dimension=3)
    return c['program'], c['program_pin']


def test_verified_internal_root_and_output_closure():
    p, pin = fixture()
    r = select_verified_dag(p,EXPR,dimension=3,expected_pin=pin,root=2,k=1)
    assert r['status']=='SELECTED' and r['verification_status']=='EXACT_PROOF'
    assert r['selection']['mandatory']==['i0000','i0001','i0002']
    assert r['selection']['optional']==[{'id':'i0004','shared_tags':2}]
    assert r['selection']['closure']==[f'i{i:04d}' for i in range(5)]
    assert r['adapter_work']+r['index_build_work'] <= 1000000
    assert replay_selection(p,EXPR,r,dimension=3,expected_pin=pin,root=2,k=1)
    all_nodes = select_verified_dag(p,EXPR,dimension=3,expected_pin=pin,root=p['output'],k=0)
    assert all_nodes['selection']['mandatory']==[f'i{i:04d}' for i in range(len(p['instructions']))]
    assert not all_nodes['selection']['optional']


def test_receipt_mutation_and_wrong_query():
    p, pin = fixture()
    r = select_verified_dag(p,EXPR,dimension=3,expected_pin=pin,root=2,k=1)
    for key in ('closure','mandatory','optional'):
        bad = deepcopy(r); bad['selection'][key].pop()
        assert not replay_selection(p,EXPR,bad,dimension=3,expected_pin=pin,root=2,k=1)
    assert not replay_selection(p,EXPR,r,dimension=3,expected_pin=pin,root=2,k=0)
    assert not replay_selection(p,EXPR,r,dimension=3,expected_pin=pin,root=4,k=1)
    assert not replay_selection(p,EXPR,r,dimension=3,expected_pin=pin,root=2,k=1,max_ops=99999)
    bad = deepcopy(r); bad['selection']['optional'][0]['shared_tags'] = True
    assert not replay_selection(p,EXPR,bad,dimension=3,expected_pin=pin,root=2,k=1)
    with pytest.raises(ValueError,match='commitment'):
        select_verified_dag(p,EXPR,dimension=3,expected_pin='f'*64,root=2)


def test_false_identity_and_independent_budget_refusal():
    p, pin = fixture()
    r = select_verified_dag(p,X,dimension=3,expected_pin=pin,root=2)
    assert r['status']=='REJECTED' and 'selection' not in r
    for kwargs in ({'max_ops':1},{'max_index_work':1},{'max_query_work':1}):
        r = select_verified_dag(p,EXPR,dimension=3,expected_pin=pin,root=2,**kwargs)
        assert r['status']=='UNRESOLVED' and 'selection' not in r
        assert not replay_selection(p,EXPR,r,dimension=3,expected_pin=pin,root=2,**kwargs)
    with pytest.raises(ValueError):
        select_verified_dag(p,EXPR,dimension=3,expected_pin=pin,root=True)


def test_repeated_operand_is_one_mandatory_dependency():
    expr = ['mul',X,X]
    c = compile_dag(expr,dimension=3)
    r = select_verified_dag(c['program'],expr,dimension=3,expected_pin=c['program_pin'],root=1,k=0)
    assert r['selection']['mandatory']==['i0000','i0001']
