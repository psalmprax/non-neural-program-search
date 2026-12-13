"""Independent exhaustive cost and complete-hypothesis controls for shared planning."""
from collections import defaultdict
from itertools import product
import random
from fractions import Fraction
import pytest
from scientia_x.deep_residual import search, normal
from scientia_x.global_batch_plan import plan_batch, execute_batch, search_batch


def value(op,a,b):
    if op=='add': return tuple(x+y for x,y in zip(a,b))
    if op=='sub': return tuple(x-y for x,y in zip(a,b))
    if op=='rsub': return tuple(y-x for x,y in zip(a,b))
    return tuple(x*y for x,y in zip(a,b))


def oracle(parts,targets,cap):
    groups=defaultdict(list)
    fixed=0
    for p,(A,B) in enumerate(parts):
        for op in ('add','sub','rsub','mul'):
            for a in A:
                av=a[2]
                support=tuple(i for i,x in enumerate(av) if op!='mul' or x)
                valid=[t for t in targets if op!='mul' or all(x or not y for x,y in zip(av,t))]
                if not valid: fixed+=1
                elif not support: fixed+=len(B)
                else:
                    hits=sum(sum(value(op,av,b[2])==t for b in B) for t in valid)
                    groups[p,support].append((len(B),len(valid)+hits))
    costs=[]
    for (p,s),qs in groups.items():
        n=len(parts[p][1]); costs.append((n,sum(a for a,b in qs),n+sum(min(a,b) for a,b in qs)))
    best=min((fixed+sum(i if flag else s for flag,(n,s,i) in zip(flags,costs)),
              sum(n for flag,(n,s,i) in zip(flags,costs) if flag))
             for flags in product((False,True),repeat=len(costs))
             if sum(n for flag,(n,s,i) in zip(flags,costs) if flag)<=cap)
    return best


def test_exact_batch_allocation_and_execution():
    rng=random.Random(606)
    alphabet=(-1,0,1,Fraction(1,2))
    for _ in range(120):
        def layer(n): return [(i,i,tuple(rng.choice(alphabet) for _ in range(3))) for i in range(n)]
        parts=[(layer(rng.randint(1,4)),layer(rng.randint(1,5))) for _ in range(2)]
        targets=tuple(dict.fromkeys(tuple(rng.choice(alphabet) for _ in range(3)) for _ in range(3)))
        cap=rng.randint(0,20)
        q,s,c=plan_batch(parts,targets,cap,lambda:True)
        assert (c['execution_cost'],c['entries'])==oracle(parts,targets,cap)
        spent=0
        def charge():
            nonlocal spent
            spent+=1
            return True
        actual=set()
        for op,a,b,t in execute_batch(parts,q,s,charge):
            charge()
            v=value(op,a[2],b[2])
            if t is not None: assert v==targets[t]
            if v in targets: actual.add((op,tuple(a[2]),tuple(b[2]),v))
        expected={(op,tuple(a[2]),tuple(b[2]),value(op,a[2],b[2])) for A,B in parts for a in A for b in B
                  for op in ('add','sub','rsub','mul') if value(op,a[2],b[2]) in targets}
        assert actual==expected and spent==c['execution_cost']


def test_complete_sparse_batches_and_budgets():
    rng=random.Random(20261212)
    for _ in range(20):
        rows=tuple(tuple(rng.choice((-1,0,1,Fraction(1,2))) for _ in range(2)) for _ in range(3))
        targets=tuple(dict.fromkeys(tuple(rng.choice((-1,0,1)) for _ in rows) for _ in range(3)))
        ref=[search(rows,t,max_nodes=7,cap=200000,inverse=False) for t in targets]
        expected=[{normal(e,2) for e in r['fits']} for r in ref]
        assert all(r['complete'] for r in ref)
        for capacity in (0,32,128,4096):
            r=search_batch(rows,targets,max_nodes=7,cap=200000,index_capacity=capacity)
            assert r['complete'] and r['attempts']==r['lower_attempts']+r['planning_attempts']+r['execution_attempts']
            assert [{normal(e,2) for e in f} for f in r['fits']]==expected
            assert r['certificate']['entries']<=capacity
        for cap in (1,100,1000):
            r=search_batch(rows,targets,max_nodes=7,cap=cap)
            assert r['attempts']<=cap and r['complete']==(r['status']=='COMPLETE')
            assert all({normal(e,2) for e in f}<=ref for f,ref in zip(r['fits'],expected))


def test_dense_shared_scan_and_fail_closed():
    rows=tuple(product(range(-3,4),repeat=2))
    targets=tuple(tuple(f(*row) for row in rows) for f in (lambda x,y:x**4,lambda x,y:x*x*y*y))
    r=search_batch(rows,targets,max_nodes=7,cap=200000)
    s=search_batch(rows,targets,max_nodes=7,cap=200000,optimize=False)
    assert r['complete'] and s['complete']
    assert [{normal(e,2) for e in f} for f in r['fits']]==[{normal(e,2) for e in f} for f in s['fits']]
    assert r['attempts']<s['attempts']
    limited=search_batch(rows,targets,max_nodes=7,cap=r['attempts']-1)
    assert not limited['complete'] and limited['certificate']==r['certificate']
    assert limited['execution_attempts']==0
    with pytest.raises(ValueError): search_batch(rows,(targets[0],targets[0]),max_nodes=7,cap=100)
