"""Trusted local target-specific continuation with a bounded retained index.

Switch modes at query boundaries; committed vectors, candidates and index
insertions are never charged twice. This is not a global planner certificate.
"""
from collections import defaultdict
from fractions import Fraction
import hashlib
from pathlib import Path
import sqlite3
import json
from . import resumable_catalog as rc
from .cost_profiles import workload
from .deep_residual import combine, evaluate, normal, vector
from .multiplicative_index import quotient

MAX_BYTES = 32 * 1024**2
COUNTERS = ('vectors', 'setup', 'insertions', 'probes', 'candidates')


def pack(v):
    return [[Fraction(x).numerator, Fraction(x).denominator] for x in v]


def unpack(v):
    return tuple(a if b==1 else Fraction(a,b) for a,b in v)


def key_for(op, av, target, support):
    if op=='add': return tuple(y-x for x,y in zip(av,target))
    if op=='sub': return tuple(x-y for x,y in zip(av,target))
    if op=='rsub': return tuple(x+y for x,y in zip(av,target))
    if any(not x and y for x,y in zip(av,target)): return None
    return tuple(quotient(target[i],av[i]) for i in support)


def checkpoint_identity(session, task, capacity):
    return hashlib.sha256(rc.encoded((task,capacity,rc.fingerprint(),
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        [e for L in session._raw.values() for e,p in L]))).hexdigest()


