"""Linux resource-envelope, persistent allocation and exact-result controls."""
import json
import shutil
import sqlite3
import subprocess
import sys
import pytest

from scientia_x import physical_fused as ph, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

pytestmark=pytest.mark.skipif(sys.platform!='linux' or not shutil.which('prlimit') or
                             not shutil.which('timeout'),reason='Linux util-linux/coreutils limits required')

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))
KW=dict(lifetime=10000,cpu_lifetime=15,wall_lifetime=30,cpu=5,wall=10)


def test_os_worker_envelope():
    kw=dict(cpu=1,wall=3,memory=128*1024**2,file_bytes=1024**2)
    def run(code,**changes):
        return ph._run([sys.executable,'-S','-c',code],b'',**(kw|changes))
    r=run('import resource,json; print(json.dumps(dict(cpu=resource.getrlimit(resource.RLIMIT_CPU),'
          'memory=resource.getrlimit(resource.RLIMIT_AS),file=resource.getrlimit(resource.RLIMIT_FSIZE))))')
    assert r['status']=='RECEIVED'
    assert r['reply']==dict(cpu=[1,1],memory=[128*1024**2]*2,file=[1024**2]*2)
    assert run('while True: pass')['status']=='WORKER_TERMINATED'
    assert run('import time; time.sleep(20)',cpu=3,wall=1)['status']=='WORKER_TERMINATED'
    assert run('x=bytearray(200*1024**2)')['status']=='WORKER_TERMINATED'
    # Over the file-size limit: the stream is cut at the limit; the status must not depend on whether the
    # platform then kills the worker or lets it exit normally.
    assert run('import sys; sys.stdout.write("x"*(2*1024**2))')['status']=='FILE_LIMIT'
    assert run('import sys; sys.stderr.write("x"*(2*1024**2)); print("{}")')['status']=='FILE_LIMIT'
    assert run('import sys; sys.stdout.write("{}"+" "*(2*1024**2))')['status']=='FILE_LIMIT'
    assert run('import sys; sys.stdout.write("{}"+" "*(1024**2-3))')['status']=='RECEIVED'
    assert run('print("not-json")')['status']=='INVALID_RECEIPT'


def catalog(tmp_path):
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    return p


def test_supervisor_crash_and_lifetime(tmp_path):
    cat=catalog(tmp_path); path=tmp_path/'state.db'
    a=ph.advance(path,cat,ROWS,TARGETS,7,budget=50,**KW)
    assert a['status']=='LIMIT' and a['cumulative']==50 and a['cpu_reserved_seconds']==5
    code="""import os,sys
from scientia_x import physical_fused as ph
ph._run=lambda *args,**kwargs:os._exit(73)
ph.advance(sys.argv[2],sys.argv[1],((0,0),(1,0),(0,1)),((0,1,1),(0,0,0)),7,
           budget=100,lifetime=10000,cpu_lifetime=15,wall_lifetime=30,cpu=5,wall=10)
"""
    child=subprocess.run([sys.executable,'-c',code,str(cat),str(path)],timeout=30)
    assert child.returncode==73
    r=ph.advance(path,cat,ROWS,TARGETS,7,budget=10000,**KW)
    assert r['complete'] and r['cumulative']==1072
    assert r['cpu_reserved_seconds']==15 and r['wall_reserved_seconds']==30 and r['launches']==3
    assert all(r['worker_metrics'][k]>=0 for k in ('cpu_ns','wall_ns','peak_rss_kib'))
    ref=run_arm('shared_scan',ROWS,TARGETS,7,200000)
    assert ref['complete'] and signature(r,ROWS,TARGETS)==signature(ref,ROWS,TARGETS)
    limited=ph.advance(path,cat,ROWS,TARGETS,7,budget=1,**KW)
    assert limited['status']=='PHYSICAL_RESERVATION_LIMIT' and not limited['complete'] and not limited['fits']
    assert limited['launches']==3
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT COUNT(*) FROM physical_reservations WHERE receipt IS NULL').fetchone()==(1,)
    with pytest.raises(rc.CheckpointError):
        ph.advance(path,cat,ROWS,TARGETS,7,budget=1,**(KW|dict(cpu_lifetime=16)))


def test_resource_failure_consumes_reservation(tmp_path,monkeypatch):
    cat=catalog(tmp_path); path=tmp_path/'killed.db'; old=ph._run
    monkeypatch.setattr(ph,'_run',lambda cmd,payload,**kw:old(
        [sys.executable,'-S','-c','while True: pass'],b'',**kw))
    kw=KW|dict(cpu_lifetime=1,cpu=1)
    r=ph.advance(path,cat,ROWS,TARGETS,7,budget=100,**kw)
    assert r['status']=='WORKER_TERMINATED' and not r['fits']
    assert r['cpu_reserved_seconds']==1 and r['launches']==1
    r=ph.advance(path,cat,ROWS,TARGETS,7,budget=100,**kw)
    assert r['status']=='PHYSICAL_RESERVATION_LIMIT' and r['launches']==1


def test_binding_and_unmanaged_adoption(tmp_path):
    from scientia_x import budgeted_fused as bf
    cat=catalog(tmp_path); s=rc.CatalogSession(cat,2,5)
    path=tmp_path/'unmanaged.db'
    bf.advance(path,s,ROWS,TARGETS,7,budget=5,lifetime=10000)
    with pytest.raises(rc.CheckpointError):
        ph.advance(path,cat,ROWS,TARGETS,7,budget=5,**KW)
    with pytest.raises(ValueError):
        ph.advance(cat,cat,ROWS,TARGETS,7,budget=5,**KW)
    for change in (dict(cpu=True),dict(wall=0),dict(memory=1),dict(file_bytes=0)):
        with pytest.raises(ValueError):
            ph.advance(tmp_path/'invalid.db',cat,ROWS,TARGETS,7,budget=5,**(KW|change))
