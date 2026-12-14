import copy
import pytest
from scientia_x.reasoning_graph import node, audit

X=[[[1,0],'1']]
Y=[[[0,1],'1']]

def claim(l=X,r=X): return node('claim',dict(dimension=2,left=l,right=r))
def proof(c): return node('identity',{},[c['id']])
def counter(c,p): return node('counterexample',dict(point=p),[c['id']])

def test_exact_identity_and_counterexample():
    a,b=claim(),claim(X,Y)
    p,q,r=proof(a),proof(b),counter(b,['1','0'])
    s=counter(b,['0','0'])
    out=audit([p,q,r,s,b,a])['statuses']
    assert [out[n['id']] for n in (p,q,r,s)]==['EXACT_PROOF','REJECTED','EXACT_COUNTEREXAMPLE','REJECTED']

def test_transitive_and_revocation():
    a=claim();p=proof(a)
    b=claim(Y,Y);q=proof(b)
    t=node('transitive',{},[a['id'],p['id'],q['id']])
    assert audit([t,a,b,p,q])['statuses'][t['id']]=='REJECTED'
    assert audit([t,a,b,p,q],revoked_ids=[p['id']])['statuses'][t['id']]=='QUARANTINED'

def test_pins_never_prove_claims():
    p='a'*64;e=node('evidence',dict(pin=p,scope='statistical'))
    a=claim(X,Y)
    bad=node('identity',{},[e['id']])
    with pytest.raises(ValueError):audit([e,bad],trusted_pins=[p])
    assert audit([e],trusted_pins=[p])['statuses'][e['id']]=='PINNED_EVIDENCE'
    assert audit([e])['statuses'][e['id']]=='UNRESOLVED'

def test_tampering_missing_duplicate_and_order():
    a=claim();p=proof(a)
    assert audit([a,p])==audit([p,a])
    with pytest.raises(ValueError,match='missing'):audit([p])
    with pytest.raises(ValueError,match='duplicate'):audit([a,a])
    b=copy.deepcopy(a);b['payload']['right']=Y
    with pytest.raises(ValueError,match='tampered'):audit([b])

def test_budget_exhaustion():
    a=claim(X,Y);c=counter(a,['1','0'])
    assert audit([a,c],max_ops=1)['statuses'][c['id']]=='BUDGET_EXHAUSTED'

def test_moment_certificate_and_false_weights():
    p=dict(points=[[0,0],[0,1],[1,0],[1,1]],degree=2,target=[1,1],weights=['1','-1','-1','1'])
    a=node('annihilator',p)
    b=node('annihilator',dict(p,weights=['0']*4))
    out=audit([a,b])['statuses']
    assert out[a['id']]=='EXACT_MOMENT_CERTIFICATE'
    assert out[b['id']]=='REJECTED'

def test_malformed_and_noncanonical():
    with pytest.raises(ValueError):audit([claim([[[1,0],'2/2']])])
    with pytest.raises(ValueError):audit([claim([[[1,0],'1'],[[1,0],'1']])])
    with pytest.raises(ValueError):node('annotation',{'nested':[[[[[[[[[[[[[[[[[[0]]]]]]]]]]]]]]]]]]})
    with pytest.raises(ValueError):audit([node('arbitrary_code',{})])


def test_expansion_and_positive_transitivity():
    squared=['pow',['add',X,Y],2]
    product_form=['mul',['add',X,Y],['add',X,Y]]
    expanded=[[[0,2],'1'],[[1,1],'2'],[[2,0],'1']]
    a,b,c=claim(squared,product_form),claim(product_form,expanded),claim(squared,expanded)
    p,q=proof(a),proof(b)
    t=node('transitive',{},[c['id'],p['id'],q['id']])
    ns=[t,q,c,b,p,a]
    assert audit(ns)['statuses'][t['id']]=='EXACT_PROOF'
    assert audit(ns,revoked_ids=[p['id']])['statuses'][t['id']]=='QUARANTINED'
    assert audit(ns,max_ops=1)['statuses'][t['id']]=='UNRESOLVED'


def test_intermediate_growth_abstains():
    a=claim(['pow',['pow',X,6],6],X)
    p=proof(a)
    assert audit([a,p])['statuses'][p['id']]=='BUDGET_EXHAUSTED'


def test_frozen_expansion_and_negative_controls():
    from math import comb
    from random import Random
    rng=Random(17041)
    for _ in range(100):
        a,b=rng.choice([-3,-2,-1,1,2,3]),rng.choice([-3,-2,-1,1,2,3])
        n=rng.randrange(1,7)
        linear=[[[0,1],str(b)],[[1,0],str(a)]]
        rhs=[[[k,n-k],str(comb(n,k)*a**k*b**(n-k))] for k in range(n+1)]
        good=claim(['pow',linear,n],rhs)
        wrong=copy.deepcopy(rhs)
        wrong[-1][1]=str(int(wrong[-1][1])+1)
        if wrong[-1][1]=='0': wrong.pop()
        bad=claim(['pow',linear,n],wrong)
        p,q,r=proof(good),proof(bad),counter(bad,['1','0'])
        out=audit([good,bad,p,q,r])['statuses']
        assert [out[z['id']] for z in (p,q,r)]==['EXACT_PROOF','REJECTED','EXACT_COUNTEREXAMPLE']


def test_actual_rdte_annihilator_certificate_replay():
    from scientia_x.annihilator import construct
    c=construct([(0,0),(0,1),(1,0),(1,1)],degree=2,target=(1,1))
    assert c['status']=='IDENTIFIED'
    payload=dict(points=[list(p) for p in c['points']],degree=c['degree'],
                 target=list(c['target']),weights=list(c['weights']))
    n=node('annihilator',payload)
    assert audit([n])['statuses'][n['id']]=='EXACT_MOMENT_CERTIFICATE'
