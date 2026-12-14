"""Independent OS metering, durable settlement and resource failure controls."""
from concurrent.futures import ThreadPoolExecutor
import shutil
import sqlite3
import subprocess
import sys
import threading
import pytest

from scientia_x import metered_fused as mf, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

pytestmark=pytest.mark.skipif(sys.platform!='linux' or not shutil.which('prlimit') or
                             not shutil.which('timeout'),reason='Linux util-linux/coreutils limits required')

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))
KW=dict(lifetime=10000,cpu_lifetime_us=15_000_000,wall_lifetime_us=30_000_000,
        cpu=5,wall_ms=10000)


def catalog(tmp_path):
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    return p


def test_independent_os_measurement():
    kw=dict(cpu=2,wall_ms=3000,memory=128*1024**2,file_bytes=1024**2)
    def run(code,**changes):
        return mf.run_metered([sys.executable,'-S','-c',code],b'',**(kw|changes))
    r=run('import time,json; s=time.process_time()\nwhile time.process_time()-s<.1: pass\nprint(json.dumps({"ok":True}))')
    assert r['status']=='RECEIVED' and r['reply']=={'ok':True}
    assert r['measured']['cpu_us']>=90000
    assert r['measured']['wall_us']>0 and r['measured']['peak_rss_kib']>0
    assert run('while True: pass',cpu=1)['status']=='WORKER_TERMINATED'
    assert run('import time; time.sleep(20)',wall_ms=100)['status']=='WORKER_TERMINATED'
    assert run('print("not-json")')['status']=='INVALID_RECEIPT'
    # Output cut at the file-size limit is never a receipt, whether or not the platform kills the worker.
    assert run('import sys; sys.stdout.write("{}"+" "*(2*1024**2))')['status']=='FILE_LIMIT'
    assert run('import sys; sys.stderr.write("x"*(2*1024**2)); print("{}")')['status']=='FILE_LIMIT'


def test_measured_settlement_and_supervisor_death(tmp_path):
    cat=catalog(tmp_path); path=tmp_path/'state.db'
    a=mf.advance(path,cat,ROWS,TARGETS,7,budget=50,**KW)
    assert a['status']=='LIMIT' and a['cumulative']==50
    assert 0<a['cpu_accounted_us']==a['measured']['cpu_us']<5_000_000
    assert 0<a['wall_accounted_us']==a['measured']['wall_us']<10_000_000
    code="""import os,sys
from scientia_x import metered_fused as mf
mf.run_metered=lambda *a,**k:os._exit(73)
mf.advance(sys.argv[2],sys.argv[1],((0,0),(1,0),(0,1)),((0,1,1),(0,0,0)),7,
           budget=100,lifetime=10000,cpu_lifetime_us=15000000,wall_lifetime_us=30000000,cpu=5,wall_ms=10000)
"""
    p=subprocess.run([sys.executable,'-c',code,str(cat),str(path)],timeout=30)
    assert p.returncode==73
    r=mf.advance(path,cat,ROWS,TARGETS,7,budget=10000,**KW)
    assert r['complete'] and r['cumulative']==1072
    assert r['cpu_accounted_us']==a['cpu_accounted_us']+5_000_000+r['measured']['cpu_us']
    assert r['wall_accounted_us']==a['wall_accounted_us']+10_000_000+r['measured']['wall_us']
    assert r['launches']==3 and r['unsettled_or_failed']==1
    ref=run_arm('shared_scan',ROWS,TARGETS,7,200000)
    assert ref['complete'] and signature(r,ROWS,TARGETS)==signature(ref,ROWS,TARGETS)
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT COUNT(*) FROM metered_calls WHERE receipt IS NULL AND cpu_used IS NULL').fetchone()==(1,)
    with pytest.raises(rc.CheckpointError):
        mf.advance(path,cat,ROWS,TARGETS,7,budget=1,**(KW|dict(cpu_lifetime_us=16_000_000)))


def test_invalid_failure_and_overrun_no_refund(tmp_path,monkeypatch):
    cat=catalog(tmp_path)
    for i,reply in enumerate((
        dict(status='WORKER_TERMINATED',measured=dict(cpu_us=1,wall_us=1,peak_rss_kib=1)),
        dict(status='RECEIVED',measured=dict(cpu_us=1,wall_us=1,peak_rss_kib=1),reply={}),
        dict(status='WORKER_TERMINATED',measured=dict(cpu_us=5_000_001,wall_us=1,peak_rss_kib=1)),
    )):
        path=tmp_path/f'failure-{i}.db'
        monkeypatch.setattr(mf,'run_metered',lambda *a,**k:reply.copy())
        config=KW|dict(cpu_lifetime_us=5_000_000,wall_lifetime_us=10_000_000)
        r=mf.advance(path,cat,ROWS,TARGETS,7,budget=100,**config)
        assert r['status']==('WORKER_TERMINATED','INVALID_RECEIPT','ENVELOPE_OVERRUN')[i]
        assert not r['fits'] and not r['complete']
        assert r['cpu_accounted_us']==5_000_000 and r['wall_accounted_us']==10_000_000
        assert r['unsettled_or_failed']==1
        z=mf.advance(path,cat,ROWS,TARGETS,7,budget=1,**config)
        assert z['launches']==1 and z['status']==('ENVELOPE_OVERRUN' if i==2 else 'PHYSICAL_RESERVATION_LIMIT')
        assert not z['fits']


def test_concurrent_reservations_before_settlement(tmp_path,monkeypatch):
    cat=catalog(tmp_path); path=tmp_path/'state.db'
    entered=threading.Event(); release=threading.Event()
    def mock(*a,**k):
        entered.set()
        assert release.wait(10)
        return dict(status='RECEIVED',measured=dict(cpu_us=100_000,wall_us=200_000,peak_rss_kib=100),
                    reply=dict(result=dict(status='LIMIT',complete=False,attempts=0,fits=[]),
                               metrics=dict(cpu_ns=1,wall_ns=1,peak_rss_kib=1)))
    monkeypatch.setattr(mf,'run_metered',mock)
    config=KW|dict(cpu_lifetime_us=5_000_000,wall_lifetime_us=10_000_000)
    def call():
        return mf.advance(path,cat,ROWS,TARGETS,7,budget=100,**config)
    with ThreadPoolExecutor(max_workers=2) as pool:
        future=pool.submit(call)
        try:
            assert entered.wait(10)
            blocked=call()
            assert blocked['status']=='PHYSICAL_RESERVATION_LIMIT' and blocked['launches']==1
            assert blocked['cpu_accounted_us']==5_000_000
        finally:
            release.set()
        r=future.result(timeout=15)
    assert r['cpu_accounted_us']==100_000 and r['wall_accounted_us']==200_000
    assert r['unsettled_or_failed']==0


def test_old_physical_database_rejected(tmp_path):
    cat=catalog(tmp_path); path=tmp_path/'old.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE physical_meta (id INTEGER PRIMARY KEY,identity TEXT)')
    with pytest.raises(rc.CheckpointError):
        mf.advance(path,cat,ROWS,TARGETS,7,budget=1,**KW)
