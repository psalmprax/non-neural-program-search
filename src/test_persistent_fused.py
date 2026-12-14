"""Persistent fused search correctness, exact collision bounds and recovery."""
from fractions import Fraction
from itertools import product
import random
import sqlite3
import subprocess
import sys
import pytest

from scientia_x import persistent_fused as pf, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.fused_residual import solve
from scientia_x.meta_residual_plan import run_arm


def test_conditional_group_cost_oracle():
    rng=random.Random(1414)
    for _ in range(500):
        n=rng.randint(1,20)
        hits=tuple(rng.randint(0,n) for _ in range(rng.randint(1,8)))
        build,modes=pf.policy(hits,n)
        actual=n*build+sum(0 if mode=='skip' else n if mode=='scan' else 1+h
                           for mode,h in zip(modes,hits))
        expected=min(sum(0 if not h else 1+h if j else n for h,j in zip(hits,choices))
                     +n*any(choices) for choices in product((0,1),repeat=len(hits)))
        assert actual==expected
    assert pf.policy((20,20),20)==(False,('scan','scan'))
    assert pf.policy((0,0),20)==(False,('skip','skip'))


def run(path,s,rows,targets,size,*,guarded=True,capacity=4096,chunk=200000,lifetime=200000):
    spent=0
    while True:
        r=pf.advance(path,s,rows,targets,size,budget=chunk,lifetime=lifetime,
                     capacity=capacity,guarded=guarded)
        spent+=r['attempts']
        assert 0<=r['attempts']<=chunk
        assert spent==r['cumulative']==sum(r['counts'].values())<=lifetime
        assert r['peak_index_entries']<=capacity
        assert r['peak_projection_refs']<=pf.SUMMARY_LIMIT
        if r['complete'] or r['status']=='LIFETIME_LIMIT':
            return r
        assert not r['fits']


def test_seeded_exact_set_resume_and_lifetime(tmp_path):
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    s=rc.CatalogSession(p,2,5)
    rng=random.Random(1415)
    for i in range(16):
        rows=tuple(tuple(rng.choice((-1,0,1,Fraction(1,2))) for _ in range(2)) for _ in range(3))
        targets=tuple(dict.fromkeys(tuple(rng.choice((-1,0,1)) for _ in rows) for _ in range(3)))
        capacity=rng.choice((0,8,32,4096))
        ref=run_arm('shared_scan',rows,targets,7,200000)
        baseline=solve(s,rows,targets,7,budget=200000,capacity=capacity)
        assert ref['complete'] and baseline['complete']
        for guard in (False,True):
            a=run(tmp_path/f'{i}-{guard}-direct.db',s,rows,targets,7,guarded=guard,capacity=capacity)
            b=run(tmp_path/f'{i}-{guard}-resume.db',s,rows,targets,7,guarded=guard,capacity=capacity,chunk=137)
            assert a['complete'] and b['complete']
            assert a['fits']==b['fits'] and a['counts']==b['counts']
            assert signature(a,rows,targets)==signature(ref,rows,targets)
            assert a['cumulative']<=baseline['attempts']
            if not guard:
                assert a['cumulative']==baseline['attempts']
            z=run(tmp_path/f'{i}-{guard}-limit.db',s,rows,targets,7,guarded=guard,capacity=capacity,
                  chunk=137,lifetime=a['cumulative']-1)
            assert not z['complete'] and not z['fits'] and z['cumulative']==a['cumulative']-1
            assert z['status']=='LIFETIME_LIMIT'
            again=pf.advance(tmp_path/f'{i}-{guard}-limit.db',s,rows,targets,7,budget=1,
                             lifetime=a['cumulative']-1,capacity=capacity,guarded=guard)
            assert again['attempts']==0 and again['status']=='LIFETIME_LIMIT'
            assert pf.advance(tmp_path/f'{i}-{guard}-direct.db',s,rows,targets,7,budget=1,
                              lifetime=200000,capacity=capacity,guarded=guard)['attempts']==0


