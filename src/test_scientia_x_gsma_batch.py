import json
from copy import deepcopy
from fractions import Fraction
from random import Random
import pytest
from scientia_x import gsma_execution as execution
from test_scientia_x_gsma_execution import EXPR, X, fixture


def test_batch_parity_and_one_replay(monkeypatch):
    p,r,args=fixture(k=1)
    rng=Random(17050)
    points=[[str(Fraction(rng.randint(-9,9),rng.randint(1,7))) for _ in range(3)] for _ in range(64)]
    singles=[execution.evaluate_selection(p,EXPR,r,point=point,**args) for point in points]
    actual=execution.select_verified_dag
    calls=[]
    def counted(*a,**kw):
        calls.append(1)
        return actual(*a,**kw)
    monkeypatch.setattr(execution,'select_verified_dag',counted)
    batch=execution.evaluate_batch(p,EXPR,r,points=points,**args)
    assert batch['status']=='EVALUATED' and len(calls)==1
    assert batch['rows']==[s['values'] for s in singles]
    assert batch['selection_work']==singles[0]['selection_work']
    assert batch['evaluation_work']==sum(s['evaluation_work'] for s in singles)==320
    assert batch['result_bytes']==len(json.dumps(batch['rows'],sort_keys=True,separators=(',',':')).encode())
    assert not batch['whole_output_evaluated']
    reverse=execution.evaluate_batch(p,EXPR,r,points=points[::-1],**args)
    assert reverse['batch_pin']!=batch['batch_pin'] and reverse['rows']==batch['rows'][::-1]


def test_cumulative_limits_and_atomic_failure():
    p,r,args=fixture(k=1)
    points=[['1','1','1'],['2','3','5']]
    full=execution.evaluate_batch(p,EXPR,r,points=points,**args)
    assert full['status']=='EVALUATED' and full['evaluation_work']==10
    for cap in range(1,10):
        failed=execution.evaluate_batch(p,EXPR,r,points=points,**args,max_eval_work=cap)
        assert failed['status']=='UNRESOLVED' and failed['reason']=='evaluation_budget'
        assert failed['evaluation_work']==cap and 'rows' not in failed
    assert execution.evaluate_batch(p,EXPR,r,points=points,**args,max_eval_work=10)['rows']==full['rows']
    for cap in (2,full['result_bytes']-1):
        failed=execution.evaluate_batch(p,EXPR,r,points=points,**args,max_result_bytes=cap)
        assert failed['status']=='UNRESOLVED' and failed['reason']=='result_byte_limit' and 'rows' not in failed
    assert execution.evaluate_batch(p,EXPR,r,points=points,**args,max_result_bytes=full['result_bytes'])['rows']==full['rows']
    failed=execution.evaluate_batch(p,EXPR,r,points=points,**args,max_bits=3)
    assert failed['status']=='UNRESOLVED' and failed['reason']=='coefficient_limit' and 'rows' not in failed
    assert failed['evaluation_work']>5


def test_reject_bad_evidence_and_input(monkeypatch):
    p,r,args=fixture()
    points=[['2','3','5']]
    bad=deepcopy(r); bad['selection']['closure'].pop()
    assert execution.evaluate_batch(p,EXPR,bad,points=points,**args)['status']=='REJECTED'
    assert execution.evaluate_batch(p,X,r,points=points,**args)['status']=='REJECTED'
    for budget in ('max_ops','max_index_work','max_query_work'):
        fail=execution.evaluate_batch(p,EXPR,r,points=points,**args,**{budget:1})
        assert fail['status']=='UNRESOLVED' and 'rows' not in fail
    def forbidden(*a,**kw):
        pytest.fail('malformed points must be rejected before replay')
    monkeypatch.setattr(execution,'select_verified_dag',forbidden)
    for malformed in ([],points*65,[[2,'3','5']], [['2/2','3','5']], [['1','2']], tuple(points)):
        with pytest.raises(ValueError): execution.evaluate_batch(p,EXPR,r,points=malformed,**args)
    for kwargs in ({'max_eval_work':65537},{'max_result_bytes':1},{'max_bits':True}):
        with pytest.raises(ValueError): execution.evaluate_batch(p,EXPR,r,points=points,**args,**kwargs)


def test_whole_output_and_duplicate_points():
    p,r,args=fixture(root=5)
    points=[['2','3','5']]*2
    result=execution.evaluate_batch(p,EXPR,r,points=points,**args)
    assert result['status']=='EVALUATED' and result['whole_output_evaluated']
    assert result['rows']==[[{'id':'i0005','value':'16'}]]*2
    assert result['evaluation_work']==12
