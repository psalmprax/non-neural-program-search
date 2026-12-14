from copy import deepcopy
from random import Random
import pytest
from scientia_x.computational_dag import compile_dag, verify, pin

X = [[[1,0],'1']]
Y = [[[0,1],'1']]


def check(expr, d=2):
    c = compile_dag(expr, dimension=d)
    assert c['status']=='COMPILED'
    v = verify(c['program'], expr, dimension=d, expected_pin=c['program_pin'])
    assert v['status']=='EXACT_PROOF'
    assert v['arithmetic_cost']==c['shared_cost']
    return c


def test_shared_and_commuted_subexpressions():
    a=['add',X,Y]; b=['add',Y,X]
    c=check(['mul',a,b])
    assert c['unshared_cost']==3 and c['shared_cost']==2
    assert c==compile_dag(['mul',a,b],dimension=2)


def test_constants_zero_powers_cancellation():
    for expr in ([], [[[0,0],'3/2']], ['pow',X,0], ['pow',['add',X,Y],4],
                 ['add',X,['neg',X]], [[[2,1],'-2/3']]):
        check(expr)


def test_false_and_pin_tampering():
    c=check(['mul',X,Y]); p=deepcopy(c['program'])
    assert verify(p,X,dimension=2,expected_pin=c['program_pin'])['status']=='REJECTED'
    p['instructions'][-1][0]='add'
    with pytest.raises(ValueError,match='commitment'):verify(p,X,dimension=2,expected_pin=c['program_pin'])
    assert verify(p,['add',X,Y],dimension=2,expected_pin=pin(p))['status']=='EXACT_PROOF'


def test_malformed_cycles_duplicate_unused():
    c=check(['add',X,Y]); p=c['program']
    for rows,output in [([['var',0],['neg',1]],1),([['var',0],['var',0],['add',0,1]],2),
                        ([['var',0],['var',1]],0),([['var',0],['var',1],['add',1,0]],2),
                        ([['const','2/2']],0),([['var',True]],0),([['var',0],['sub',0,0]],1)]:
        bad=dict(p,instructions=rows,output=output)
        with pytest.raises(ValueError):verify(bad,X,dimension=2,expected_pin=pin(bad))


def test_budget_and_dimension():
    e=['pow',['add',X,Y],4]; c=check(e)
    assert compile_dag(e,dimension=2,max_ops=1)['status']=='UNRESOLVED'
    assert verify(c['program'],e,dimension=2,expected_pin=c['program_pin'],max_ops=1)['status']=='BUDGET_EXHAUSTED'
    with pytest.raises(ValueError,match='dimension'):verify(c['program'],e,dimension=3,expected_pin=c['program_pin'])
    large=['pow',['pow',X,6],6]; c=compile_dag(large,dimension=2)
    assert verify(c['program'],large,dimension=2,expected_pin=c['program_pin'])['status']=='BUDGET_EXHAUSTED'


def test_constructed_controls():
    rng=Random(17044)
    for _ in range(100):
        a=[[[0,1],str(rng.choice([-3,-2,-1,1,2,3]))],[[1,0],str(rng.choice([-3,-2,-1,1,2,3]))]]
        e=['add',['mul',a,X],['mul',a,Y]]
        c=check(e)
        assert c['shared_cost']<c['unshared_cost']
        assert verify(c['program'],[],dimension=2,expected_pin=c['program_pin'])['status']=='REJECTED'


def test_proof_graph_binding_revocation_and_transitivity():
    from scientia_x.reasoning_graph import node,audit
    a=['add',X,Y]; e=['mul',a,a]
    expanded=[[[0,2],'1'],[[1,1],'2'],[[2,0],'1']]
    c=check(e)
    claim=node('claim',dict(dimension=2,left=e,right=expanded))
    proof=node('dag_identity',dict(program=c['program'],program_pin=c['program_pin']),[claim['id']])
    other=node('claim',dict(dimension=2,left=expanded,right=['pow',a,2]))
    p2=node('identity',{},[other['id']])
    target=node('claim',dict(dimension=2,left=e,right=['pow',a,2]))
    trans=node('transitive',{},[target['id'],proof['id'],p2['id']])
    nodes=[trans,proof,target,other,p2,claim]
    out=audit(nodes)
    assert out['statuses'][trans['id']]=='EXACT_PROOF'
    assert audit(nodes,revoked_ids=[proof['id']])['statuses'][trans['id']]=='QUARANTINED'
    assert audit([claim,proof],max_ops=1)['statuses'][proof['id']]=='BUDGET_EXHAUSTED'
    wrong=node('claim',dict(dimension=2,left=e,right=X))
    bad=node('dag_identity',proof['payload'],[wrong['id']])
    assert audit([wrong,bad])['statuses'][bad['id']]=='REJECTED'
    bad_pin=node('dag_identity',dict(program=c['program'],program_pin='f'*64),[claim['id']])
    with pytest.raises(ValueError,match='commitment'):audit([claim,bad_pin])
