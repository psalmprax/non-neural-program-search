"""Chronologically separated empirical CPU-deadline forecast development study.

Fixed splits and thresholds; all outcomes retained. Repeated same-task runs,
not independent workload families or proof of exchangeability.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from scientia_x import empirical_cost as ec, physical_profiles as pp, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))
DEADLINES=(50_000,100_000,200_000,500_000)
CONFIG=dict(cpu=5,wall_ms=10000)
# Number of repetitions per arm, fixed before observation.
CASES=(('regular',10000,(6,12,6)),('capped',50,(2,9,2)))


def run_case(root,cat,case,budget,splits,reference):
    cfg=dict(CONFIG,budget=budget)
    scope=pp.context(cat,ROWS,TARGETS,7,**cfg)[0]
    path=root/(case+'-profiles.db')
    limits=dict(cpu_budget_us=300_000_000,wall_budget_us=600_000_000,max_trials=2*sum(splits))
    store=pp.Profiles(path,**limits)
    count=0
    model=None
    for phase,repeats in enumerate(splits):
        for _ in range(repeats):
            for arm in ec.ARMS[count%2:]+ec.ARMS[:count%2]:
                r=store.trial(cat,ROWS,TARGETS,7,mode=arm,**cfg)
                assert r['scope']==scope and 'observation' in r
                if r['complete']:
                    assert signature(r,ROWS,TARGETS)==reference
                else:
                    assert not r['fits']
            count+=1
        if phase==1:
            model=ec.fit_store(store,scope,train_end=2*splits[0],calibration_end=2*sum(splits[:2]),deadlines_us=DEADLINES)
            # Freeze before the first evaluation launch; reload the exact JSON.
            (root/(case+'-model.json')).write_text(json.dumps(model,sort_keys=True))
            model=json.loads((root/(case+'-model.json')).read_text())
    store=pp.Profiles(path,**limits)
    report=ec.evaluate_store(model,store)
    with store.transaction() as db:
        raw,account=store.read(db)
    assert len(raw)==2*sum(splits) and not account['blocked']
    assert all(r[1]==scope for r in raw)
    return dict(case=case,splits=splits,budget=budget,model=model,evaluation=report,account=account,records=raw)


def benchmark():
    with TemporaryDirectory() as d:
        root=Path(d); cat=root/'catalog.db'
        assert rc.advance(cat,2,5,budget=200000)['complete']
        r=run_arm('shared_scan',ROWS,TARGETS,7,200000)
        assert r['complete']; reference=signature(r,ROWS,TARGETS)
        cases=[run_case(root,cat,*c,reference) for c in CASES]
    return dict(protocol='015C3B2-empirical-completion-deadline-development',deadlines_us=DEADLINES,
                config=CONFIG,reference_signature=reference,cases=cases)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
