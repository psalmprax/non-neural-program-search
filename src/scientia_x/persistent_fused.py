"""Resumable grouped complete search with compact projection reuse.

Trusted local SQLite snapshots; abstract work, not physical resource bounds.
"""
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sqlite3
from . import resumable_catalog as rc
from .cost_profiles import workload
from .continuation import key_for, checkpoint_identity
from .deep_residual import combine, evaluate, normal, vector

KINDS=('vectors','setup','groups','profiles','insertions','probes','candidates')
MAX_BYTES=32*1024**2
SUMMARY_LIMIT=512


def pack(v): return [[Fraction(x).numerator,Fraction(x).denominator] for x in v]
def unpack(v): return tuple(a if b==1 else Fraction(a,b) for a,b in v)


def policy(hits,n):
    """Reference cost oracle GIVEN hit counts, excluding profiling.

    Not the online selection policy: it assumes counts are already known.

    Zero-hit queries skip; universal/near-universal queries scan. Building
    once is profitable only if total strict probe savings exceeds n.
    """
    if type(n) is not int or n<1 or any(type(h) is not int or not 0<=h<=n for h in hits):
        raise ValueError('hit counts')
    gain=sum(max(0,n-1-h) for h in hits if h)
    build=gain>n
    modes=tuple('skip' if not h else 'index' if build and 1+h<n else 'scan' for h in hits)
    return build,modes


