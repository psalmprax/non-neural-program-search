from fractions import Fraction
from itertools import product
import random
import sqlite3
import pytest
from scientia_x import resumable_catalog as rc
from scientia_x.analytical_cost import geometry
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm


@pytest.mark.parametrize('n,size',[(1,3),(1,9),(2,7),(2,11)])
def test_exact_resume(tmp_path,n,size):
    p=tmp_path/'resume.db'; q=tmp_path/'direct.db'
    rng=random.Random(1010)
    spent=0; calls=0
    while True:
        budget=rng.randint(1,5000) if calls else 1
        r=rc.advance(p,n,size,budget=budget); calls+=1
        spent+=r['attempts']
        assert 0<=r['attempts']<=budget and spent==r['cumulative']
        if r['complete']: break
    direct=rc.advance(q,n,size,budget=200000)
    lower,_,final=geometry(n,size)
    assert direct['complete'] and spent==lower+final==direct['attempts']
    assert rc.read_complete(p,n,size)[0]==rc.read_complete(q,n,size)[0]
    assert rc.advance(p,n,size,budget=1)['attempts']==0


@pytest.mark.parametrize('size',[3,7,9])
def test_reuse_across_grids_and_strategies(tmp_path,size):
    lower=tmp_path/'lower.db'; full=tmp_path/'full.db'
    assert rc.advance(lower,2,size-2,budget=200000)['complete']
    assert rc.advance(full,2,size,budget=200000)['complete']
    grids=(tuple(product(range(-2,3),repeat=2)),((0,0),(1,0),(0,1)),
           ((Fraction(1,2),0),(0,Fraction(-1,3)),(1,1)))
    for rows in grids:
        targets=tuple(dict.fromkeys((tuple(x*y for x,y in rows),tuple(x+y for x,y in rows),tuple(x**6+y**6 for x,y in rows))))
        ref=run_arm('shared_scan',rows,targets,size,200000)
        assert ref['complete']
        for mode,path in [('catalog',full),('scan',lower),('global',lower)]:
            r=rc.query(path,rows,targets,size,budget=200000,mode=mode)
            assert r['complete'] and signature(r,rows,targets)==signature(ref,rows,targets)
            assert r['attempts']==r['materialized']+r['planning_attempts']+r['execution_attempts']
            for cap in (1,max(1,r['attempts']-1)):
                t=rc.query(path,rows,targets,size,budget=cap,mode=mode)
                assert not t['complete'] and not t['fits'] and t['attempts']<=cap


def test_checkpoint_integrity_and_atomic_failure(tmp_path,monkeypatch):
    p=tmp_path/'resume.db'
    r=rc.advance(p,2,7,budget=55)
    assert not r['complete']
    with pytest.raises(rc.CheckpointError): rc.read_complete(p,2,7)
    with pytest.raises(rc.CheckpointError): rc.advance(p,1,7,budget=100)
    with pytest.raises(rc.CheckpointError): rc.advance(p,2,9,budget=100)
    original=rc.candidate
    def fail(*args): raise RuntimeError('interrupted transaction')
    with monkeypatch.context() as m:
        m.setattr(rc,'candidate',fail)
        with pytest.raises(RuntimeError): rc.advance(p,2,7,budget=100)
    after=rc.advance(p,2,7,budget=1)
    assert after['cumulative']==56
    with monkeypatch.context() as m:
        m.setattr(rc,'fingerprint',lambda:'other implementation')
        with pytest.raises(rc.CheckpointError): rc.advance(p,2,7,budget=100)
    with sqlite3.connect(p) as db:
        db.execute("UPDATE catalog SET body=?",(b'{}',))
    with pytest.raises(rc.CheckpointError): rc.advance(p,2,7,budget=100)
    assert rc.candidate is original


def test_validated_session_reuse(tmp_path):
    p=tmp_path/'lower.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    s=rc.CatalogSession(p,2,5)
    assert s.restored_polynomials==112
    for rows in (((0,0),(1,0),(0,1)),((Fraction(1,2),0),(0,Fraction(-1,3)),(1,1))):
        targets=(tuple(x+y for x,y in rows),)
        ref=rc.query(p,rows,targets,7,budget=200000,mode='global')
        r=s.query(rows,targets,7,budget=200000,mode='global')
        assert r['restored_polynomials']==0 and ref['restored_polynomials']==112
        assert r['attempts']==ref['attempts'] and signature(r,rows,targets)==signature(ref,rows,targets)
    with pytest.raises(rc.CheckpointError):
        s.query(rows,targets,9,budget=200000,mode='global')
