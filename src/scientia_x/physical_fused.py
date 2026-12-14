"""Conservative Linux worker resource envelopes for managed fused search.

Reservations bound allocated worker CPU/wall allowances, not exact consumed
resources. Parent overhead, kernel timing granularity, and aggregate concurrent
RSS/disk are outside the guarantee. The local store and workers are trusted.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from fractions import Fraction

MAX_REPLY = 32 * 1024**2
MAX_CATALOG = 64 * 1024**2


def _integer(x, lo, hi, name):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(name)
    return x


def _digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _file_digest(path):
    if not 0 < path.stat().st_size <= MAX_CATALOG:
        raise ValueError('catalog file size')
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):
            h.update(chunk)
    return h.hexdigest()


def _tools():
    if sys.platform != 'linux':
        raise RuntimeError('Linux worker limits required')
    prlimit, timeout = shutil.which('prlimit'), shutil.which('timeout')
    if not prlimit or not timeout:
        raise RuntimeError('prlimit and GNU timeout required')
    return prlimit,timeout


def _reached_file_limit(file_bytes, *streams):
    """True if a captured stream reached the file-size limit (a write beyond it is cut there)."""
    return any(f.seek(0,os.SEEK_END)>=file_bytes for f in streams)


def _run(command, payload, *, cpu, wall, memory, file_bytes):
    """Use kernel limits BEFORE exec and an external elapsed-time watchdog.

    This is private and only runs trusted worker commands. SIGKILL is an
    ambiguous resource/termination outcome, never proof of a specific limit.
    """
    prlimit,timeout=_tools()
    argv=[timeout,'--signal=KILL',f'{wall}s',prlimit,
          f'--cpu={cpu}:{cpu}',f'--as={memory}:{memory}',
          f'--fsize={file_bytes}:{file_bytes}','--core=0:0','--',*command]
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    start=time.monotonic_ns()
    with tempfile.TemporaryFile() as inp, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        inp.write(payload); inp.seek(0)
        p=subprocess.Popen(argv,stdin=inp,stdout=out,stderr=err,env=env,start_new_session=True)
        try:
            code=p.wait(timeout=wall+5)
        except BaseException as e:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()
            if isinstance(e,subprocess.TimeoutExpired):
                return dict(status='WATCHDOG_LIMIT',parent_wall_ns=time.monotonic_ns()-start)
            raise
        elapsed=time.monotonic_ns()-start
        # A write past the file-size limit is cut at the limit. Whether the worker is then killed or ends
        # normally depends on the platform and the worker: CPython ignores SIGXFSZ, and on some systems it
        # exits 0 with its output silently truncated. So a captured stream that reached the limit counts as
        # hitting it, whatever the exit status, and its contents are never parsed as a reply.
        if _reached_file_limit(file_bytes,out,err):
            return dict(status='FILE_LIMIT',returncode=code,parent_wall_ns=elapsed)
        if code:
            err.seek(0)
            return dict(status='WORKER_TERMINATED',returncode=code,parent_wall_ns=elapsed,
                        diagnostic=err.read(2048).decode('utf-8','replace'))
        if out.seek(0,os.SEEK_END)>MAX_REPLY:
            return dict(status='REPLY_LIMIT',parent_wall_ns=elapsed)
        out.seek(0)
        try: reply=json.load(out)
        except (ValueError,UnicodeError,RecursionError):
            return dict(status='INVALID_RECEIPT',parent_wall_ns=elapsed)
        if not isinstance(reply,dict):
            return dict(status='INVALID_RECEIPT',parent_wall_ns=elapsed)
        return dict(status='RECEIVED',parent_wall_ns=elapsed,reply=reply)


def _totals(db):
    cpu,wall,launches=db.execute('SELECT COALESCE(SUM(cpu),0),COALESCE(SUM(wall),0),COUNT(*) FROM physical_reservations').fetchone()
    return dict(cpu_reserved_seconds=cpu,wall_reserved_seconds=wall,launches=launches)


def advance(path,catalog,rows,targets,size,*,budget,lifetime,cpu_lifetime,wall_lifetime,
            cpu,wall,memory=512*1024**2,file_bytes=64*1024**2,capacity=4096,mode='auto'):
    """One isolated chunk. Full worker reservations are never refunded.

    Uses one trusted managed DB; do not call the older engine on this DB.
    The CPU/wall allocation limits are immutable and survive supervisor death.
    A successful result is a worker receipt, not a physical optimality proof.
    """
    from .cost_profiles import workload
    from . import resumable_catalog as rc, budgeted_fused as bf, persistent_fused as pf, continuation
    rows,targets,task=workload(rows,targets,size)
    _tools()
    _integer(budget,1,200000,'budget'); _integer(lifetime,1,2000000,'lifetime')
    _integer(cpu_lifetime,1,86400,'cpu lifetime'); _integer(wall_lifetime,1,86400,'wall lifetime')
    _integer(cpu,1,3600,'cpu allowance'); _integer(wall,1,3600,'wall allowance')
    _integer(memory,64*1024**2,16*1024**3,'address space'); _integer(file_bytes,1024**2,1024**3,'file bytes')
    _integer(capacity,0,4096,'capacity')
    if mode not in ('auto','ordinary','compact'): raise ValueError('mode')
    path=Path(path).resolve(); catalog=Path(catalog).resolve(strict=True)
    if path==catalog: raise ValueError('distinct state and catalog required')
    identity=_digest((task,str(path),str(catalog),_file_digest(catalog),rc.fingerprint(),
                      tuple(_file_digest(Path(p)) for p in (__file__,bf.__file__,pf.__file__,pf.fused_snapshot.__file__,continuation.__file__)),lifetime,cpu_lifetime,wall_lifetime,memory,file_bytes,capacity,mode))
    def pack(v): return [[(Fraction(x).numerator,Fraction(x).denominator,type(x).__name__) for x in r] for r in v]
    request=dict(path=str(path),catalog=str(catalog),rows=pack(rows),targets=pack(targets),size=size,
                 budget=budget,lifetime=lifetime,capacity=capacity,mode=mode)
    db=sqlite3.connect(path,timeout=10)
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS physical_meta (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL)')
            db.execute('''CREATE TABLE IF NOT EXISTS physical_reservations (id INTEGER PRIMARY KEY,
                cpu INTEGER NOT NULL CHECK(cpu>0), wall INTEGER NOT NULL CHECK(wall>0), receipt TEXT)''')
            meta=db.execute('SELECT identity FROM physical_meta WHERE id=1').fetchone()
            if meta is None:
                for name in ('managed','fused'):
                    if db.execute('SELECT 1 FROM sqlite_master WHERE type=\'table\' AND name=?',(name,)).fetchone():
                        raise rc.CheckpointError('cannot adopt previously executed database')
                if db.execute('SELECT 1 FROM physical_reservations LIMIT 1').fetchone():
                    raise rc.CheckpointError('orphan physical ledger')
                db.execute('INSERT INTO physical_meta VALUES (1,?)',(identity,))
            elif meta!=(identity,): raise rc.CheckpointError('physical identity')
            totals=_totals(db)
            if not (0<=totals['cpu_reserved_seconds']<=cpu_lifetime and 0<=totals['wall_reserved_seconds']<=wall_lifetime):
                raise rc.CheckpointError('physical accounting')
            if totals['cpu_reserved_seconds']+cpu>cpu_lifetime or totals['wall_reserved_seconds']+wall>wall_lifetime:
                return dict(status='PHYSICAL_RESERVATION_LIMIT',complete=False,fits=(),**totals)
            rid=db.execute('INSERT INTO physical_reservations(cpu,wall) VALUES (?,?)',(cpu,wall)).lastrowid
        # Any failure before settlement keeps the full resource envelope.
        launch=_run([sys.executable,'-m',__package__+'.physical_fused','--worker'],
                    json.dumps(request,separators=(',',':')).encode(),cpu=cpu,wall=wall,memory=memory,file_bytes=file_bytes)
        if launch['status']=='RECEIVED':
            reply=launch['reply']
            result=reply.get('result')
            metrics=reply.get('metrics')
            if (not isinstance(result,dict) or not isinstance(metrics,dict)
                or type(result.get('complete')) is not bool
                or type(result.get('attempts')) is not int or not 0<=result['attempts']<=budget
                or not isinstance(result.get('status'),str)
                or not isinstance(result.get('fits'),list) or (not result['complete'] and result['fits'])
                or any(type(metrics.get(k)) is not int or metrics[k]<0 for k in ('cpu_ns','wall_ns','peak_rss_kib'))):
                launch=dict(status='INVALID_RECEIPT',parent_wall_ns=launch['parent_wall_ns'])
        with db:
            db.execute('BEGIN IMMEDIATE')
            # Keep telemetry small; the mathematical checkpoint is authoritative.
            receipt={k:v for k,v in launch.items() if k!='reply'}
            if launch['status']=='RECEIVED':
                receipt.update(metrics=metrics,result_status=result['status'],complete=result['complete'])
            if db.execute('UPDATE physical_reservations SET receipt=? WHERE id=? AND receipt IS NULL',
                          (json.dumps(receipt),rid)).rowcount!=1:
                raise rc.CheckpointError('physical receipt settlement')
            totals=_totals(db)
        if launch['status']!='RECEIVED':
            return dict(complete=False,fits=(),**launch,**totals)
        return dict(result,worker_metrics=metrics,parent_wall_ns=launch['parent_wall_ns'],**totals)
    finally: db.close()


def worker():
    import resource
    from . import budgeted_fused as bf,resumable_catalog as rc
    def unpack(v):
        return tuple(tuple(Fraction(a,b) if t=='Fraction' else a if t=='int' and b==1 else
                           float(Fraction(a,b)) if t=='float' else _invalid() for a,b,t in r) for r in v)
    def _invalid(): raise ValueError('numeric type')
    r=json.load(sys.stdin)
    rows,targets=unpack(r['rows']),unpack(r['targets'])
    start=time.monotonic_ns()
    session=rc.CatalogSession(r['catalog'],len(rows[0]),r['size']-2)
    result=bf.advance(r['path'],session,rows,targets,r['size'],budget=r['budget'],
                      lifetime=r['lifetime'],capacity=r['capacity'],mode=r['mode'])
    metrics=dict(cpu_ns=time.process_time_ns(),wall_ns=time.monotonic_ns()-start,
                 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(dict(result=result,metrics=metrics),separators=(',',':')))


if __name__=='__main__':
    if sys.argv[1:]!=['--worker']: raise SystemExit('worker invocation only')
    worker()
