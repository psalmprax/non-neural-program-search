"""Fixed endpoint audit, subsequent monitor, and separate physical timeout control."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from scientia_x import empirical_cost as ec, deadline_monitor as dm
from scientia_x import physical_profiles as pp, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))
CONFIG=dict(budget=10000,cpu=5,wall_ms=10000)
SPLITS=(2,2,6,4)
DEADLINE=500000


def benchmark():
    with TemporaryDirectory() as d:
        root=Path(d); cat=root/'catalog.db'
        assert rc.advance(cat,2,5,budget=200000)['complete']
        ref=run_arm('shared_scan',ROWS,TARGETS,7,200000)
        assert ref['complete']; sig=signature(ref,ROWS,TARGETS)
        store=pp.Profiles(root/'regular.db',cpu_budget_us=150000000,wall_budget_us=300000000,max_trials=28)
        scope=pp.context(cat,ROWS,TARGETS,7,**CONFIG)[0]
        count=0
        for phase,n in enumerate(SPLITS):
            for _ in range(n):
                for arm in dm.ec.ARMS[count%2:]+dm.ec.ARMS[:count%2]:
                    r=store.trial(cat,ROWS,TARGETS,7,mode=arm,**CONFIG)
                    assert r['scope']==scope and 'observation' in r
                    if r['complete']: assert signature(r,ROWS,TARGETS)==sig
                    else: assert not r['fits']
                count+=1
            if phase==1:
                model=ec.fit_store(store,scope,train_end=4,calibration_end=8,deadlines_us=(DEADLINE,))
                model=json.loads(json.dumps(model))
            if phase==2:
                with store.transaction() as db: raw,_=store.read(db)
                frozen=dm.freeze(model,raw,baseline_end=20,deadline_us=DEADLINE)
                # Freeze both digests before subsequent monitor launches.
                (root/'frozen.json').write_text(json.dumps(dict(model=model,frozen=frozen)))
                saved=json.loads((root/'frozen.json').read_text()); model,frozen=saved['model'],saved['frozen']
        report=dm.monitor_store(model,frozen,store)
        with store.transaction() as db: raw,account=store.read(db)
        # A distinct scope intentionally too short for normal Python worker startup.
        # Timeout or observed overrun is an unsuccessful endpoint, not a measured
        # successful runtime. An overrun is allowed to quarantine this separate store.
        censored=pp.Profiles(root/'timeout.db',cpu_budget_us=5000000,wall_budget_us=1000,max_trials=1)
        short=dict(CONFIG,wall_ms=1)
        z=censored.trial(cat,ROWS,TARGETS,7,mode='ordinary',**short)
        assert z['scope']!=scope and not z['complete'] and not z['fits']
        assert z['status'] in ('WORKER_TERMINATED','ENVELOPE_OVERRUN','WATCHDOG_LIMIT')
        assert z['profile_account']['cpu_accounted_us']==5000000 and z['profile_account']['wall_accounted_us']==1000
        with censored.transaction() as db: short_records,short_account=censored.read(db)
        return dict(protocol='015C3B2B1-deadline-monitor-development',splits=SPLITS,deadline_us=DEADLINE,
                    model=model,frozen=frozen,monitor=report,records=raw,account=account,
                    reference_signature=sig,timeout=dict(records=short_records,account=short_account,
                    status=z['status'],endpoint=dm.endpoint(z['status'],None,DEADLINE)))


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
