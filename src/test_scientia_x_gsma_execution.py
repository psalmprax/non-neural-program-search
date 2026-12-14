from copy import deepcopy
from fractions import Fraction
from random import Random
import pytest
from scientia_x.computational_dag import compile_dag
from scientia_x.gsma_dag import select_verified_dag
from scientia_x.gsma_execution import evaluate_selection
from scientia_x.gsma_index import Object, StructuralIndex, WorkLimit

X = [[[1,0,0],'1']]
Y = [[[0,1,0],'1']]
Z = [[[0,0,1],'1']]
EXPR = ['add',['mul',X,Y],['mul',X,Z]]


def fixture(root=2,k=0):
    c=compile_dag(EXPR,dimension=3)
    p,pin=c['program'],c['program_pin']
    args=dict(dimension=3,expected_pin=pin,root=root,k=k)
    return p, select_verified_dag(p,EXPR,**args),args


def test_exact_internal_root_and_output_evaluation():
    rng=Random(17049)
    for root in (2,5):
        p,r,args=fixture(root)
        for _ in range(50):
            point=[Fraction(rng.randint(-9,9),rng.randint(1,7)) for _ in range(3)]
            x,y,z=point
            result=evaluate_selection(p,EXPR,r,point=list(map(str,point)),**args)
            assert result['status']=='EVALUATED'
            assert Fraction(result['values'][0]['value'])==(x*y if root==2 else x*(y+z))
            assert result['evaluated_instructions']==(3 if root==2 else 6)
            assert result['whole_output_evaluated']==(root==5)


def test_optional_roots_and_shared_operands():
    p,r,args=fixture(k=1)
    result=evaluate_selection(p,EXPR,r,point=['2','3','5'],**args)
    assert result['values']==[{'id':'i0002','value':'6'},{'id':'i0004','value':'10'}]
    assert result['evaluation_work']==5 and not result['whole_output_evaluated']


def test_fail_closed_and_bounds():
    p,r,args=fixture(k=1)
    point=['2','3','5']
    bad=deepcopy(r); bad['selection']['closure'].pop()
    result=evaluate_selection(p,EXPR,bad,point=point,**args)
    assert result['status']=='REJECTED' and 'values' not in result
    result=evaluate_selection(p,X,r,point=point,**args)
    assert result['status']=='REJECTED' and 'values' not in result
    for kw,reason in [({'max_eval_work':4},'evaluation_budget'),({'max_bits':3},'coefficient_limit')]:
        result=evaluate_selection(p,EXPR,r,point=point,**args,**kw)
        assert result['status']=='UNRESOLVED' and result['reason']==reason
        assert 'values' not in result
    for point in ([2,'3','5'],['2/2','3','5'],['2','3']):
        with pytest.raises(ValueError): evaluate_selection(p,EXPR,r,point=point,**args)
    with pytest.raises(ValueError): evaluate_selection(p,EXPR,r,point=['2','3','5'],**args,max_bits=True)


def test_failed_index_build_accounts_for_consumed_work():
    p,r,args=fixture()
    a,b=r['adapter_work'],r['index_build_work']
    for limit in range(1,a+b):
        failed=select_verified_dag(p,EXPR,**args,max_index_work=limit)
        assert failed['status']=='UNRESOLVED' and failed['reason']=='index_budget'
        assert failed['adapter_work']+failed['index_build_work']<=limit
        assert 'selection' not in failed
    failed=select_verified_dag(p,EXPR,**args,max_index_work=a+5)
    assert failed['adapter_work']==a and failed['index_build_work']>0
    assert select_verified_dag(p,EXPR,**args,max_index_work=a+b)['status']=='SELECTED'
    with pytest.raises(WorkLimit) as caught:
        StructuralIndex([Object('x','Q',('x',)),Object('y','Q',('y',))],max_work=3)
    assert caught.value.used==2 and caught.value.limit==3
