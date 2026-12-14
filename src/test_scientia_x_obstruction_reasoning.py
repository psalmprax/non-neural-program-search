import copy
from random import Random
import pytest
from scientia_x.reasoning_graph import node, audit
from scientia_x.obstruction_reasoning import diagnose


def claim(l,r,d=2):
    return node('claim',dict(dimension=d,left=l,right=r))


def test_prove_and_repair():
    x=[[[1,0],'1']]; y=[[[0,1],'1']]
    a=claim(['add',x,y],[[[0,1],'1'],[[1,0],'1']])
    assert diagnose(a)['status']=='EXACT_PROOF'
    b=claim(x,y)
    out=diagnose(b)
    assert out['status']=='EXACT_COUNTEREXAMPLE' and out['repair_status']=='EXACT_PROOF'
    assert audit(out['nodes'])['statuses'][out['nodes'][-1]['id']]=='EXACT_COUNTEREXAMPLE'
    assert audit(out['repair_nodes'])['statuses'][out['repair_nodes'][-1]['id']]=='EXACT_PROOF'
    assert out['repair_nodes'][0]['id']!=b['id']


def test_root_trap_and_probe_bound():
    x=[[[1],'1']]; p=x
    for i in range(1,6):
        p=['mul',p,[[[0],str(-i)],[[1],'1']]]
    out=diagnose(claim(p,[],1))
    assert out['point']==['6'] and out['probes']==7
    assert out['status']=='EXACT_COUNTEREXAMPLE'


def test_seeded_four_dimensional_controls():
    rng=Random(17042)
    for _ in range(100):
        # Products with roots at zero and one of 1, 2, or 3 in each
        # variable; specialization avoids a Cartesian grid search.
        factors=[]
        for j in range(4):
            e=[0]*4;e[j]=1;f=e[:];f[j]=2
            factors.append([[e,str(-rng.choice([1,2,3]))],[f,'1']])
        p=['mul',['mul',factors[0],factors[1]],['mul',factors[2],factors[3]]]
        out=diagnose(claim(p,[],4))
        assert out['status']=='EXACT_COUNTEREXAMPLE'
        assert out['probes']<=20
        assert out['work']<=100000


def test_budget_abstains_and_retains_verified_witness():
    a=claim([[[1,0],'1']],[[[0,1],'1']])
    assert diagnose(a,max_ops=1)['status']=='UNRESOLVED'
    full=diagnose(a)
    assert full['work']>1
    partial=diagnose(a,max_ops=full['work']-1)
    assert partial['status']=='EXACT_COUNTEREXAMPLE'
    assert partial['repair_status']=='UNRESOLVED'
    assert partial['work']<=full['work']-1
    assert 'repair_nodes' not in partial


def test_bad_inputs_and_unrepresentable_repair():
    a=claim([[[1,0],'1']],[])
    bad=copy.deepcopy(a);bad['payload']['right']=[[[1,0],'1']]
    with pytest.raises(ValueError):diagnose(bad)
    x=[[[1,0],'1']]
    out=diagnose(claim(['pow',['pow',x,2],4],[]))
    assert out['status']=='EXACT_COUNTEREXAMPLE'
    assert out['repair_status']=='UNRESOLVED'


def test_determinism():
    a=claim([[[1,0],'1']],[[[0,1],'1']])
    assert diagnose(a)==diagnose(copy.deepcopy(a))
