"""Repeated-workload development benchmark for physical profile selection.

Calibration and selected evaluation are separated in sequence. These are
public development workloads, not independent mathematical holdouts.
"""
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from scientia_x import physical_profiles as pp,resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

CASES=((7,'dense'),(7,'collision'),(9,'sparse'),(11,'sparse'))
CONFIG=dict(budget=200000,cpu=15,wall_ms=30000)
LIMITS=dict(cpu_budget_us=180_000_000,wall_budget_us=360_000_000,max_trials=12)


def workload(grid):
    if grid=='collision':
        return ((0,0),(1,0)),tuple((0,k) for k in range(-7,9))
    rows=tuple(product(range(-3,4),repeat=2)) if grid=='dense' else ((0,0),(1,0),(0,1))
    targets=tuple(dict.fromkeys(tuple(f(*row) for row in rows) for f in
                   (lambda x,y:x*y,lambda x,y:x*x+y*y,lambda x,y:x**4*y*y)))
    return rows,targets


def benchmark():
    records=[]
    with TemporaryDirectory() as d:
        d=Path(d)
        for size,grid in CASES:
            rows,targets=workload(grid)
            cat=d/f'{size}-{grid}-catalog.db'
            assert rc.advance(cat,2,size-2,budget=200000)['complete']
            ref=run_arm('shared_scan',rows,targets,size,200000)
            assert ref['complete']
            sig=signature(ref,rows,targets)
            path=d/f'{size}-{grid}-profiles.db'
            store=pp.Profiles(path,**LIMITS)
            scope=pp.context(cat,rows,targets,size,**CONFIG)[0]
            assert store.choose(scope)['selection']=='UNMEASURED_STATIC_FALLBACK'
            calibration=[]
            for rep in range(3):
                for arm in pp.ARMS[rep%2:]+pp.ARMS[:rep%2]:
                    r=store.trial(cat,rows,targets,size,mode=arm,**CONFIG)
                    assert r['complete'] and signature(r,rows,targets)==sig
                    calibration.append(dict(arm=arm,repeat=rep,**r['observation']))
            store=pp.Profiles(path,**LIMITS)
            chosen=store.choose(scope)
            selected=store.solve(cat,rows,targets,size,**CONFIG)
            assert selected['complete'] and selected['decision']==chosen
            assert signature(selected,rows,targets)==sig
            # These additional measurements are taken only after the decision.
            baselines={}
            for arm in pp.ARMS:
                r=store.trial(cat,rows,targets,size,mode=arm,**CONFIG)
                assert r['complete'] and signature(r,rows,targets)==sig
                baselines[arm]=r['observation']
            changed=pp.context(cat,rows[::-1],tuple(t[::-1] for t in targets),size,**CONFIG)[0]
            assert changed!=scope and store.choose(changed)['selection']=='UNMEASURED_STATIC_FALLBACK'
            cal_cpu=sum(o['cpu_us'] for o in calibration)
            cal_elapsed=sum(o['elapsed_us'] for o in calibration)
            records.append(dict(size=size,grid=grid,calibration=calibration,decision=chosen,
                evaluation=dict(mode=selected['mode'],**selected['observation']),baselines=baselines,
                calibration_cpu_us=cal_cpu,calibration_elapsed_us=cal_elapsed,
                total_selected_cpu_us=cal_cpu+selected['observation']['cpu_us'],
                total_selected_elapsed_us=cal_elapsed+selected['observation']['elapsed_us'],
                unseen_selection=store.choose(changed)['selection'],account=store.choose(scope)))
    return dict(protocol='RESIDUAL-ABLATION-015C2-exact-physical-profiles-development',records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