def advance(path, session, rows, targets, size, *, budget, mode, capacity=4096, plan=None):
    """Advance at most budget charged actions and atomically save progress.

    One query setup, one vector, one index insertion, one batch probe or one
    candidate costs one unit. Restore/validation and I/O are separate.
    The active query finishes in its original mode before a requested switch.
    Only complete results are exposed. A failed transaction may lose its chunk.
    """
    rows,targets,task=workload(rows,targets,size)
    if session.n!=len(rows[0]) or session.ceiling!=size-2:
        raise rc.CheckpointError('session grammar mismatch')
    if type(budget) is not int or not 1<=budget<=200000 or mode not in ('scan','index','planned') or type(capacity) is not int or not 0<=capacity<=4096:
        raise ValueError('continuation configuration')
    raw=session._raw
    flat=[item for L in raw.values() for item in L]
    ids={s:list(range(sum(len(raw[t]) for t in raw if t<s),sum(len(raw[t]) for t in raw if t<=s))) for s in raw}
    parts=rc.parts(ids,size)
    queries=[(p,op,a) for p,(A,B) in enumerate(parts) for op in rc.OPS for a in A]
    identity=checkpoint_identity(session,task,capacity)
    db=sqlite3.connect(path,timeout=10)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS continuation (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL, digest TEXT NOT NULL)')
        db.commit()
        with db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT length(body),digest FROM continuation WHERE id=1').fetchone()
            if row:
                if not 0<row[0]<=MAX_BYTES: raise rc.CheckpointError('continuation size')
                body=db.execute('SELECT body FROM continuation WHERE id=1').fetchone()[0]
                if hashlib.sha256(body).hexdigest()!=row[1]: raise rc.CheckpointError('continuation checksum')
                d=json.loads(body)
                if d['identity']!=identity: raise rc.CheckpointError('continuation identity')
            else:
                d=dict(identity=identity,v=[],fits=[[] for _ in targets],q=0,pos=0,phase='setup',index=None,hits=[],counts=dict.fromkeys(COUNTERS,0),switches=0,last_mode=None)
            stored=d.get('plan')
            if mode=='planned':
                from .retention_plan import planner_id
                if stored is None:
                    if row or plan is None:
                        raise rc.CheckpointError('planned execution requires a fresh checkpoint and plan')
                    stored=plan
                    d['plan']=stored
                elif plan is not None and rc.encoded(plan)!=rc.encoded(stored):
                    raise rc.CheckpointError('plan replacement')
                if (not isinstance(stored,dict) or stored.get('status')!='OPTIMAL_ORDERED_ONE_INDEX_MODEL'
                    or stored.get('identity')!=identity or stored.get('planner_id')!=planner_id()
                    or stored.get('task')!=task or stored.get('capacity')!=capacity
                    or stored.get('vectors')!=len(flat)
                    or len(stored.get('schedule',()))!=len(queries)
                    or any(m not in ('scan','index') for m in stored['schedule'])
                    or type(stored.get('execution_cost')) is not int or stored['execution_cost']<len(flat)
                    or type(stored.get('planning_attempts')) is not int or not 1<=stored['planning_attempts']<=2000000):
                    raise rc.CheckpointError('invalid plan')
            elif stored is not None or plan is not None:
                raise rc.CheckpointError('planned checkpoint mode mismatch')
            vs=[unpack(v) for v in d['v']]
            if len(vs)>len(flat) or any(len(v)!=len(rows) for v in vs) or not 0<=d['q']<=len(queries) or set(d['counts'])!=set(COUNTERS) or any(type(c) is not int or c<0 for c in d['counts'].values()) or d['counts']['vectors']!=len(vs):
                raise rc.CheckpointError('continuation accounting')
            if d['phase'] not in ('setup','scan','build','probe','hits') or (len(vs)<len(flat) and (d['q'] or d['phase']!='setup')):
                raise rc.CheckpointError('continuation phase')
            positions={t:i for i,t in enumerate(targets)}
            fits=[[] for _ in targets]; seen=set()
            if len(d['fits'])!=len(targets): raise rc.CheckpointError('fit count')
            for i,fs in enumerate(d['fits']):
                for e in fs:
                    e,nodes=rc.thaw(e,session.n); p=normal(e,session.n)
                    if nodes>size or p in seen or tuple(evaluate(e,r) for r in rows)!=targets[i]: raise rc.CheckpointError('fit validation')
                    seen.add(p); fits[i].append(e)
            buckets=defaultdict(list)
            ix=d['index']
            if ix is not None:
                p,support=ix['group']; B=parts[p][1]
                if len(ix['keys'])>min(len(B),capacity) or not support or sorted(set(support))!=support or not all(0<=i<len(rows) for i in support): raise rc.CheckpointError('index shape')
                for j,k in enumerate(ix['keys']):
                    k=unpack(k)
                    if k!=tuple(vs[B[j]][i] for i in support): raise rc.CheckpointError('index key mismatch')
                    buckets[k].append(j)
            restored=(len(vs),len(ix['keys']) if ix else 0,sum(map(len,fits)))
            start=sum(d['counts'].values())
            def tick(kind):
                if sum(d['counts'].values())-start>=budget: return False
                d['counts'][kind]+=1; return True
            def accept(e,p,v):
                t=positions.get(v)
                if t is not None and p not in seen:
                    seen.add(p); fits[t].append(e)
            def finish():
                d.update(q=d['q']+1,pos=0,phase='setup',hits=[])
            while len(vs)<len(flat):
                if not tick('vectors'): break
                e,p=flat[len(vs)]; v=tuple(evaluate(e,r) for r in rows)
                vs.append(v); d['v'].append(pack(v)); accept(e,p,v)
            while len(vs)==len(flat) and d['q']<len(queries):
                p,op,a=queries[d['q']]; B=parts[p][1]; av=vs[a]
                support=list(range(len(rows))) if op!='mul' else [i for i,x in enumerate(av) if x]
                group=[p,support]
                phase=d['phase']
                if phase=='setup':
                    if not tick('setup'): break
                    chosen=stored['schedule'][d['q']] if stored is not None else mode
                    if d['last_mode'] is not None and d['last_mode']!=chosen: d['switches']+=1
                    d['last_mode']=chosen
                    if chosen=='index' and op=='mul' and not any(key_for(op,av,t,support) is not None for t in targets):
                        finish(); continue
                    if chosen=='scan' or not support or len(B)>capacity:
                        d['phase']='scan'
                    else:
                        if ix is None or ix['group']!=group:
                            ix=dict(group=group,keys=[]); d['index']=ix; buckets=defaultdict(list)
                        d['phase']='build' if len(ix['keys'])<len(B) else 'probe'
                    continue
                if phase=='build':
                    if ix is None or ix['group']!=group: raise rc.CheckpointError('active index mismatch')
                    if not tick('insertions'): break
                    j=len(ix['keys']); k=tuple(vs[B[j]][i] for i in support)
                    ix['keys'].append(pack(k)); buckets[k].append(j)
                    if len(ix['keys'])==len(B): d['phase']='probe'
                    continue
                if phase=='probe':
                    if ix is None or ix['group']!=group or len(ix['keys'])!=len(B): raise rc.CheckpointError('incomplete index')
                    if not tick('probes'): break
                    keys=[key_for(op,av,t,support) for t in targets]
                    d['hits']=sorted({j for k in keys if k is not None for j in buckets.get(k,())})
                    d['phase']='hits'; continue
                candidates=range(len(B)) if phase=='scan' else d['hits']
                if d['pos']==len(candidates): finish(); continue
                if not 0<=d['pos']<len(candidates): raise rc.CheckpointError('candidate cursor')
                if not tick('candidates'): break
                b=B[candidates[d['pos']]]; ae,ap=flat[a]; be,bp=flat[b]; bv=vs[b]
                if op=='rsub': e,poly,v=('sub',be,ae),combine(bp,ap,'sub'),vector(bv,av,'sub')
                else: e,poly,v=(op,ae,be),combine(ap,bp,op),vector(av,bv,op)
                if phase=='hits' and v not in positions: raise rc.CheckpointError('false index hit')
                accept(e,poly,v); d['pos']+=1
            complete=len(vs)==len(flat) and d['q']==len(queries)
            if complete and stored is not None and sum(d['counts'].values())!=stored['execution_cost']:
                raise rc.CheckpointError('planned execution cost mismatch')
            d['fits']=fits
            body=rc.encoded(d)
            if len(body)>MAX_BYTES: raise rc.CheckpointError('continuation size limit')
            db.execute('INSERT OR REPLACE INTO continuation VALUES (1,?,?)',(body,hashlib.sha256(body).hexdigest()))
            cumulative=sum(d['counts'].values())
            return dict(complete=complete,status='COMPLETE' if complete else 'LIMIT',attempts=cumulative-start,cumulative=cumulative,counts=dict(d['counts']),query=d['q'],queries=len(queries),phase=d['phase'],switches=d['switches'],index_entries=len(ix['keys']) if ix else 0,restored=restored,checkpoint_bytes=len(body),total_attempts=cumulative+(stored['planning_attempts'] if stored is not None else 0),planning_attempts=stored['planning_attempts'] if stored is not None else 0,planned_execution_cost=stored['execution_cost'] if stored is not None else None,fits=tuple(tuple(f) for f in fits) if complete else ())
    finally:
        db.close()
