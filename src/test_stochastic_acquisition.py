"""Independent exact policy oracle and synthetic stochastic controls."""
from fractions import Fraction as F
import random
import pytest
from scientia_x.stochastic_acquisition import Model, plan, ARMS, PROXY


def oracle(rows, weights, n, k, penalty):
    # Unnormalized joint masses: independent recursion without Model.predict,
    # posterior normalization, memoization or production tie handling.
    if n == 0:
        return F(0)
    values = []
    for a in range(3 if k else 2):
        groups = {}
        now = F(0)
        for i, row in enumerate(rows):
            law = row[a+1]
            for cost, label, w in law:
                joint = weights[i]*F(w,sum(x[2] for x in law))
                now += joint*(cost + (penalty if a<2 and not label else 0))
                groups.setdefault((cost,label),[F(0)]*len(rows))[i] += joint
        values.append(now+sum(oracle(rows, v, n-(a<2), k-(a==2),penalty)
                              for v in groups.values() if sum(v)))
    return min(values)


def test_exact_stochastic_oracle():
    rng=random.Random(1532)
    for _ in range(200):
        rows=[]
        for i in range(rng.randint(1,3)):
            laws=[]
            for a in range(2):
                outcomes=rng.sample([(c,b) for c in range(1,5) for b in (False,True)],2)
                laws.append(tuple((c,b,rng.randint(1,5)) for c,b in outcomes))
            laws.append(((1,'a',rng.randint(1,5)),(1,'b',rng.randint(1,5))))
            rows.append((rng.randint(1,5),*laws))
        penalty=rng.randint(0,10); n=rng.randint(1,3); k=rng.randint(0,1)
        model=Model(rows,failure_penalty=penalty)
        r=plan(model,jobs=n,proxies=k)
        assert r['status']=='OPTIMAL_DECLARED_STOCHASTIC_MODEL'
        assert F(*r['expected_loss'])==oracle(rows,model.prior,n,k,penalty)
        assert F(*r['no_proxy_loss'])==oracle(rows,model.prior,n,0,penalty)
        assert F(*r['perfect_information_loss'])<=F(*r['expected_loss'])<=F(*r['no_proxy_loss'])
        assert sum(F(*o['probability']) for o in r['first_outcomes'])==1
        for o in r['first_outcomes']:
            c=model.condition(model.prior,r['action'],o['observation'])
            assert c['probability']==F(*o['probability']) and c['belief']==tuple(F(*x) for x in o['posterior'])
        assert 0<=F(*r['expected_failures'])<=n


def example(proxy_cost=1, informative=True):
    fast=((2,True,1),(3,True,1)); slow=((20,True,1),(21,True,1))
    return [(1,fast,slow,((proxy_cost,'a',9),(proxy_cost,'b',1))),
            (1,slow,fast,((proxy_cost,'a',1 if informative else 9),(proxy_cost,'b',9 if informative else 1)))]


def test_proxy_value_and_negative_controls():
    m=Model(example(),failure_penalty=0)
    r=plan(m,jobs=1,proxies=1)
    assert r['action']==PROXY and r['expected_loss']==(53,10)
    assert r['no_proxy_loss']==(23,2) and r['proxy_option_value']==(31,5)
    assert plan(m,jobs=3,proxies=1)['action']==PROXY
    for rows in (example(proxy_cost=20),example(informative=False)):
        r=plan(Model(rows,failure_penalty=0),jobs=3,proxies=1)
        assert r['action'] in ARMS and r['proxy_option_value']==(0,1)
    assert m.condition(m.prior,PROXY,(1,'unknown'))['status']=='MODEL_MISMATCH'
    assert m.condition(m.prior,PROXY,(1,'a'))['belief']==(F(9,10),F(1,10))


def test_failure_penalty_is_not_completion():
    rows=[(1,((1,False,1),),((10,True,1),),((1,'x',1),))]
    r=plan(Model(rows,failure_penalty=0),jobs=2,proxies=1)
    assert r['action']=='ordinary' and r['expected_failures']==(2,1) and r['expected_loss']==(2,1)
    r=plan(Model(rows,failure_penalty=20),jobs=2,proxies=1)
    assert r['action']=='compact' and r['expected_failures']==(0,1) and r['expected_loss']==(20,1)


def test_caps_and_invalid_model():
    m=Model(example(),failure_penalty=0)
    for kw in (dict(state_cap=1),dict(branch_cap=1)):
        r=plan(m,jobs=3,proxies=1,**kw)
        assert r['status']=='PLANNING_LIMIT' and r['action'] is None
    with pytest.raises(ValueError): plan(m,jobs=True)
    with pytest.raises(ValueError): plan(m,jobs=1,belief=(F(1,3),F(1,3)))
    with pytest.raises(ValueError): m.condition(m.prior,'ordinary',(2,1))
    with pytest.raises(ValueError): Model([(1,((1,True,1),(1,True,1)),((1,True,1),),((1,'x',1),))],failure_penalty=0)