def test_compact_collision_recovery_and_concurrent_commit(tmp_path):
    p=tmp_path/'catalog.db'; q=tmp_path/'query.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    s=rc.CatalogSession(p,2,5)
    rows=((0,0),(1,0)); targets=tuple((0,k) for k in range(-7,9))
    kw=dict(lifetime=200000,capacity=4096,guarded=True)
    # This cut is inside the first reused projection on the pinned grammar.
    a=pf.advance(q,s,rows,targets,7,budget=1778,**kw)
    assert a['phase']=='profile' and a['counts']['profiles']==3 and not a['fits']
    code="""import os,sys
from scientia_x import persistent_fused as pf, resumable_catalog as rc
s=rc.CatalogSession(sys.argv[1],2,5)
def fail(*args):
    os._exit(73)
pf.combine=fail
pf.advance(sys.argv[2],s,((0,0),(1,0)),tuple((0,k) for k in range(-7,9)),7,
           budget=200000,lifetime=200000)
"""
    child=subprocess.run([sys.executable,'-c',code,str(p),str(q)],timeout=30)
    assert child.returncode==73
    b=pf.advance(q,s,rows,targets,7,budget=1,**kw)
    assert b['cumulative']==a['cumulative']+1
    assert b['phase']=='profile' and b['counts']['profiles']==4
    code="""import sys,json
from scientia_x import persistent_fused as pf, resumable_catalog as rc
s=rc.CatalogSession(sys.argv[1],2,5)
r=pf.advance(sys.argv[2],s,((0,0),(1,0)),tuple((0,k) for k in range(-7,9)),7,
             budget=11,lifetime=200000)
print(json.dumps(r['cumulative']))
"""
    children=[subprocess.Popen([sys.executable,'-c',code,str(p),str(q)],
              stdout=subprocess.PIPE,text=True) for _ in range(2)]
    out=[]
    for child in children:
        result,_=child.communicate(timeout=30)
        assert child.returncode==0
        out.append(int(result))
    assert sorted(out)==[b['cumulative']+11,b['cumulative']+22]
    r=pf.advance(q,s,rows,targets,7,budget=200000,**kw)
    direct=run(tmp_path/'direct.db',s,rows,targets,7)
    baseline=run(tmp_path/'baseline.db',s,rows,targets,7,guarded=False)
    assert r['complete'] and r['counts']==direct['counts'] and r['fits']==direct['fits']
    assert r['cumulative']==2029 and baseline['cumulative']==2045
    assert r['avoided_indexes']==2 and r['classic_dominated_groups']==2
    assert r['universal_hit_queries']==6
    ref=run_arm('shared_scan',rows,targets,7,200000)
    assert signature(r,rows,targets)==signature(baseline,rows,targets)==signature(ref,rows,targets)


def test_checkpoint_binding_and_corruption(tmp_path):
    p=tmp_path/'catalog.db'; q=tmp_path/'query.db'
    rc.advance(p,1,5,budget=200000); s=rc.CatalogSession(p,1,5)
    rows=((0,),(1,)); targets=((0,1),)
    kw=dict(budget=5,lifetime=100)
    pf.advance(q,s,rows,targets,7,**kw)
    for change in (dict(lifetime=101),dict(capacity=0),dict(guarded=False)):
        with pytest.raises(rc.CheckpointError):
            pf.advance(q,s,rows,targets,7,**(kw|change))
    with pytest.raises(rc.CheckpointError):
        pf.advance(q,s,rows,((1,1),),7,**kw)
    with sqlite3.connect(q) as db:
        db.execute('UPDATE fused SET body=?',(b'{}',))
    with pytest.raises(rc.CheckpointError):
        pf.advance(q,s,rows,targets,7,**kw)
    for bad in (False,0,2000001):
        with pytest.raises(ValueError):
            pf.advance(tmp_path/'bad.db',s,rows,targets,7,budget=5,lifetime=bad)


def test_checkpoint_bytes_identical_at_equal_work(tmp_path):
    """Characterize deterministic persistence, including the compact projection cut."""
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    s=rc.CatalogSession(p,2,5)
    rows=((0,0),(1,0)); targets=tuple((0,k) for k in range(-7,9))
    kw=dict(lifetime=200000,capacity=4096,guarded=True)
    resumed=tmp_path/'resumed.db'
    previous=0
    def stored(path):
        with sqlite3.connect(path) as db:
            return db.execute('SELECT body,digest FROM fused WHERE id=1').fetchone()
    for cut in (1,112,113,1778,1779,2028,2029):
        direct=tmp_path/f'direct-{cut}.db'
        a=pf.advance(direct,s,rows,targets,7,budget=cut,**kw)
        b=pf.advance(resumed,s,rows,targets,7,budget=cut-previous,**kw)
        assert a['cumulative']==b['cumulative']==cut
        assert stored(direct)==stored(resumed)
        assert {k:v for k,v in a.items() if k not in ('attempts','restored')} == {
            k:v for k,v in b.items() if k not in ('attempts','restored')}
        if cut in (1778,1779):
            assert b['phase']=='profile'
        assert b['complete']==(cut==2029)
        previous=cut


def test_invalid_snapshot_object_is_explicit_and_unchanged(tmp_path):
    import hashlib
    p=tmp_path/'catalog.db'; q=tmp_path/'query.db'
    assert rc.advance(p,1,5,budget=200000)['complete']
    s=rc.CatalogSession(p,1,5)
    rows=((0,),(1,)); targets=((0,1),)
    kw=dict(budget=5,lifetime=100)
    pf.advance(q,s,rows,targets,7,**kw)
    body=b'[]'; digest=hashlib.sha256(body).hexdigest()
    with sqlite3.connect(q) as db:
        db.execute('UPDATE fused SET body=?,digest=?',(body,digest))
    with pytest.raises(rc.CheckpointError,match='snapshot object'):
        pf.advance(q,s,rows,targets,7,**kw)
    with sqlite3.connect(q) as db:
        assert db.execute('SELECT body,digest FROM fused WHERE id=1').fetchone()==(body,digest)

