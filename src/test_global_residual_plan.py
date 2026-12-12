"""Independent optimality oracle and end-to-end search controls."""
from itertools import product
import random
import pytest
from scientia_x.global_residual_plan import choose
from scientia_x.deep_residual import search, normal


def exhaustive(groups, cap):
    candidates = []
    for mask in product((False,True),repeat=len(groups)):
        picks=tuple(i for i,v in enumerate(mask) if v)
        used=sum(groups[i][0] for i in picks)
        if used <= cap:
            saved=sum(groups[i][1]-groups[i][2] for i in picks)
            candidates.append((-saved,used,picks))
    neg,used,picks=min(candidates)
    return used,-neg,picks


def test_exact_knapsack_against_exhaustive():
    rng=random.Random(20261212)
    for _ in range(500):
        groups=[(rng.randint(1,12),rng.randint(0,40),rng.randint(0,40)) for _ in range(rng.randint(1,10))]
        cap=rng.randint(0,40)
        assert choose(groups,cap,lambda:True)==exhaustive(groups,cap)


def test_global_complete_sets_and_caps():
    rng=random.Random(12345)
    for _ in range(30):
        rows=tuple(tuple(rng.choice((-1,0,1)) for _ in range(2)) for _ in range(3))
        target=tuple(rng.choice((-1,0,1)) for _ in rows)
        forward=search(rows,target,max_nodes=7,cap=200000,inverse=False)
        assert forward['complete']
        for capacity in (0,32,128,4096):
            plan=search(rows,target,max_nodes=7,cap=200000,inverse=True,inverse_multiply=True,
                        global_plan=True,index_capacity=capacity)
            assert plan['complete']
            assert {normal(e,2) for e in plan['fits']}=={normal(e,2) for e in forward['fits']}
            c=plan['global_certificate']
            assert c['entries']<=capacity
            assert (c['entries'],c['saved'],c['selected'])==exhaustive(c['groups'],capacity)
            assert c['execution_cost']==c['baseline']-c['saved']
        for cap in (1,100,1000):
            r=search(rows,target,max_nodes=7,cap=cap,inverse=True,inverse_multiply=True,global_plan=True)
            assert r['attempts']<=cap
            assert {normal(e,2) for e in r['fits']}<={normal(e,2) for e in forward['fits']}
            assert r['complete']==(r['status']=='COMPLETE')


def test_certified_plan_is_not_completed_execution():
    rows=((0,),(1,)); target=(0,1)
    full=search(rows,target,max_nodes=7,cap=200000,inverse=True,inverse_multiply=True,global_plan=True)
    limited=search(rows,target,max_nodes=7,cap=full['attempts']-1,inverse=True,inverse_multiply=True,global_plan=True)
    assert limited['status']=='LIMIT' and not limited['complete']
    assert limited['global_certificate']==full['global_certificate']
    assert limited['attempts']<full['attempts']
    with pytest.raises(ValueError):
        search(rows,target,max_nodes=7,cap=1000,inverse=True,inverse_multiply=True,global_plan=True,first=True)
