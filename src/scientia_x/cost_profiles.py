"""Local, provenance-bound exact action cost observations; never cached verdicts."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from fractions import Fraction
from .deep_residual import _bounded, evaluate, normal
from .meta_residual_plan import ARMS, MAX_BUDGET, run_arm


class ProfileConflict(RuntimeError):
    pass


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def engine_id():
    root = Path(__file__).parent
    names = ('cost_profiles.py', 'deep_residual.py', 'multiplicative_index.py',
             'global_residual_plan.py', 'global_batch_plan.py', 'meta_residual_plan.py')
    return digest(('cost-profile-v1', sys.version, tuple((n, hashlib.sha256((root/n).read_bytes()).hexdigest()) for n in names)))


def workload(rows, targets, size):
    rows, targets = tuple(map(tuple, rows)), tuple(map(tuple, targets))
    if type(size) is not int or size not in (3,5,7,9,11):
        raise ValueError('node limit')
    if not 1<=len(rows)<=64 or not 1<=len(rows[0])<=2 or any(len(r)!=len(rows[0]) or any(not _bounded(x,100) for x in r) for r in rows):
        raise ValueError('rows')
    if not 1<=len(targets)<=16 or any(len(t)!=len(rows) or any(not _bounded(x,10**12) for x in t) for t in targets) or len(set(targets))!=len(targets):
        raise ValueError('targets')
    def pack(v):
        return tuple(tuple((Fraction(x).numerator,Fraction(x).denominator) for x in r) for r in v)
    # Preserve int vs Fraction: equal numeric vectors can exercise different code paths.
    types = tuple(tuple(type(x).__name__ for x in r) for r in rows+targets)
    return rows, targets, digest((size,pack(rows),pack(targets),types))


def actions_checked(actions, budget):
    actions = tuple(tuple(a) for a in actions)
    if type(budget) is not int or not 1<=budget<=MAX_BUDGET:
        raise ValueError('budget')
    if not 1<=len(actions)<=64 or any(len(a)!=2 or a[0] not in ARMS or type(a[1]) is not int or not 1<=a[1]<=MAX_BUDGET for a in actions) or len(set(actions))!=len(actions):
        raise ValueError('actions')
    return actions


def signature(result, rows, targets):
    if type(result['complete']) is not bool:
        raise ProfileConflict('invalid completion flag')
    if not result['complete']:
        return None
    if len(result['fits'])!=len(targets):
        raise ProfileConflict('missing target result')
    forms=[]
    for t, fits in zip(targets,result['fits']):
        if any(tuple(evaluate(e,r) for r in rows)!=t for e in fits):
            raise ProfileConflict('incompatible expression')
        ns=tuple(sorted({normal(e,len(rows[0])) for e in fits}))
        if len(ns)!=len(fits):
            raise ProfileConflict('duplicate normal form')
        forms.append(ns)
    return digest(forms)


class Profiles:
    def __init__(self,path):
        self.engine=engine_id()
        self.db=sqlite3.connect(path,timeout=5)
        self.db.execute('CREATE TABLE IF NOT EXISTS costs (engine TEXT, task TEXT, arm TEXT, cap INTEGER, spent INTEGER NOT NULL, complete INTEGER NOT NULL, signature TEXT, checksum TEXT NOT NULL, PRIMARY KEY(engine,task,arm,cap))')
        self.db.commit()

    def __enter__(self): return self
    def __exit__(self,*args): self.db.close()

    def read(self, task):
        records={}
        sigs=set()
        for arm,cap,spent,complete,sig,checksum in self.db.execute('SELECT arm,cap,spent,complete,signature,checksum FROM costs WHERE engine=? AND task=?',(self.engine,task)):
            if arm not in ARMS or type(cap) is not int or not 1<=cap<=MAX_BUDGET or type(spent) is not int or not 0<=spent<=cap or complete not in (0,1) or (complete and (not isinstance(sig,str) or len(sig)!=64)) or (not complete and sig is not None) or checksum!=digest((self.engine,task,arm,cap,spent,complete,sig)):
                raise ProfileConflict('corrupt observation')
            if complete: sigs.add(sig)
            records[arm,cap]=(spent,bool(complete),sig)
        if len(sigs)>1: raise ProfileConflict('complete hypothesis disagreement')
        return records

    def observe(self,task,arm,cap,result,rows,targets,size):
        if workload(rows,targets,size)[2]!=task:
            raise ProfileConflict('workload identity mismatch')
        spent=result['attempts']
        if arm not in ARMS or type(cap) is not int or not 1<=cap<=MAX_BUDGET or type(spent) is not int or not 0<=spent<=cap:
            raise ProfileConflict('invalid attempt accounting')
        sig=signature(result,rows,targets)
        complete=int(result['complete'])
        checksum=digest((self.engine,task,arm,cap,spent,complete,sig))
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            records=self.read(task)
            observed=(spent,bool(complete),sig)
            if (arm,cap) in records and records[arm,cap]!=observed:
                raise ProfileConflict('deterministic replay mismatch')
            if sig is not None and any(c and s!=sig for _,c,s in records.values()):
                raise ProfileConflict('complete hypothesis disagreement')
            self.db.execute('INSERT OR IGNORE INTO costs VALUES (?,?,?,?,?,?,?,?)',(self.engine,task,arm,cap,spent,complete,sig,checksum))


def calibrate(store,rows,targets,size,actions,*,budget):
    actions=actions_checked(actions,budget)
    rows,targets,key=workload(rows,targets,size)
    known=store.read(key); spent=hits=0; launches=[]
    for arm,cap in actions:
        if (arm,cap) in known:
            hits+=1
            continue
        if cap+1>budget-spent: continue
        r=run_arm(arm,rows,targets,size,cap)
        store.observe(key,arm,cap,r,rows,targets,size)
        spent+=1+r['attempts']; launches.append((arm,cap,r['attempts'],r['complete']))
    records=store.read(key)
    return dict(task=key,attempts=spent,cache_hits=hits,launches=tuple(launches),
                coverage=sum(a in records for a in actions),requested=len(actions))


def solve_profiled(store,rows,targets,size,actions,*,budget):
    actions=actions_checked(actions,budget)
    rows,targets,key=workload(rows,targets,size)
    records=store.read(key)
    eligible=tuple(a for a in actions if a[1]+1<=budget)
    known=[a for a in eligible if a in records and records[a][1]]
    coverage=sum(a in records for a in eligible)
    if known:
        arm,cap=min(known,key=lambda a:(records[a][0],a))
        selection='EXACT_OBSERVED_ACTION_MINIMUM' if coverage==len(eligible) else 'BEST_MEASURED_ACTION'
    else:
        unmeasured=[a for a in eligible if a not in records]
        if not unmeasured:
            return dict(status='LIMIT',complete=False,attempts=0,fits=(),selection='NO_ELIGIBLE_UNMEASURED_ACTION',coverage=coverage,eligible=len(eligible))
        arm,cap=min(unmeasured,key=lambda a:(a[0]!='separate_fixed',-a[1],a[0]))
        selection='UNMEASURED_BASELINE' if not records else 'UNMEASURED_EXPLORATION'
    r=run_arm(arm,rows,targets,size,cap)
    store.observe(key,arm,cap,r,rows,targets,size)
    return dict(status='COMPLETE' if r['complete'] else 'LIMIT',complete=r['complete'],attempts=1+r['attempts'],
                fits=r['fits'] if r['complete'] else (),selection=selection,arm=arm,cap=cap,
                coverage=coverage,eligible=len(eligible))
