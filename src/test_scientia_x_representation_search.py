from random import Random
import pytest
from scientia_x.reasoning_graph import node,audit
from scientia_x.representation_search import optimize

def claim(p,q=None,d=2):
    return node('claim',dict(dimension=d,left=p,right=p if q is None else q))

def test_factor_and_verify():
    p=[[[1,0],'1'],[[1,1],'1'],[[2,0],'1']]
    r=optimize(claim(p))
    assert r['status']=='EXACT_PROOF' and r['costs']['selected']<r['costs']['expanded']
    assert audit(r['nodes'])['statuses'][r['nodes'][-1]['id']]=='EXACT_PROOF'

def test_fixed_baseline_and_no_regression():
    p=[[[0,1],'1'],[[1,0],'1']]
    orig=['pow',p,2];rhs=[[[0,2],'1'],[[1,1],'2'],[[2,0],'1']]
    r=optimize(claim(orig,rhs))
    assert r['status']=='EXACT_PROOF' and r['costs']['selected']<=r['costs']['original']
    assert r['fixed_orders']==2

def test_false_identity_and_limits():
    p=[[[1,0],'1'],[[1,1],'1'],[[2,0],'1']]
    assert optimize(claim(p,[]))['reason']=='input_identity_false'
    for kw in [dict(max_ops=1),dict(max_states=1)]:
        r=optimize(claim(p),**kw)
        assert r['status']=='UNRESOLVED' and 'nodes' not in r
    with pytest.raises(ValueError): optimize(claim(p),max_states=0)

def test_determinism_and_tamper():
    p=[[[1,0],'1'],[[1,1],'1'],[[2,0],'1']]
    c=claim(p);assert optimize(c)==optimize(c)
    c['payload']['right']=[]
    with pytest.raises(ValueError):optimize(c)

def test_constant_and_zero():
    for p in ([],[[[0,0],'3']],[[[1,2],'-2']]):
        r=optimize(claim(p));assert r['status']=='EXACT_PROOF'
        assert r['costs']['selected']==r['costs']['original']

def test_seeded_controls():
    from itertools import product
    rng=Random(17043)
    basis=[e for e in product(range(3),repeat=3) if sum(e)<=4]
    for _ in range(60):
        terms=sorted(rng.sample(basis,8))
        p=[[list(e),str(rng.choice([-2,-1,1,2]))] for e in terms]
        r=optimize(claim(p,d=3))
        assert r['status']=='EXACT_PROOF'
        assert r['costs']['selected']<=r['costs']['best_fixed']<=r['costs']['expanded']
        assert r['work']<=100000


def test_adaptive_strict_improvement_over_all_fixed_orders():
    p=[[[0,0,1],'-1'],[[0,2,2],'-1'],[[1,0,2],'1'],[[1,1,0],'-1'],
       [[1,1,2],'-2'],[[1,2,0],'1'],[[2,0,0],'-2'],[[2,2,0],'-1']]
    r=optimize(claim(p,d=3))
    assert r['status']=='EXACT_PROOF'
    assert r['costs']==dict(original=28,expanded=28,best_fixed=18,selected=17)
    assert r['fixed_orders']==6
    assert r['fixed_search_work']+r['adaptive_search_work']+r['verification_work']<=r['work']
