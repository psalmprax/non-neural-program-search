"""Atomic resumable grammar catalog and shared prepared complete search.

Trusted local checkpoints only. Integrity digests are not authentication or
an independent proof of enumeration completeness. Costs are static counters.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from .deep_residual import combine, evaluate, normal, vector
from .global_batch_plan import plan_batch, execute_batch
from .multiplicative_index import ProbeLimit
from .cost_profiles import workload
from .analytical_cost import geometry, LAYER_COUNTS

MAX_BYTES = 16 * 1024**2
OPS = ('add', 'sub', 'rsub', 'mul')


class CheckpointError(RuntimeError):
    pass


def encoded(x):
    return json.dumps(x, separators=(',', ':'), sort_keys=True).encode()


def fingerprint():
    root = Path(__file__).parent
    names = ('resumable_catalog.py', 'deep_residual.py', 'global_batch_plan.py',
             'global_residual_plan.py', 'multiplicative_index.py', 'analytical_cost.py',
             'cost_profiles.py', 'meta_residual_plan.py')
    return hashlib.sha256(encoded((sys.version, [(n, hashlib.sha256((root/n).read_bytes()).hexdigest()) for n in names]))).hexdigest()


def parts(layers, size):
    return [(layers[l], layers[size-1-l]) for l in range(1,size,2) if l<=size-1-l]


def leaves(n):
    return [('var',i) for i in range(n)] + [('const',c) for c in (-1,0,1)]


def thaw(e, n, depth=0):
    if depth>5 or not isinstance(e,list) or not e:
        raise CheckpointError('invalid AST')
    if len(e)==2 and type(e[1]) is int and ((e[0]=='var' and 0<=e[1]<n) or (e[0]=='const' and e[1] in (-1,0,1))):
        return tuple(e),1
    if len(e)==3 and e[0] in ('add','sub','mul'):
        a,na=thaw(e[1],n,depth+1); b,nb=thaw(e[2],n,depth+1)
        return (e[0],a,b),1+na+nb
    raise CheckpointError('invalid AST')


def candidate(layers, n, size, offset):
    if size==1:
        e=leaves(n)[offset]
        return e,normal(e,n)
    for A,B in parts(layers,size):
        block=len(A)*len(B)
        if offset>=4*block:
            offset-=4*block; continue
        op,offset=divmod(offset,block)
        i,j=divmod(offset,len(B))
        a,ap=A[i]; b,bp=B[j]
        if OPS[op]=='rsub':
            return ('sub',b,a),combine(bp,ap,'sub')
        return (OPS[op],a,b),combine(ap,bp,OPS[op])
    raise CheckpointError('invalid cursor')


def total_layer(layers,n,size):
    return len(leaves(n)) if size==1 else sum(4*len(a)*len(b) for a,b in parts(layers,size))


def config(n, ceiling):
    if type(n) is not int or n not in (1,2) or type(ceiling) is not int or ceiling not in (1,3,5,7,9,11):
        raise ValueError('catalog grammar')


@contextmanager
def database(path):
    db=sqlite3.connect(path,timeout=10)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS catalog (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL, digest TEXT NOT NULL)')
        db.commit()
        with db:
            db.execute('BEGIN IMMEDIATE')
            yield db
    finally:
        db.close()


def load(db,n,ceiling):
    engine=fingerprint()
    row=db.execute('SELECT length(body),digest FROM catalog WHERE id=1').fetchone()
    if row is None:
        return 1,0,0,{s:[] for s in range(1,ceiling+1,2)},set(),0
    length,digest=row
    if not 0<length<=MAX_BYTES:
        raise CheckpointError('checkpoint size')
    body=db.execute('SELECT body FROM catalog WHERE id=1').fetchone()[0]
    if not isinstance(body,bytes) or hashlib.sha256(body).hexdigest()!=digest:
        raise CheckpointError('checkpoint checksum')
    try:
        doc=json.loads(body)
        if doc['engine']!=engine or doc['n']!=n or doc['ceiling']!=ceiling:
            raise CheckpointError('checkpoint identity')
        size,offset,spent=doc['cursor']
        if any(type(x) is not int for x in (size,offset,spent)) or size not in range(1,ceiling+3,2) or offset<0 or spent<0:
            raise CheckpointError('checkpoint cursor')
        layers={s:[] for s in range(1,ceiling+1,2)}; seen=set(); validated=0
        if len(doc['layers'])!=len(layers):
            raise CheckpointError('checkpoint layer count')
        for (s,L),raw in zip(layers.items(),doc['layers']):
            for e in raw:
                expr,nodes=thaw(e,n); p=normal(expr,n); validated+=1
                if nodes!=s or p in seen or s>size:
                    raise CheckpointError('checkpoint canonical layer')
                seen.add(p); L.append((expr,p))
            if s<size and s<=9 and len(L)!=LAYER_COUNTS[n][(s-1)//2]:
                raise CheckpointError('completed layer count')
        expected=sum(total_layer(layers,n,s) for s in layers if s<size)+offset
        if spent!=expected or (size<=ceiling and (offset>=total_layer(layers,n,size) or len(layers[size])>offset)) or (size>ceiling and offset!=0):
            raise CheckpointError('checkpoint accounting')
        return size,offset,spent,layers,seen,validated
    except (ValueError,TypeError,KeyError,IndexError,RecursionError) as e:
        raise CheckpointError('invalid checkpoint') from e


def advance(path,n,ceiling,*,budget):
    """Resume exact ordered canonical enumeration; commit a single atomic snapshot."""
    config(n,ceiling)
    if type(budget) is not int or not 1<=budget<=200000:
        raise ValueError('catalog budget')
    with database(path) as db:
        size,offset,spent,layers,seen,validated=load(db,n,ceiling)
        start=spent
        while size<=ceiling and spent-start<budget:
            e,p=candidate(layers,n,size,offset)
            if p not in seen:
                seen.add(p); layers[size].append((e,p))
            spent+=1; offset+=1
            if offset==total_layer(layers,n,size):
                size+=2; offset=0
        doc=dict(engine=fingerprint(),n=n,ceiling=ceiling,cursor=(size,offset,spent),
                 layers=[[e for e,p in L] for L in layers.values()])
        body=encoded(doc)
        if len(body)>MAX_BYTES:
            raise CheckpointError('checkpoint size limit')
        db.execute('INSERT OR REPLACE INTO catalog VALUES (1,?,?)',(body,hashlib.sha256(body).hexdigest()))
    return dict(complete=size>ceiling,attempts=spent-start,cumulative=spent,
                restored_polynomials=validated,counts=tuple(map(len,layers.values())),checkpoint_bytes=len(body))


def read_complete(path,n,ceiling):
    config(n,ceiling)
    with database(path) as db:
        size,offset,spent,layers,seen,validated=load(db,n,ceiling)
    if size<=ceiling:
        raise CheckpointError('incomplete catalog')
    return layers,spent,validated


class CatalogSession:
    """Validated immutable snapshot for repeated queries in one process.

    Load and validate once; no checkpoint writes or implicit reloading.
    Caller must reopen to see another checkpoint generation. A session is
    bound to the engine and grammar at construction, not to target rows.
    """
    def __init__(self,path,n,ceiling):
        raw,self.build_attempts,self.restored_polynomials=read_complete(path,n,ceiling)
        self.n,self.ceiling=n,ceiling
        self._raw={s:tuple(L) for s,L in raw.items()}

    def query(self,rows,targets,size,*,budget,mode):
        return _query(self,rows,targets,size,budget=budget,mode=mode)


def query(path,rows,targets,size,*,budget,mode):
    """One-off query, including restoration; use CatalogSession for reuse."""
    rows,targets,_=workload(rows,targets,size)
    if mode not in ('catalog','scan','global'):
        raise ValueError('query mode')
    session=CatalogSession(path,len(rows[0]),size if mode=='catalog' else size-2)
    r=session.query(rows,targets,size,budget=budget,mode=mode)
    r['restored_polynomials']=session.restored_polynomials
    return r


def _query(session,rows,targets,size,*,budget,mode):
    """Each vector materialization costs one unit, separate from restoration.

    No partial fit set is returned on budget exhaustion. Query modes use
    immutable grammar layers, but target-specific plans are not checkpointed.
    """
    rows,targets,_=workload(rows,targets,size)
    if type(budget) is not int or not 1<=budget<=2000000 or mode not in ('catalog','scan','global'):
        raise ValueError('query configuration')
    ceiling=size if mode=='catalog' else size-2
    if session.n!=len(rows[0]) or session.ceiling!=ceiling:
        raise CheckpointError('session grammar mismatch')
    raw,build,validated=session._raw,session.build_attempts,0
    seen=set(); layers={}; fits=[[] for _ in targets]; positions={t:i for i,t in enumerate(targets)}
    spent=materialized=planning=execution=0; cert=None
    def tick():
        nonlocal spent
        if spent>=budget: return False
        spent+=1; return True
    def result(complete):
        return dict(complete=complete,status='COMPLETE' if complete else 'LIMIT',attempts=spent,
                    build_attempts=build,restored_polynomials=validated,materialized=materialized,
                    planning_attempts=planning,execution_attempts=execution,
                    fits=tuple(tuple(f) for f in fits) if complete else (),certificate=cert)
    def accept(e,p,v):
        if p in seen: return
        seen.add(p)
        t=positions.get(v)
        if t is not None: fits[t].append(e)
    for s,L in raw.items():
        layer=layers[s]=[]
        for e,p in L:
            if not tick(): return result(False)
            materialized+=1
            v=tuple(evaluate(e,r) for r in rows)
            accept(e,p,v)
            if mode!='catalog': layer.append((e,p,v))
    if mode=='catalog': return result(True)
    partitions=parts(layers,size)
    if mode=='global':
        try:
            qs,sel,cert=plan_batch(partitions,targets,4096,tick)
        except ProbeLimit:
            planning=spent-materialized; return result(False)
        planning=spent-materialized
        if cert['execution_cost']>budget-spent: return result(False)
        stream=execute_batch(partitions,qs,sel,tick)
    else:
        stream=((op,a,b,None) for A,B in partitions for op in OPS for a in A for b in B)
    for op,(a,ap,av),(b,bp,bv),expected in stream:
        if not tick():
            execution=spent-materialized-planning; return result(False)
        if op=='rsub': e,p,v=('sub',b,a),combine(bp,ap,'sub'),vector(bv,av,'sub')
        else: e,p,v=(op,a,b),combine(ap,bp,op),vector(av,bv,op)
        if expected is not None and positions.get(v)!=expected: raise AssertionError('indexed hit mismatch')
        accept(e,p,v)
    execution=spent-materialized-planning
    if cert is not None and execution!=cert['execution_cost']: raise AssertionError('certificate mismatch')
    return result(True)
