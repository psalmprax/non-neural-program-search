from fractions import Fraction
from itertools import product
import random
import sqlite3
import os
import subprocess
import sys
import pytest
from scientia_x import continuation as c, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm


@pytest.mark.parametrize('size',[3,7,9])
def test_modes_and_chunked_switches(tmp_path,size):
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,size-2,budget=200000)['complete']
    session=rc.CatalogSession(p,2,size-2)
    for i,rows in enumerate((((0,0),(1,0),(0,1)),((Fraction(1,2),0),(0,Fraction(-1,3)),(1,1)))):
        targets=tuple(dict.fromkeys((tuple(x+y for x,y in rows),tuple(x*y for x,y in rows),tuple(0 for _ in rows))))
        ref=run_arm('shared_scan',rows,targets,size,200000)
        assert ref['complete']
        for mode in ('scan','index','mixed'):
            path=tmp_path/f'{i}-{mode}.db'; rng=random.Random(11); spent=0; calls=0
            while True:
                cap=1 if not calls else rng.randint(200,1500)
                r=c.advance(path,session,rows,targets,size,budget=cap,mode=('scan' if calls%2 else 'index') if mode=='mixed' else mode)
                calls+=1; spent+=r['attempts']
                assert r['attempts']<=cap and r['cumulative']==spent==sum(r['counts'].values())
                if r['complete']: break
                assert not r['fits']
            assert signature(r,rows,targets)==signature(ref,rows,targets)
            if mode=='mixed' and size>=7: assert r['switches']>0
            if mode!='mixed':
                direct=c.advance(tmp_path/f'{i}-{mode}-direct.db',session,rows,targets,size,budget=200000,mode=mode)
                assert direct['complete'] and direct['counts']==r['counts'] and direct['fits']==r['fits']
            assert c.advance(path,session,rows,targets,size,budget=1,mode='index')['attempts']==0


def test_partial_index_and_switch(tmp_path):
    p=tmp_path/'cat.db'; q=tmp_path/'query.db'
    rc.advance(p,2,5,budget=200000); s=rc.CatalogSession(p,2,5)
    rows=((0,0),(1,0),(0,1)); targets=((0,1,1),)
    # 112 vectors, one setup, one index insertion.
    a=c.advance(q,s,rows,targets,7,budget=114,mode='index')
    assert a['phase']=='build' and a['index_entries']==1 and a['counts']['insertions']==1
    b=c.advance(q,s,rows,targets,7,budget=1,mode='scan')
    assert b['phase']=='build' and b['index_entries']==2 and b['restored'][1]==1
    r=c.advance(q,s,rows,targets,7,budget=200000,mode='scan')
    ref=run_arm('shared_scan',rows,targets,7,200000)
    assert r['complete'] and r['switches']==1 and signature(r,rows,targets)==signature(ref,rows,targets)
    assert r['counts']['vectors']==112 and r['counts']['setup']==100


def test_identity_corruption_and_zero_capacity(tmp_path):
    p=tmp_path/'cat.db'; q=tmp_path/'query.db'
    rc.advance(p,1,5,budget=200000); s=rc.CatalogSession(p,1,5)
    rows=((0,),(1,)); targets=((0,1),)
    a=c.advance(q,s,rows,targets,7,budget=10,mode='index',capacity=0)
    with pytest.raises(rc.CheckpointError): c.advance(q,s,rows,targets,7,budget=10,mode='index',capacity=1)
    with pytest.raises(rc.CheckpointError): c.advance(q,s,rows,((1,1),),7,budget=10,mode='scan',capacity=0)
    b=c.advance(q,s,rows,targets,7,budget=200000,mode='index',capacity=0)
    assert b['complete'] and b['counts']['insertions']==0
    assert signature(b,rows,targets)==signature(run_arm('shared_scan',rows,targets,7,200000),rows,targets)
    with sqlite3.connect(q) as db: db.execute('UPDATE continuation SET body=?',(b'{}',))
    with pytest.raises(rc.CheckpointError): c.advance(q,s,rows,targets,7,budget=10,mode='scan',capacity=0)


def test_abrupt_exit_before_commit(tmp_path):
    p=tmp_path/'cat.db'; q=tmp_path/'query.db'
    rc.advance(p,2,5,budget=200000); s=rc.CatalogSession(p,2,5)
    rows=((0,0),(1,0),(0,1)); targets=((0,1,1),)
    a=c.advance(q,s,rows,targets,7,budget=1,mode='index')
    code='''import os,sys
from scientia_x import continuation as c, resumable_catalog as rc
s=rc.CatalogSession(sys.argv[1],2,5)
original=c.evaluate
count=0
def fail(*args):
    global count
    count+=1
    if count==4: os._exit(73)
    return original(*args)
c.evaluate=fail
c.advance(sys.argv[2],s,((0,0),(1,0),(0,1)),((0,1,1),),7,budget=50,mode='index')
'''
    child=subprocess.run([sys.executable,'-c',code,str(p),str(q)],timeout=30)
    assert child.returncode==73
    b=c.advance(q,s,rows,targets,7,budget=1,mode='index')
    assert b['cumulative']==a['cumulative']+1


def test_concurrent_advances(tmp_path):
    p=tmp_path/'cat.db'; q=tmp_path/'query.db'
    rc.advance(p,2,5,budget=200000); s=rc.CatalogSession(p,2,5)
    rows=((0,0),(1,0),(0,1)); targets=((0,1,1),)
    a=c.advance(q,s,rows,targets,7,budget=10,mode='index')
    code="""import sys,json
from scientia_x import continuation as c, resumable_catalog as rc
s=rc.CatalogSession(sys.argv[1],2,5)
r=c.advance(sys.argv[2],s,((0,0),(1,0),(0,1)),((0,1,1),),7,budget=40,mode='index')
print(json.dumps(r['cumulative']))
"""
    workers=[subprocess.Popen([sys.executable,'-c',code,str(p),str(q)],stdout=subprocess.PIPE,text=True) for _ in range(2)]
    results=[]
    for child in workers:
        out,_=child.communicate(timeout=30)
        assert child.returncode==0; results.append(int(out))
    assert sorted(results)==[a['cumulative']+40,a['cumulative']+80]
    r=c.advance(q,s,rows,targets,7,budget=200000,mode='index')
    ref=c.advance(tmp_path/'direct.db',s,rows,targets,7,budget=200000,mode='index')
    assert r['complete'] and r['counts']==ref['counts'] and r['fits']==ref['fits']
