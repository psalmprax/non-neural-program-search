from fractions import Fraction as Q
import copy
import itertools
import random
import pytest
import numpy as np
from scientia_x.implicit_geometry import discover
from scientia_x.implicit_geometry_verify import verify
from scientia_x.implicit_noisy_geometry import discover_noisy,verify_noisy

def splits(fn,seed=8,count=44):
    rng=random.Random(seed);seen=set();out=[]
    for n in (count,18,18,18):
        rows=[]
        for _ in range(n*100):
            r=fn(tuple(Q(rng.randrange(1,300),rng.randrange(1,11)) for _ in range(3)))
            if r not in seen:seen.add(r);rows.append(r)
            if len(rows)==n:break
        assert len(rows)==n
        out.append(rows)
    return out

def replay(cert,data):
    return verify(cert,data[0],adjudication=data[1],forward=data[2],replication=data[3])

def test_product_exact_and_binding():
    data=splits(lambda u:(u[0],u[1],u[0]*u[1]))
    cert=discover(data[0],degree=2,max_scope=3)
    r=replay(cert,data)
    assert r['admitted']==1 and r['observed_chart_space_complete']
    assert cert['generators']==[[[[0,0,1],'1'],[[1,1,0],'-1']]]
    forged=copy.deepcopy(cert);forged['generators'][0][0][1]='2'
    with pytest.raises(ValueError):replay(forged,data)
    with pytest.raises(ValueError):verify(cert,data[0],adjudication=data[0],forward=data[2],replication=data[3])

def test_graded_curve_correction():
    data=splits(lambda u:(u[0],(1-u[0]**2)/(1+u[0]**2),2*u[0]/(1+u[0]**2)))
    cert=discover(data[0],degree=3,max_scope=3)
    z=replay(cert,data);assert z['admitted']>=4
    chart=cert['charts'][-1]
    # Curve has multiple quadratic relations: cubic spanning alone cannot
    # substitute for the degree-two generator quotient.
    assert chart['graded_nullities'][1]>=3
    assert sum(max(sum(e) for e,c in p)==2 for p in cert['generators'])>=3
    forged=copy.deepcopy(cert);forged['charts'][-1]['graded_nullities'][1]-=1
    with pytest.raises(ValueError):replay(forged,data)

def test_scope_expansion_and_bad_prime():
    data=splits(lambda u:(u[0],u[1],u[2],u[0]*u[1]+u[2]*u[2]))
    local=discover(data[0],degree=2,max_scope=3)
    assert replay(local,data)['admitted']==0
    expanded=discover(data[0],degree=2,max_scope=4)
    assert replay(expanded,data)['admitted']==1
    p=65521
    data=splits(lambda u:(u[0]/p,u[1],u[0]*u[1]/p))
    cert=discover(data[0],degree=2,max_scope=3)
    assert all(c['prime']!=p for c in cert['charts'])
    assert replay(cert,data)['admitted']==1

def test_minor_tamper_and_underidentified():
    data=splits(lambda u:(u[0],u[1],u[0]*u[1]))
    cert=discover(data[0],degree=2,max_scope=3)
    corrupt=copy.deepcopy(cert);corrupt['charts'][-1]['minor_rows'][0]=len(data[0])
    with pytest.raises(ValueError):replay(corrupt,data)
    with pytest.raises(ValueError):discover(data[0][:5],degree=3,max_scope=3)

def test_intervention_rejects_apparent_law():
    train=[(i,i) for i in range(10,30)]
    cert=discover(train,degree=2,max_scope=2)
    result=verify(cert,train,adjudication=[(i,i) for i in range(40,60)],
                  forward=[(i,i+7) for i in range(70,90)],replication=[(i,i+9) for i in range(100,120)])
    assert result['relations']==1 and result['admitted']==0
    assert result['relations_status'][0]['passes']['adjudication']

def noise_fixture(seed=928831,sigma=.05):
    rng=np.random.default_rng(seed);perm=rng.permutation(7).tolist();blocks=[]
    for split,n in enumerate((384,128,128,128)):
        u=rng.uniform(-1.3,1.3,(n,7))
        if split==2:u=rng.uniform(-2.2,2.2,(n,7))
        x,y=u[:,0],u[:,1];u[:,2]=x*x*x+x*y+y*y
        blocks.append(u[:,perm]+rng.normal(0,sigma,(n,7)))
    return blocks,perm

def test_noise_moment_recovery_and_training_binding():
    b,p=noise_fixture()
    result=discover_noisy(b[0],[.05]*7,mode='moment')
    r=verify_noisy(result,b[0],adjudication=b[1],forward=b[2],replication=b[3])
    assert r['admitted']==1
    q=next(x for x in r['statuses'] if x['admitted'])
    found={}
    for e,c in q['terms']:
        full=[0]*3
        for i,k in zip(q['scope'],e):full[p[i]]=k
        found[tuple(full)]=c
    truth={(0,0,1):1,(3,0,0):-1,(1,1,0):-1,(0,2,0):-1}
    assert found==truth or found=={e:-v for e,v in truth.items()}
    mutated=b[0].copy();mutated[0,0]+=.001
    with pytest.raises(ValueError):verify_noisy(result,mutated,adjudication=b[1],forward=b[2],replication=b[3])
    with pytest.raises(ValueError):verify_noisy(result,b[0],adjudication=b[0],forward=b[2],replication=b[3])

def test_noisy_null_control():
    rng=np.random.default_rng(12817);a=[rng.uniform(-1,1,(128,5)) for _ in range(4)]
    p=discover_noisy(a[0],[.03]*5,mode='moment')
    assert verify_noisy(p,a[0],adjudication=a[1],forward=a[2],replication=a[3])['admitted']==0