def advance(path,session,rows,targets,size,*,budget,lifetime,capacity=4096,guarded=True):
    rows,targets,task=workload(rows,targets,size)
    if session.n!=len(rows[0]) or session.ceiling!=size-2: raise rc.CheckpointError('session grammar mismatch')
    if (type(budget) is not int or not 1<=budget<=200000 or type(lifetime) is not int or not 1<=lifetime<=2000000
        or type(capacity) is not int or not 0<=capacity<=4096 or type(guarded) is not bool):
        raise ValueError('persistent fused configuration')
    identity=hashlib.sha256(rc.encoded((checkpoint_identity(session,task,capacity),
              hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),lifetime,guarded))).hexdigest()
    raw=session._raw; flat=[x for L in raw.values() for x in L]; layers={}; offset=0
    for s,L in raw.items():
        layers[s]=list(range(offset,offset+len(L))); offset+=len(L)
    parts=rc.parts(layers,size); positions={t:i for i,t in enumerate(targets)}
    db=sqlite3.connect(path,timeout=10)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS fused (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL, digest TEXT NOT NULL)'); db.commit()
        with db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT length(body),digest FROM fused WHERE id=1').fetchone()
            if row:
                if not 0<row[0]<=MAX_BYTES: raise rc.CheckpointError('snapshot size')
                body=db.execute('SELECT body FROM fused WHERE id=1').fetchone()[0]
                if hashlib.sha256(body).hexdigest()!=row[1]: raise rc.CheckpointError('snapshot checksum')
                try: d=json.loads(body)
                except ValueError as e: raise rc.CheckpointError('snapshot JSON') from e
                if d.get('identity')!=identity: raise rc.CheckpointError('snapshot identity')
            else:
                d=dict(identity=identity,v=[],fits=[[] for _ in targets],part=0,setup=0,groups=[],g=0,q=0,pos=0,
                    phase='vectors',base=[],profile=[],mode=None,keys=[],hits=[],counts=dict.fromkeys(KINDS,0),
                    peak=0,peak_projection=0,builds=0,profiled=0,avoided=0,impossible=0,zero_hits=0,universal_hits=0,classic_dominated=0,group_hits=0)
            vs=[unpack(v) for v in d['v']]
            if (len(vs)>len(flat) or any(len(v)!=len(rows) for v in vs) or set(d['counts'])!=set(KINDS)
                or any(type(x) is not int or x<0 for x in d['counts'].values()) or d['counts']['vectors']!=len(vs)
                or not 0<=d['part']<=len(parts) or d['phase'] not in ('vectors','setup','group','profile','build','query','hits','scan','done')):
                raise rc.CheckpointError('snapshot accounting')
            start=sum(d['counts'].values())
            if start>lifetime: raise rc.CheckpointError('lifetime accounting')
            remaining=min(budget,lifetime-start); spent=0
            restored=(len(vs),len(d['keys'])+len(d['base']),sum(map(len,d['fits'])))
            fits=[[] for _ in targets]; seen=set()
            if len(d['fits'])!=len(targets): raise rc.CheckpointError('fit shape')
            for i,fs in enumerate(d['fits']):
                for e in fs:
                    e,nodes=rc.thaw(e,session.n); p=normal(e,session.n)
                    if nodes>size or p in seen or tuple(evaluate(e,r) for r in rows)!=targets[i]: raise rc.CheckpointError('fit mismatch')
                    fits[i].append(e); seen.add(p)
            def tick(k):
                nonlocal spent
                if spent==remaining: return False
                spent+=1; d['counts'][k]+=1; return True
            def accept(e,p,v):
                t=positions.get(v)
                if t is not None and p not in seen: seen.add(p); fits[t].append(e)
            def finish_query(): d.update(q=d['q']+1,pos=0,hits=[],phase='query')
            def finish_group(): d.update(g=d['g']+1,q=0,pos=0,profile=[],mode=None,keys=[],hits=[],phase='group',group_hits=0)
            def finish_part(): d.update(part=d['part']+1,setup=0,groups=[],g=0,phase='setup',base=[])
            buckets=defaultdict(list)
            if d['keys'] and d['base']: raise rc.CheckpointError('overlapping indexes')
            if d['keys']:
                if d['part']>=len(parts) or d['g']>=len(d['groups']): raise rc.CheckpointError('index group')
                support=d['groups'][d['g']][0]; B=parts[d['part']][1]
                if len(d['keys'])>min(len(B),capacity): raise rc.CheckpointError('index capacity')
                for j,k in enumerate(d['keys']):
                    k=unpack(k)
                    if k!=tuple(vs[B[j]][i] for i in support): raise rc.CheckpointError('index key mismatch')
                    buckets[k].append(j)
            def base_map():
                out=defaultdict(list)
                for j,k in enumerate(d['base']): out[unpack(k)].append(j)
                return out
            base=base_map(); base_keys=tuple(base); base_lists=tuple(base.values())
            if d['base']:
                if d['part']>=len(parts): raise rc.CheckpointError('base partition')
                B=parts[d['part']][1]
                if len(d['base'])!=len(B) or len(B)>capacity or not 0<len(base)<=SUMMARY_LIMIT or len(base)>=len(B):
                    raise rc.CheckpointError('compact base shape')
                if any(unpack(k)!=vs[b] for k,b in zip(d['base'],B)):
                    raise rc.CheckpointError('compact base mismatch')
            compact=defaultdict(list)
            if d['profile']:
                if not base or len(d['profile'])>len(base): raise rc.CheckpointError('compact projection shape')
                support=d['groups'][d['g']][0]
                for j,k in enumerate(d['profile']):
                    k=unpack(k)
                    if k!=tuple(base_keys[j][i] for i in support): raise rc.CheckpointError('compact projection mismatch')
                    compact[k].append(j)
            while True:
                phase=d['phase']
                if phase=='vectors':
                    if len(vs)==len(flat): d['phase']='setup'; continue
                    if not tick('vectors'): break
                    e,p=flat[len(vs)]; v=tuple(evaluate(e,r) for r in rows)
                    vs.append(v); d['v'].append(pack(v)); accept(e,p,v); continue
                if d['part']==len(parts): d['phase']='done'; break
                A,B=parts[d['part']]; n=len(B)
                if phase=='setup':
                    if d['setup']==4*len(A): d['phase']='group'; continue
                    if not tick('setup'): break
                    op_i,a_i=divmod(d['setup'],len(A)); op=rc.OPS[op_i]; a=A[a_i]; av=vs[a]
                    support=list(range(len(rows))) if op!='mul' else [i for i,x in enumerate(av) if x]
                    keys=tuple(dict.fromkeys(k for t in targets if (k:=key_for(op,av,t,support)) is not None))
                    if not keys: d['impossible']+=1
                    else:
                        group=next((g for g in d['groups'] if g[0]==support),None)
                        if group is None: group=[support,[]]; d['groups'].append(group)
                        group[1].append([op,a,[pack(k) for k in keys]])
                    d['setup']+=1; continue
                if d['g']==len(d['groups']): finish_part(); base=defaultdict(list); base_keys=base_lists=(); continue
                support,qs=d['groups'][d['g']]; q=len(qs)
                if phase=='group':
                    if not tick('groups'): break
                    eligible=bool(support) and n<=capacity and n+q<n*q
                    if eligible and guarded and base and len(base)<n:
                        # A full-vector bucket is a disjoint ordinal class.
                        # Project each class once; no new per-partner index.
                        d['profiled']+=1; d['avoided']+=1; d['mode']='compact'; d['phase']='profile'; compact=defaultdict(list)
                    else:
                        d['mode']='index' if eligible else 'scan'
                        if eligible: d['builds']+=1
                        d['phase']='build' if eligible else 'query'; buckets=defaultdict(list)
                    continue
                if phase=='profile':
                    if len(d['profile'])==len(base): d['phase']='query'; continue
                    if not tick('profiles'): break
                    j=len(d['profile']); k=tuple(base_keys[j][i] for i in support)
                    compact[k].append(j); d['profile'].append(pack(k)); d['peak_projection']=max(d['peak_projection'],j+1); continue
                if phase=='build':
                    if len(d['keys'])==n: d['phase']='query'; continue
                    if not tick('insertions'): break
                    j=len(d['keys']); k=tuple(vs[B[j]][i] for i in support)
                    d['keys'].append(pack(k)); buckets[k].append(j); d['peak']=max(d['peak'],j+1); continue
                if d['q']==q:
                    if d['mode']=='index' and guarded and support==list(range(len(rows))) and 0<len(buckets)<=SUMMARY_LIMIT and len(buckets)<n:
                        d['base']=d['keys']; base=buckets; base_keys=tuple(base); base_lists=tuple(base.values())
                    if d['mode']=='compact' and n+q+d['group_hits']>=n*q: d['classic_dominated']+=1
                    finish_group(); buckets=defaultdict(list); compact=defaultdict(list); continue
                op,a,keys=qs[d['q']]; mode=d['mode']
                if phase=='query':
                    if mode=='scan': d['phase']='scan'; continue
                    if not tick('probes'): break
                    if mode=='compact':
                        classes=[j for k in keys for j in compact.get(unpack(k),())]
                        lists=[base_lists[j] for j in classes]
                    else:
                        if len(d['keys'])!=n: raise rc.CheckpointError('incomplete group index')
                        lists=[buckets.get(unpack(k),()) for k in keys]
                    h=sum(map(len,lists)); d['group_hits']+=h
                    if not h: d['zero_hits']+=1; finish_query(); continue
                    if h==n:
                        d['universal_hits']+=1; d['phase']='scan'; continue
                    hits=sorted(j for L in lists for j in L)
                    d['hits']=hits; d['phase']='hits'; continue
                partners=range(n) if phase=='scan' else d['hits']
                if d['pos']==len(partners): finish_query(); continue
                if not 0<=d['pos']<len(partners): raise rc.CheckpointError('candidate cursor')
                if not tick('candidates'): break
                b=B[partners[d['pos']]]; ae,ap=flat[a]; be,bp=flat[b]; av,bv=vs[a],vs[b]
                if op=='rsub': e,p,v=('sub',be,ae),combine(bp,ap,'sub'),vector(bv,av,'sub')
                else: e,p,v=(op,ae,be),combine(ap,bp,op),vector(av,bv,op)
                if mode!='scan' and v not in positions: raise rc.CheckpointError('false index hit')
                accept(e,p,v); d['pos']+=1
            complete=d['phase']=='done'; total=start+spent
            d['fits']=fits; body=rc.encoded(d)
            if len(body)>MAX_BYTES: raise rc.CheckpointError('snapshot size limit')
            db.execute('INSERT OR REPLACE INTO fused VALUES (1,?,?)',(body,hashlib.sha256(body).hexdigest()))
            return dict(status='COMPLETE' if complete else 'LIFETIME_LIMIT' if total==lifetime else 'LIMIT',
                complete=complete,attempts=spent,cumulative=total,counts=dict(d['counts']),phase=d['phase'],
                peak_index_entries=d['peak'],peak_projection_refs=d['peak_projection'],index_builds=d['builds'],profiled_groups=d['profiled'],avoided_indexes=d['avoided'],
                zero_hit_queries=d['zero_hits'],universal_hit_queries=d['universal_hits'],classic_dominated_groups=d['classic_dominated'],
                restored=restored,checkpoint_bytes=len(body),fits=tuple(tuple(f) for f in fits) if complete else ())
    finally: db.close()
