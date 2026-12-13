"""Persistent measured profiles for fresh, one-shot fused worker actions.

Observed ranges are descriptive, not statistical guarantees. Trusted local
store; do not infer physical optimality or transfer to a different workload.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from . import metered_fused as mf, physical_fused as ph, resumable_catalog as rc
from . import budgeted_fused as bf, persistent_fused as pf, continuation
from .cost_profiles import workload, signature, ProfileConflict

ARMS=('ordinary','compact')
US=1_000_000


def context(catalog,rows,targets,size,*,budget,cpu,wall_ms,memory=512*1024**2,
            file_bytes=64*1024**2,capacity=4096,epoch='default'):
    rows,targets,task=workload(rows,targets,size)
    ph._tools(); integer=ph._integer
    integer(budget,1,200000,'budget'); integer(cpu,1,3600,'cpu')
    integer(wall_ms,1,3600000,'wall'); integer(memory,64*1024**2,16*1024**3,'memory')
    integer(file_bytes,1024**2,1024**3,'file bytes'); integer(capacity,0,4096,'capacity')
    if not isinstance(epoch,str) or not 1<=len(epoch)<=128: raise ValueError('epoch')
    catalog=Path(catalog).resolve(strict=True)
    config=dict(budget=budget,cpu=cpu,wall_ms=wall_ms,memory=memory,file_bytes=file_bytes,capacity=capacity)
    # Conservative local scope: no automatic reuse across boots, affinity,
    # interpreter, source, resource settings or explicit operator epochs.
    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    env=(tuple(os.uname()),boot,tuple(sorted(os.sched_getaffinity(0))),sys.version,
         sys.executable,sys.prefix,tuple(ph._tools()),epoch,
         tuple((k,os.environ.get(k)) for k in ('PYTHONPATH','LD_LIBRARY_PATH','LD_PRELOAD')))
    scope=ph._digest((task,str(catalog),ph._file_digest(catalog),rc.fingerprint(),
          tuple(ph._file_digest(Path(p)) for p in (__file__,mf.__file__,ph.__file__,bf.__file__,pf.__file__,continuation.__file__)),env,config))
    return scope,catalog,rows,targets,config


def _check(data,c,w):
    if not isinstance(data,dict) or type(data.get('complete')) is not bool or not isinstance(data.get('status'),str) or not 1<=len(data['status'])<=64:
        raise ProfileConflict('invalid profile observation')
    if data['complete']:
        if data['status']!='COMPLETE' or not isinstance(data.get('signature'),str) or len(data['signature'])!=64:
            raise ProfileConflict('invalid complete observation')
        for k,lim in (('cpu_us',c),('wall_us',w),('peak_rss_kib',2**40),('elapsed_us',2**63-1),('attempts',200000)):
            if type(data.get(k)) is not int or not 0<=data[k]<=lim: raise ProfileConflict('invalid physical measurement')
        return data['cpu_us'],data['wall_us']
    if data['status']=='COMPLETE' or data.get('signature') is not None:
        raise ProfileConflict('partial observation promoted')
    return c,w


def decision(records,*,objective='cpu_us',min_samples=3,margin_bps=500):
    """Strictly separated observed ranges, otherwise static compact fallback."""
    if objective not in ('cpu_us','elapsed_us'): raise ValueError('objective')
    ph._integer(min_samples,2,100,'minimum samples'); ph._integer(margin_bps,0,10000,'margin')
    summaries={}
    for arm in ARMS:
        rs=[d for a,d in records if a==arm]
        vals=[d[objective] for d in rs if d is not None and d['complete']]
        summaries[arm]=dict(samples=len(vals),uncertain=len(rs)-len(vals),
                            observed_range=(min(vals),max(vals)) if vals else None)
    label='UNMEASURED_STATIC_FALLBACK' if not records else 'OVERLAPPING_OR_INSUFFICIENT_EVIDENCE'
    selected='compact'
    if any(v['uncertain'] for v in summaries.values()): label='FAILURE_OR_PENDING_STATIC_FALLBACK'
    elif all(v['samples']>=min_samples for v in summaries.values()):
        for a,b in (ARMS,ARMS[::-1]):
            if summaries[a]['observed_range'][1]*(10000+margin_bps)<summaries[b]['observed_range'][0]*10000:
                selected=a; label='SEPARATED_OBSERVED_RANGES'; break
    return dict(mode=selected,selection=label,objective=objective,profiles=summaries,
                min_samples=min_samples,margin_bps=margin_bps)


class Profiles:
    def __init__(self,path,*,cpu_budget_us,wall_budget_us,max_trials=256):
        self.path=Path(path).resolve()
        self.limits=(ph._integer(cpu_budget_us,1,86400*US,'profile CPU budget'),
                     ph._integer(wall_budget_us,1,86400*US,'profile wall budget'),
                     ph._integer(max_trials,1,4096,'profile trials'))
        with self.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS profile_meta (id INTEGER PRIMARY KEY CHECK(id=1), limits TEXT NOT NULL)')
            db.execute('''CREATE TABLE IF NOT EXISTS profile_trials (id INTEGER PRIMARY KEY,scope TEXT NOT NULL,arm TEXT NOT NULL,
                cpu INTEGER NOT NULL,wall INTEGER NOT NULL,body TEXT,checksum TEXT NOT NULL)''')
            meta=db.execute('SELECT limits FROM profile_meta WHERE id=1').fetchone()
            if meta is None:
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT IN ('profile_meta','profile_trials','sqlite_sequence')").fetchone(): raise ProfileConflict('not a dedicated profile database')
                if db.execute('SELECT 1 FROM profile_trials LIMIT 1').fetchone(): raise ProfileConflict('orphan profile ledger')
                db.execute('INSERT INTO profile_meta VALUES (1,?)',(json.dumps(self.limits),))
            elif tuple(json.loads(meta[0]))!=self.limits: raise ProfileConflict('immutable profile budget')

    @contextmanager
    def transaction(self):
        db=sqlite3.connect(self.path,timeout=10)
        try:
            with db:
                db.execute('BEGIN IMMEDIATE'); yield db
        finally: db.close()

    @staticmethod
    def checksum(scope,arm,c,w,body): return ph._digest((scope,arm,c,w,body))

    def read(self,db):
        records=[]; cpu=wall=0; sigs={}; blocked_reason=None
        for rid,scope,arm,c,w,body,checksum in db.execute('SELECT id,scope,arm,cpu,wall,body,checksum FROM profile_trials ORDER BY id'):
            if len(records)>=self.limits[2] or arm not in ARMS or type(c) is not int or type(w) is not int or not 1<=c<=3600*US or not 1<=w<=3600*US or checksum!=self.checksum(scope,arm,c,w,body):
                raise ProfileConflict('corrupt physical profile')
            data=None if body is None else json.loads(body)
            if body is not None and data is None: raise ProfileConflict('invalid observation')
            cc,ww=(c,w) if data is None else _check(data,c,w)
            cpu+=cc; wall+=ww
            if data is not None:
                if data['status'] in ('ENVELOPE_OVERRUN','HYPOTHESIS_DISAGREEMENT','INVALID_HYPOTHESES'):
                    blocked_reason=blocked_reason or data['status']
                if data['complete']:
                    if sigs.setdefault(scope,data['signature'])!=data['signature']: raise ProfileConflict('physical arms disagree mathematically')
            records.append((rid,scope,arm,c,w,data))
        if cpu>self.limits[0] or wall>self.limits[1]: raise ProfileConflict('profile budget exceeded')
        return records,dict(cpu_accounted_us=cpu,wall_accounted_us=wall,trials=len(records),blocked=blocked_reason is not None,blocked_reason=blocked_reason)

    def choose(self,scope,**kwargs):
        with self.transaction() as db:
            rs,totals=self.read(db)
        d=decision([(a,v) for _,s,a,_,_,v in rs if s==scope],**kwargs)
        return dict(d,**totals,mode=None,selection='PROFILE_BLOCKED') if totals['blocked'] else dict(d,**totals)

    def trial(self,catalog,rows,targets,size,*,mode,**configuration):
        if mode not in ARMS: raise ValueError('physical mode')
        scope,catalog,rows,targets,cfg=context(catalog,rows,targets,size,**configuration)
        return self._trial(scope,catalog,rows,targets,size,mode,cfg)

    def solve(self,catalog,rows,targets,size,*,objective='cpu_us',min_samples=3,margin_bps=500,**configuration):
        scope,catalog,rows,targets,cfg=context(catalog,rows,targets,size,**configuration)
        selection=self.choose(scope,objective=objective,min_samples=min_samples,margin_bps=margin_bps)
        if selection['mode'] is None: return dict(status='PROFILE_BLOCKED',complete=False,fits=(),decision=selection)
        return dict(self._trial(scope,catalog,rows,targets,size,selection['mode'],cfg),decision=selection)

    def _trial(self,scope,catalog,rows,targets,size,mode,cfg):
        c,w=cfg['cpu']*US,cfg['wall_ms']*1000
        with self.transaction() as db:
            _,totals=self.read(db)
            if totals['blocked'] or totals['trials']>=self.limits[2] or totals['cpu_accounted_us']+c>self.limits[0] or totals['wall_accounted_us']+w>self.limits[1]:
                return dict(status='PROFILE_BLOCKED' if totals['blocked'] else 'PROFILE_RESERVATION_LIMIT',complete=False,fits=(),scope=scope,mode=mode,profile_account=totals)
            rid=db.execute('INSERT INTO profile_trials(scope,arm,cpu,wall,checksum) VALUES (?,?,?,?,?)',
                           (scope,mode,c,w,self.checksum(scope,mode,c,w,None))).lastrowid
        # Any exception before final settlement leaves a durable full reservation.
        start=time.monotonic_ns()
        with tempfile.TemporaryDirectory() as d:
            r=mf.advance(Path(d)/'state.db',catalog,rows,targets,size,mode=mode,lifetime=cfg['budget'],
                         cpu_lifetime_us=c,wall_lifetime_us=w,**cfg)
            if type(r.get('complete')) is not bool: raise ProfileConflict('invalid worker result')
            try: sig=signature(r,rows,targets)
            except ProfileConflict:
                r=dict(status='INVALID_HYPOTHESES',complete=False,fits=()); sig=None
        elapsed=(time.monotonic_ns()-start+999)//1000
        data=dict(status=r['status'],complete=r['complete'],signature=sig)
        if r['complete']:
            m=r['measured']
            if r['launches']!=1 or r['unsettled_or_failed']!=0 or r['cpu_accounted_us']!=m['cpu_us'] or r['wall_accounted_us']!=m['wall_us']:
                raise ProfileConflict('not a settled fresh worker')
            data.update(cpu_us=m['cpu_us'],wall_us=m['wall_us'],peak_rss_kib=m['peak_rss_kib'],elapsed_us=elapsed,attempts=r['attempts'])
        elif r.get('fits'): raise ProfileConflict('partial result promoted')
        elif isinstance(r.get('measured'),dict):
            data['diagnostic_measurements']={k:r['measured'][k] for k in ('cpu_us','wall_us','peak_rss_kib')
                if type(r['measured'].get(k)) is int and r['measured'][k]>=0}
        _check(data,c,w)
        with self.transaction() as db:
            prior,prior_totals=self.read(db)
            if prior_totals['blocked']:
                data=dict(status='PROFILE_BLOCKED',complete=False,signature=None)
                r=dict(status='PROFILE_BLOCKED',complete=False,fits=())
            elif data['complete'] and any(s==scope and v is not None and v['complete'] and v['signature']!=sig for _,s,_,_,_,v in prior):
                data=dict(status='HYPOTHESIS_DISAGREEMENT',complete=False,signature=None,observed_signature=sig)
                r=dict(status='HYPOTHESIS_DISAGREEMENT',complete=False,fits=())
            body=json.dumps(data,sort_keys=True,separators=(',',':'))
            if db.execute('UPDATE profile_trials SET body=?,checksum=? WHERE id=? AND body IS NULL',
                          (body,self.checksum(scope,mode,c,w,body),rid)).rowcount!=1: raise ProfileConflict('profile settlement')
            _,totals=self.read(db)
        return dict(r,scope=scope,mode=mode,observation=data,profile_account=totals)
