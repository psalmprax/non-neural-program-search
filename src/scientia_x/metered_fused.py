"""Measured settlement of normally reaped trusted Linux workers.

Uncertain launches retain their entire allocation. Metered credits are not
an exact bound on all physical consumption or a physical optimum.
"""
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from . import physical_fused as ph

US=1_000_000


def run_metered(command,payload,*,cpu,wall_ms,memory,file_bytes):
    """wait4 on the specific timeout child, including normally waited descendants."""
    prlimit,timeout=ph._tools()
    argv=[timeout,'--signal=KILL',f'{wall_ms//1000}.{wall_ms%1000:03d}s',prlimit,
          f'--cpu={cpu}:{cpu}',f'--as={memory}:{memory}',f'--fsize={file_bytes}:{file_bytes}',
          '--core=0:0','--',*command]
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with tempfile.TemporaryFile() as inp,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        inp.write(payload); inp.seek(0)
        start=time.monotonic_ns()
        p=subprocess.Popen(argv,stdin=inp,stdout=out,stderr=err,env=env,start_new_session=True)
        try:
            deadline=start+(wall_ms+5000)*1_000_000
            while True:
                pid,status,usage=os.wait4(p.pid,os.WNOHANG)
                if pid:
                    p.returncode=os.waitstatus_to_exitcode(status)
                    break
                if time.monotonic_ns()>=deadline:
                    raise subprocess.TimeoutExpired(argv,wall_ms/1000+5)
                time.sleep(.002)
        except BaseException as e:
            if p.returncode is None:
                try: os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                try:
                    _,status,_=os.wait4(p.pid,0)
                    p.returncode=os.waitstatus_to_exitcode(status)
                except ChildProcessError:
                    p.returncode=-signal.SIGKILL
            if isinstance(e,subprocess.TimeoutExpired): return dict(status='WATCHDOG_LIMIT')
            raise
        # Round upward, including a one-microsecond guard per float component.
        measured=dict(cpu_us=math.ceil(usage.ru_utime*US)+math.ceil(usage.ru_stime*US)+2,
                      wall_us=(time.monotonic_ns()-start+999)//1000,
                      peak_rss_kib=usage.ru_maxrss)
        # Output that reached the file-size limit was cut there; see physical_fused._run.
        if ph._reached_file_limit(file_bytes,out,err):
            return dict(status='FILE_LIMIT',returncode=p.returncode,measured=measured)
        if p.returncode:
            return dict(status='WORKER_TERMINATED',returncode=p.returncode,measured=measured)
        if out.seek(0,os.SEEK_END)>ph.MAX_REPLY: return dict(status='REPLY_LIMIT',measured=measured)
        out.seek(0)
        try: reply=json.load(out)
        except (ValueError,UnicodeError,RecursionError): return dict(status='INVALID_RECEIPT',measured=measured)
        if not isinstance(reply,dict): return dict(status='INVALID_RECEIPT',measured=measured)
        return dict(status='RECEIVED',measured=measured,reply=reply)


def _totals(db):
    c,w,n,unknown=db.execute('''SELECT COALESCE(SUM(COALESCE(cpu_used,cpu)),0),
        COALESCE(SUM(COALESCE(wall_used,wall)),0),COUNT(*),
        COALESCE(SUM(CASE WHEN cpu_used IS NULL THEN 1 ELSE 0 END),0) FROM metered_calls''').fetchone()
    return dict(cpu_accounted_us=c,wall_accounted_us=w,launches=n,unsettled_or_failed=unknown)


