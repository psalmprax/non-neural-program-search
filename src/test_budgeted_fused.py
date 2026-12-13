"""Durable reservation, lost acknowledgement and static bound controls."""
from fractions import Fraction
import random
import subprocess
import sys
import pytest

from scientia_x import budgeted_fused as bf, persistent_fused as pf, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))


def session(tmp_path):
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    return p,rc.CatalogSession(p,2,5)


def child(cat,path,budget,lifetime,when):
    code="""import os,sys
from scientia_x import budgeted_fused as bf, persistent_fused as pf, resumable_catalog as rc
s=rc.CatalogSession(sys.argv[1],2,5)
original=pf.advance
def crash(*a,**k):
    if sys.argv[5]=='after':
        original(*a,**k)
    os._exit(73)
if sys.argv[5]!='normal':
    pf.advance=crash
r=bf.advance(sys.argv[2],s,((0,0),(1,0),(0,1)),((0,1,1),(0,0,0)),7,
             budget=int(sys.argv[3]),lifetime=int(sys.argv[4]))
print(r['accounted'])
"""
    return subprocess.Popen([sys.executable,'-c',code,str(cat),str(path),str(budget),
                             str(lifetime),when],stdout=subprocess.PIPE,text=True)


def test_crash_before_and_after_commit(tmp_path):
    cat,s=session(tmp_path); path=tmp_path/'managed.db'
    a=bf.advance(path,s,ROWS,TARGETS,7,budget=10,lifetime=10000)
    assert a['accounted']==a['cumulative']==10
    for allowance,when in ((25,'before'),(20,'after')):
        p=child(cat,path,allowance,10000,when)
        p.communicate(timeout=30)
        assert p.returncode==73
        if when=='before':
            b=bf.advance(path,s,ROWS,TARGETS,7,budget=10,lifetime=10000)
            assert b['accounted']==45 and b['unacknowledged']==25 and b['cumulative']==20
    r=bf.advance(path,s,ROWS,TARGETS,7,budget=10000,lifetime=10000)
    ref=pf.advance(tmp_path/'direct.db',s,ROWS,TARGETS,7,budget=10000,lifetime=10000)
    assert r['complete'] and r['fits']==ref['fits']
    assert r['cumulative']==ref['cumulative']==1072
    assert r['accounted']==1097 and r['unacknowledged']==45
    again=bf.advance(path,s,ROWS,TARGETS,7,budget=1,lifetime=10000)
    assert again['complete'] and again['attempts']==0 and again['fits']==r['fits']


def test_lost_terminal_acknowledgement_and_exhaustion(tmp_path):
    cat,s=session(tmp_path); path=tmp_path/'lost.db'
    p=child(cat,path,1072,1072,'after')
    p.communicate(timeout=30); assert p.returncode==73
    r=bf.advance(path,s,ROWS,TARGETS,7,budget=1,lifetime=1072)
    assert r['complete'] and r['attempts']==0 and r['accounted']==r['unacknowledged']==1072
    ref=run_arm('shared_scan',ROWS,TARGETS,7,200000)
    assert signature(r,ROWS,TARGETS)==signature(ref,ROWS,TARGETS)
    path=tmp_path/'limit.db'
    r=bf.advance(path,s,ROWS,TARGETS,7,budget=1071,lifetime=1071)
    assert not r['complete'] and not r['fits'] and r['status']=='RESERVATION_LIMIT'
    r=bf.advance(path,s,ROWS,TARGETS,7,budget=1,lifetime=1071)
    assert r['attempts']==0 and not r['fits'] and r['accounted']==1071
    r=bf.advance(tmp_path/'impossible.db',s,ROWS,TARGETS,7,budget=1,lifetime=1)
    assert r['status']=='STRUCTURAL_INFEASIBLE' and r['accounted']==0


def test_concurrent_managed_writers(tmp_path):
    cat,s=session(tmp_path); path=tmp_path/'concurrent.db'
    children=[child(cat,path,100,2000,'normal') for _ in range(2)]
    for p in children:
        p.communicate(timeout=30)
        assert p.returncode==0
    r=bf.advance(path,s,ROWS,TARGETS,7,budget=2000,lifetime=2000)
    assert r['complete'] and r['accounted']==r['cumulative']==1072
    assert r['unacknowledged']==0


def test_bounds_and_dominance(tmp_path):
    _,s=session(tmp_path); rng=random.Random(1515)
    for i in range(16):
        rows=tuple(tuple(rng.choice((-1,0,1,Fraction(1,2))) for _ in range(2)) for _ in range(3))
        targets=tuple(dict.fromkeys(tuple(rng.choice((-1,0,1)) for _ in rows) for _ in range(3)))
        capacity=rng.choice((0,8,32,4096)); ref=run_arm('shared_scan',rows,targets,7,200000)
        costs=[]
        for mode in ('ordinary','auto'):
            while True:
                r=bf.advance(tmp_path/f'{i}-{mode}.db',s,rows,targets,7,budget=137,
                             lifetime=10000,capacity=capacity,mode=mode)
                assert r['accounted']==r['cumulative']<=10000 and r['unacknowledged']==0
                if r['complete']: break
                assert not r['fits']
            assert signature(r,rows,targets)==signature(ref,rows,targets)
            assert r['bounds'][0]<=r['cumulative']<=r['bounds'][1]
            costs.append(r['cumulative'])
        assert costs[1]<=costs[0]


def test_binding_and_unmanaged_adoption(tmp_path):
    _,s=session(tmp_path); p=tmp_path/'managed.db'
    bf.advance(p,s,ROWS,TARGETS,7,budget=5,lifetime=10000)
    for kwargs in (dict(lifetime=10001),dict(mode='ordinary'),dict(capacity=0)):
        with pytest.raises(rc.CheckpointError):
            bf.advance(p,s,ROWS,TARGETS,7,**(dict(budget=5,lifetime=10000)|kwargs))
    p=tmp_path/'unmanaged.db'
    pf.advance(p,s,ROWS,TARGETS,7,budget=5,lifetime=10000)
    with pytest.raises(rc.CheckpointError):
        bf.advance(p,s,ROWS,TARGETS,7,budget=5,lifetime=10000)
