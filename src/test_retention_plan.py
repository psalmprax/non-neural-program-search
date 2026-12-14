"""Independent exhaustive retention oracle and persistent execution checks."""
from itertools import product
import random

import pytest

from scientia_x import continuation as c, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm
from scientia_x.retention_plan import optimal_schedule, compile_schedule, PlanLimit


def exhaustive(queries, capacity):
    results=[]
    for choices in product(('scan','index'),repeat=len(queries)):
        retained=None; cost=0
        for (group,n,scan,hits),mode in zip(queries,choices):
            cost+=1
            if hits is None:
                if mode!='index': break
            elif mode=='scan':
                cost+=scan
            elif group is None or n>capacity:
                break
            else:
                cost+=1+hits+(n if retained!=group else 0)
                retained=group
        else:
            results.append((cost,choices))
    return min(results)


def test_exact_ordered_retention():
    rng=random.Random(1212)
    for _ in range(500):
        sizes={g:rng.randint(1,8) for g in range(3)}
        qs=[]
        for i in range(rng.randint(1,8)):
            g=rng.choice((0,1,2,None)); n=sizes[g] if g is not None else rng.randint(1,8)
            qs.append((g,n,n,rng.choice((None,*range(n+1)))))
        cap=rng.randint(0,8)
        assert optimal_schedule(qs,capacity=cap,charge=lambda:True)==exhaustive(qs,cap)
    # Keeping an index across a scan avoids a second build.
    qs=[('a',10,10,0),(None,5,5,0),('a',10,10,0)]
    assert optimal_schedule(qs,capacity=10,charge=lambda:True)==(20,('index','scan','index'))
    with pytest.raises(PlanLimit):
        optimal_schedule(qs,capacity=10,charge=lambda:False)


@pytest.mark.parametrize('capacity',[0,4096])
@pytest.mark.parametrize('rows',[tuple(product(range(-2,3),repeat=2)),((0,0),(1,0),(0,1))])
def test_planned_continuation(tmp_path,capacity,rows):
    cat=tmp_path/'catalog.db'
    rc.advance(cat,2,5,budget=200000)
    s=rc.CatalogSession(cat,2,5)
    targets=tuple(dict.fromkeys((tuple(x+y for x,y in rows),tuple(x*y for x,y in rows))))
    plan=compile_schedule(s,rows,targets,7,capacity=capacity)
    assert plan['status']=='OPTIMAL_ORDERED_ONE_INDEX_MODEL'
    path=tmp_path/'resume.db'
    a=c.advance(path,s,rows,targets,7,budget=113,mode='planned',capacity=capacity,plan=plan)
    assert not a['complete'] and not a['fits']
    assert a['planned_execution_cost']==plan['execution_cost']
    with pytest.raises(rc.CheckpointError):
        c.advance(path,s,rows,targets,7,budget=1,mode='scan',capacity=capacity)
    changed=dict(plan,execution_cost=plan['execution_cost']+1)
    with pytest.raises(rc.CheckpointError):
        c.advance(path,s,rows,targets,7,budget=1,mode='planned',capacity=capacity,plan=changed)
    b=c.advance(path,s,rows,targets,7,budget=200000,mode='planned',capacity=capacity)
    assert b['complete'] and a['attempts']+b['attempts']==b['cumulative']==plan['execution_cost']
    assert b['planning_attempts']==plan['planning_attempts']
    ref=run_arm('shared_scan',rows,targets,7,200000)
    assert ref['complete'] and signature(b,rows,targets)==signature(ref,rows,targets)
    for mode in ('scan','index'):
        other=c.advance(tmp_path/f'{mode}.db',s,rows,targets,7,budget=200000,mode=mode,capacity=capacity)
        assert other['complete'] and signature(other,rows,targets)==signature(ref,rows,targets)
        assert plan['execution_cost']<=other['cumulative']
    assert c.advance(path,s,rows,targets,7,budget=1,mode='planned',capacity=capacity)['attempts']==0


