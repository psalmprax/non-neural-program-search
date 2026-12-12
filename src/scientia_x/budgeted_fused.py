"""Conservative durable work reservations for the prepared fused portfolio.

Only use this API for a managed checkpoint. Reservations are committed before
search; unacknowledged calls retain their entire allowance. This is a bound
on abstract charged actions, not CPU, wall time, I/O or all process memory.
"""
import hashlib
import json
from pathlib import Path
import sqlite3
from . import persistent_fused as pf, resumable_catalog as rc
from .continuation import checkpoint_identity
from .cost_profiles import workload
from .deep_residual import evaluate, normal


def bounds(session, size):
    """Inclusive structural bounds for complete prepared grouped execution."""
    if session.ceiling != size-2:
        raise rc.CheckpointError('session grammar mismatch')
    parts = rc.parts(session._raw, size)
    v = sum(map(len, session._raw.values()))
    setup = sum(4*len(a) for a,b in parts)
    combinations = sum(4*len(a)*len(b) for a,b in parts)
    return v+setup+len(parts), v+setup+sum(1+len(a) for a,b in parts)+2*combinations


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _totals(db):
    charged, settled, outstanding = db.execute('''SELECT
        COALESCE(SUM(COALESCE(actual, reserved)),0),
        COALESCE(SUM(actual),0),
        COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END),0)
        FROM reservations''').fetchone()
    return dict(accounted=charged, acknowledged=settled, unacknowledged=outstanding)


def _snapshot(db, identity, rows, targets, size, accounted):
    """Read a terminal snapshot only; no search or new charged actions."""
    exists=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fused'").fetchone()
    if not exists: return None
    row=db.execute('SELECT length(body),digest FROM fused WHERE id=1').fetchone()
    if row is None: return None
    if not 0<row[0]<=pf.MAX_BYTES: raise rc.CheckpointError('managed snapshot size')
    body=db.execute('SELECT body FROM fused WHERE id=1').fetchone()[0]
    if hashlib.sha256(body).hexdigest()!=row[1]: raise rc.CheckpointError('managed snapshot checksum')
    try: d=json.loads(body)
    except ValueError as e: raise rc.CheckpointError('managed snapshot JSON') from e
    if d.get('identity')!=identity: raise rc.CheckpointError('managed snapshot identity')
    counts=d['counts']
    if set(counts)!=set(pf.KINDS) or any(type(c) is not int or c<0 for c in counts.values()):
        raise rc.CheckpointError('managed snapshot counts')
    cumulative=sum(counts.values())
    if cumulative>accounted: raise rc.CheckpointError('unreserved checkpoint work')
    if d['phase']!='done': return dict(complete=False,cumulative=cumulative,fits=())
    if len(d['fits'])!=len(targets): raise rc.CheckpointError('managed fit shape')
    seen=set(); fits=[]
    for t,fs in zip(targets,d['fits']):
        group=[]
        for e in fs:
            expr,nodes=rc.thaw(e,len(rows[0])); p=normal(expr,len(rows[0]))
            if nodes>size or p in seen or tuple(evaluate(expr,r) for r in rows)!=t:
                raise rc.CheckpointError('managed fit mismatch')
            seen.add(p); group.append(expr)
        fits.append(tuple(group))
    return dict(complete=True,cumulative=cumulative,counts=counts,fits=tuple(fits))