def advance(path,catalog,rows,targets,size,*,budget,lifetime,cpu_lifetime_us,wall_lifetime_us,
            cpu,wall_ms,memory=512*1024**2,file_bytes=64*1024**2,capacity=4096,mode='auto'):
    """Reserve whole-second CPU and millisecond wall envelopes; settle normal receipts in us.

    Never refund a failed, unknown, malformed or over-envelope receipt. A
    measured overrun blocks future launches on this DB.
    Uses the existing exact worker; old physical-managed DBs cannot be adopted.
    """
    from .cost_profiles import workload
    from . import resumable_catalog as rc,budgeted_fused as bf,persistent_fused as pf,continuation
    rows,targets,task=workload(rows,targets,size)
    ph._tools(); integer=ph._integer
    integer(budget,1,200000,'budget'); integer(lifetime,1,2000000,'lifetime')
    integer(cpu_lifetime_us,1,86400*US,'cpu lifetime'); integer(wall_lifetime_us,1,86400*US,'wall lifetime')
    integer(cpu,1,3600,'cpu allowance'); integer(wall_ms,1,3600000,'wall allowance')
    integer(memory,64*1024**2,16*1024**3,'address space'); integer(file_bytes,1024**2,1024**3,'file bytes')
    integer(capacity,0,4096,'capacity')
    if mode not in ('auto','ordinary','compact'): raise ValueError('mode')
    path=Path(path).resolve(); catalog=Path(catalog).resolve(strict=True)
    if path==catalog: raise ValueError('distinct state and catalog required')
    identity=ph._digest((task,str(path),str(catalog),ph._file_digest(catalog),rc.fingerprint(),
        tuple(ph._file_digest(Path(p)) for p in (__file__,ph.__file__,bf.__file__,pf.__file__,pf.fused_snapshot.__file__,continuation.__file__)),
        lifetime,cpu_lifetime_us,wall_lifetime_us,memory,file_bytes,capacity,mode))
    def pack(v): return [[(Fraction(x).numerator,Fraction(x).denominator,type(x).__name__) for x in r] for r in v]
    request=dict(path=str(path),catalog=str(catalog),rows=pack(rows),targets=pack(targets),size=size,
                 budget=budget,lifetime=lifetime,capacity=capacity,mode=mode)
    c,w=cpu*US,wall_ms*1000
    db=sqlite3.connect(path,timeout=10)
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS metered_meta (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL, blocked INTEGER NOT NULL DEFAULT 0)')
            db.execute('''CREATE TABLE IF NOT EXISTS metered_calls (id INTEGER PRIMARY KEY,
              cpu INTEGER NOT NULL CHECK(cpu>0),wall INTEGER NOT NULL CHECK(wall>0),
              cpu_used INTEGER CHECK(cpu_used>=0 AND cpu_used<=cpu),
              wall_used INTEGER CHECK(wall_used>=0 AND wall_used<=wall),receipt TEXT,
              CHECK((cpu_used IS NULL)=(wall_used IS NULL)))''')
            meta=db.execute('SELECT identity,blocked FROM metered_meta WHERE id=1').fetchone()
            if meta is None:
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name IN ('managed','fused','physical_meta','physical_reservations')").fetchone():
                    raise rc.CheckpointError('cannot adopt previously executed database')
                if db.execute('SELECT 1 FROM metered_calls LIMIT 1').fetchone(): raise rc.CheckpointError('orphan metered ledger')
                db.execute('INSERT INTO metered_meta(id,identity) VALUES (1,?)',(identity,)); blocked=0
            else:
                if meta[0]!=identity: raise rc.CheckpointError('metered identity')
                blocked=meta[1]
            totals=_totals(db)
            if not (0<=totals['cpu_accounted_us']<=cpu_lifetime_us and 0<=totals['wall_accounted_us']<=wall_lifetime_us):
                raise rc.CheckpointError('metered accounting')
            if blocked: return dict(status='ENVELOPE_OVERRUN',complete=False,fits=(),**totals)
            if totals['cpu_accounted_us']+c>cpu_lifetime_us or totals['wall_accounted_us']+w>wall_lifetime_us:
                return dict(status='PHYSICAL_RESERVATION_LIMIT',complete=False,fits=(),**totals)
            rid=db.execute('INSERT INTO metered_calls(cpu,wall) VALUES (?,?)',(c,w)).lastrowid
        launch=run_metered([sys.executable,'-m',__package__+'.physical_fused','--worker'],
              json.dumps(request,separators=(',',':')).encode(),cpu=cpu,wall_ms=wall_ms,memory=memory,file_bytes=file_bytes)
        result=metrics=None; used_c=used_w=None
        measured=launch.get('measured')
        valid_measurement=isinstance(measured,dict) and all(
            type(measured.get(k)) is int and measured[k]>=0 for k in ('cpu_us','wall_us','peak_rss_kib'))
        if valid_measurement and (measured['cpu_us']>c or measured['wall_us']>w):
            launch.update(previous_status=launch['status'],status='ENVELOPE_OVERRUN')
        if launch['status']=='RECEIVED':
            reply=launch['reply']; result=reply.get('result'); metrics=reply.get('metrics')
            if (not isinstance(result,dict) or not isinstance(metrics,dict) or not valid_measurement
                or type(result.get('complete')) is not bool
                or type(result.get('attempts')) is not int or not 0<=result['attempts']<=budget
                or not isinstance(result.get('status'),str) or (result['status']=='COMPLETE')!=result['complete']
                or not isinstance(result.get('fits'),list) or (not result['complete'] and result['fits'])
                or any(type(metrics.get(k)) is not int or metrics[k]<0 for k in ('cpu_ns','wall_ns','peak_rss_kib'))):
                launch['status']='INVALID_RECEIPT'
            else:
                used_c,used_w=measured['cpu_us'],measured['wall_us']
        with db:
            db.execute('BEGIN IMMEDIATE')
            receipt={k:v for k,v in launch.items() if k!='reply'}
            if launch['status']=='RECEIVED': receipt.update(metrics=metrics,result_status=result['status'],complete=result['complete'])
            if launch['status']=='ENVELOPE_OVERRUN': db.execute('UPDATE metered_meta SET blocked=1 WHERE id=1')
            if db.execute('UPDATE metered_calls SET cpu_used=?,wall_used=?,receipt=? WHERE id=? AND receipt IS NULL',
                          (used_c,used_w,json.dumps(receipt),rid)).rowcount!=1:
                raise rc.CheckpointError('metered settlement')
            totals=_totals(db)
            if not (0<=totals['cpu_accounted_us']<=cpu_lifetime_us and 0<=totals['wall_accounted_us']<=wall_lifetime_us):
                raise rc.CheckpointError('metered accounting')
        if launch['status']!='RECEIVED':
            return dict(complete=False,fits=(),**receipt,**totals)
        return dict(result,worker_metrics=metrics,measured=launch['measured'],**totals)
    finally: db.close()