def test_plan_limit_binding_and_reconciliation(tmp_path):
    cat=tmp_path/'catalog.db'
    rc.advance(cat,1,5,budget=200000)
    s=rc.CatalogSession(cat,1,5)
    rows=((0,),(1,),(2,)); targets=((0,1,4),)
    limited=compile_schedule(s,rows,targets,7,planning_cap=1)
    assert limited['status']=='PLANNING_LIMIT' and limited['planning_attempts']==1 and not limited['schedule']
    with pytest.raises(rc.CheckpointError):
        c.advance(tmp_path/'limited.db',s,rows,targets,7,budget=100,mode='planned',plan=limited)
    plan=compile_schedule(s,rows,targets,7)
    with pytest.raises(rc.CheckpointError):
        c.advance(tmp_path/'wrong.db',s,rows,((0,1,2),),7,budget=100,mode='planned',plan=plan)
    with pytest.raises(rc.CheckpointError):
        c.advance(tmp_path/'bad.db',s,rows,targets,7,budget=200000,mode='planned',
                  plan=dict(plan,execution_cost=plan['execution_cost']+1))
    with pytest.raises(rc.CheckpointError):
        c.advance(tmp_path/'missing.db',s,rows,targets,7,budget=100,mode='planned')


def slow_dp(queries,capacity):
    states={None:(0,())}
    for group,n,scan,hits in queries:
        nxt={}
        def offer(k,v): nxt[k]=min(nxt.get(k,v),v)
        for g,(cost,path) in states.items():
            if hits is None:
                offer(g,(cost+1,path+('index',)))
                continue
            offer(g,(cost+1+scan,path+('scan',)))
            if group is not None and n<=capacity:
                offer(group,(cost+2+hits+(n if g!=group else 0),path+('index',)))
        states=nxt
    return min(states.values())


def test_linear_transition_bound():
    rng=random.Random(1213)
    for _ in range(200):
        sizes={g:rng.randint(1,20) for g in range(12)}
        qs=[]
        for i in range(64):
            g=rng.choice((*sizes,None)); n=sizes[g] if g is not None else rng.randint(1,20)
            qs.append((g,n,n,rng.choice((None,*range(n+1)))))
        cap=rng.randint(0,20); charges=0
        def charge():
            nonlocal charges
            charges+=1; return True
        assert optimal_schedule(qs,capacity=cap,charge=charge)==slow_dp(qs,cap)
        assert charges<=3*len(qs)


def test_source_bound_plan_and_checkpoint_reject_legacy_identities(tmp_path):
    import hashlib
    import json
    from pathlib import Path
    import sqlite3
    from scientia_x import retention_plan as rp
    from scientia_x._retention_identity import planner_id
    from scientia_x.cost_profiles import workload

    assert rp.planner_id is planner_id
    cat = tmp_path / 'catalog.db'
    rc.advance(cat, 1, 5, budget=200000)
    session = rc.CatalogSession(cat, 1, 5)
    rows = ((0,), (1,), (2,))
    targets = ((0, 1, 4),)
    plan = compile_schedule(session, rows, targets, 7)
    assert plan['status'] == 'OPTIMAL_ORDERED_ONE_INDEX_MODEL'
    old_planner = hashlib.sha256(Path(rp.__file__).read_bytes()).hexdigest()
    assert plan['planner_id'] == planner_id() != old_planner
    with pytest.raises(rc.CheckpointError, match='invalid plan'):
        c.advance(tmp_path / 'old-plan.db', session, rows, targets, 7,
                  budget=1, mode='planned', plan=dict(plan, planner_id=old_planner))

    path = tmp_path / 'resume.db'
    c.advance(path, session, rows, targets, 7, budget=1, mode='planned', plan=plan)
    with sqlite3.connect(path) as db:
        body = db.execute('SELECT body FROM continuation WHERE id=1').fetchone()[0]
    record = json.loads(body)

    def write(value):
        raw = rc.encoded(value)
        with sqlite3.connect(path) as db:
            db.execute('UPDATE continuation SET body=?,digest=? WHERE id=1',
                       (raw, hashlib.sha256(raw).hexdigest()))

    write(dict(record, plan=dict(record['plan'], planner_id=old_planner)))
    with pytest.raises(rc.CheckpointError, match='invalid plan'):
        c.advance(path, session, rows, targets, 7, budget=1, mode='planned')
    _, _, task = workload(rows, targets, 7)
    old_identity = hashlib.sha256(rc.encoded((task, 4096, rc.fingerprint(),
        hashlib.sha256(Path(c.__file__).read_bytes()).hexdigest(),
        [e for layer in session._raw.values() for e, _ in layer]))).hexdigest()
    assert record['identity'] != old_identity
    write(dict(record, identity=old_identity))
    with pytest.raises(rc.CheckpointError, match='continuation identity'):
        c.advance(path, session, rows, targets, 7, budget=1, mode='planned')

    write(record)
    result = c.advance(path, session, rows, targets, 7, budget=200000, mode='planned')
    assert result['complete'] and result['cumulative'] == plan['execution_cost']