def advance(path,session,rows,targets,size,*,budget,lifetime,capacity=4096,mode='auto'):
    """Run one reserved chunk; keep full allowance on crash or unknown outcome.

    Auto selects compact on its static weak-dominance proof, not a physical
    cost model. Catalog construction, restore and validation are outside this
    prepared-search action model. Never call persistent_fused.advance directly
    on a managed database; this is a trusted local API, not an access boundary.
    """
    rows,targets,task=workload(rows,targets,size)
    if session.n!=len(rows[0]) or session.ceiling!=size-2: raise rc.CheckpointError('session grammar mismatch')
    if (type(budget) is not int or not 1<=budget<=200000 or type(lifetime) is not int or not 1<=lifetime<=2000000
        or type(capacity) is not int or not 0<=capacity<=4096 or mode not in ('auto','ordinary','compact')):
        raise ValueError('managed configuration')
    guarded=mode!='ordinary'
    selection='CERTIFIED_STATIC_WEAK_DOMINANCE' if mode=='auto' else 'EXPLICIT_MODE'
    lower,upper=bounds(session,size)
    fused_identity=hashlib.sha256(rc.encoded((checkpoint_identity(session,task,capacity),_hash(pf.__file__),lifetime,guarded))).hexdigest()
    identity=hashlib.sha256(rc.encoded((fused_identity,_hash(__file__),mode))).hexdigest()
    db=sqlite3.connect(path,timeout=10)
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS managed (id INTEGER PRIMARY KEY CHECK(id=1), identity TEXT NOT NULL, lifetime INTEGER NOT NULL)')
            db.execute('''CREATE TABLE IF NOT EXISTS reservations (id INTEGER PRIMARY KEY,
                reserved INTEGER NOT NULL CHECK(reserved>0), actual INTEGER CHECK(actual>=0 AND actual<=reserved),
                complete INTEGER CHECK(complete IN (0,1)))''')
            meta=db.execute('SELECT identity,lifetime FROM managed WHERE id=1').fetchone()
            if meta is None:
                existing=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fused'").fetchone()
                if existing and db.execute('SELECT 1 FROM fused LIMIT 1').fetchone():
                    raise rc.CheckpointError('cannot adopt unmanaged work')
                if db.execute('SELECT 1 FROM reservations LIMIT 1').fetchone():
                    raise rc.CheckpointError('orphan reservation ledger')
                db.execute('INSERT INTO managed VALUES (1,?,?)',(identity,lifetime))
            elif meta!=(identity,lifetime): raise rc.CheckpointError('managed identity')
            account=_totals(db)
            if not 0<=account['acknowledged']<=account['accounted']<=lifetime:
                raise rc.CheckpointError('reservation accounting')
            allowance=min(budget,lifetime-account['accounted'])
            # Completed receipt or no remaining allowance: a read-only recovery
            # can also recover a complete commit whose worker never acknowledged.
            if not allowance or db.execute('SELECT 1 FROM reservations WHERE complete=1 LIMIT 1').fetchone():
                snap=_snapshot(db,fused_identity,rows,targets,size,account['accounted'])
                if snap and snap['complete']:
                    return dict(status='COMPLETE',attempts=0,selection=selection,bounds=(lower,upper),**snap,**account)
                if db.execute('SELECT 1 FROM reservations WHERE complete=1 LIMIT 1').fetchone():
                    raise rc.CheckpointError('missing completed checkpoint')
                return dict(status='RESERVATION_LIMIT',complete=False,attempts=0,fits=(),
                            cumulative=snap['cumulative'] if snap else 0,selection=selection,bounds=(lower,upper),**account)
            if lifetime<lower:
                return dict(status='STRUCTURAL_INFEASIBLE',complete=False,attempts=0,fits=(),
                            cumulative=0,selection=selection,bounds=(lower,upper),**account)
            rid=db.execute('INSERT INTO reservations(reserved) VALUES (?)',(allowance,)).lastrowid
        # Reservation is durable before execution. No automatic refund after
        # exception, kill or lost acknowledgement, even if a chunk rolled back.
        r=pf.advance(path,session,rows,targets,size,budget=allowance,lifetime=lifetime,
                     capacity=capacity,guarded=guarded)
        if (type(r['attempts']) is not int or not 0<=r['attempts']<=allowance or
            type(r['complete']) is not bool or not 0<=r['cumulative']<=lifetime or
            (r['complete'] and not lower<=r['cumulative']<=upper)):
            raise rc.CheckpointError('invalid managed execution receipt')
        with db:
            db.execute('BEGIN IMMEDIATE')
            changed=db.execute('UPDATE reservations SET actual=?,complete=? WHERE id=? AND actual IS NULL',
                               (r['attempts'],int(r['complete']),rid)).rowcount
            if changed!=1: raise rc.CheckpointError('reservation settlement')
            account=_totals(db)
            if not r['cumulative']<=account['accounted']<=lifetime:
                raise rc.CheckpointError('unreserved work')
        status=r['status'] if r['complete'] or account['accounted']<lifetime else 'RESERVATION_LIMIT'
        return dict(r,status=status,selection=selection,bounds=(lower,upper),**account)
    finally: db.close()
