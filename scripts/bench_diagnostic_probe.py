"""Fixed split across two same-grammar workloads; controlled scheduling development study."""
import json
import os
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from bench_regime_audit import contention
from scientia_x import diagnostic_probe as d, physical_profiles as pp, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

CONFIG=dict(budget=10000,cpu=5,wall_ms=10000)
PAIRS=8
SEEDS=(153231,153232)
ROWS=(((0,0),(1,0),(0,1)),tuple((x,y) for x in (-1,0,1) for y in (-1,0,1)))
TARGETS=(((0,1,1),(0,0,0)),tuple(tuple(f(x,y) for x,y in ROWS[1]) for f in (lambda x,y:x+y,lambda x,y:x*y)))


def collect(root,cat,idx):
    rows,targets=ROWS[idx],TARGETS[idx]
    ref=run_arm('shared_scan',rows,targets,7,200000)
    assert ref['complete']; sig=signature(ref,rows,targets)
    scope=pp.context(cat,rows,targets,7,**CONFIG)[0]
    store=pp.Profiles(root/f'{idx}.db',cpu_budget_us=80000000,wall_budget_us=160000000,max_trials=2*PAIRS)
    rng=random.Random(SEEDS[idx]); order=[rng.getrandbits(1) for _ in range(PAIRS)]
    probes=[]; helper=[]
    for bit in order:
        for treated in ((True,False) if bit else (False,True)):
            with contention(treated) as info:
                p=d.probe()
                r=store.trial(cat,rows,targets,7,mode='compact',**CONFIG)
                assert r['scope']==scope and 'observation' in r
                if r['complete']: assert signature(r,rows,targets)==sig
                else: assert not r['fits']
            probes.append(dict(p,trial_id=len(probes)+1)); helper.append(dict(info,treated=treated))
    with store.transaction() as db: raw,account=store.read(db)
    assert not account['blocked'] and account['trials']==2*PAIRS
    return dict(scope=scope,order=order,probes=probes,helper=helper,records=raw,account=account,signature=sig)


def benchmark():
    original=os.sched_getaffinity(0); core=min(original); os.sched_setaffinity(0,{core})
    try:
        with TemporaryDirectory() as tmp:
            root=Path(tmp); cat=root/'catalog.db'
            assert rc.advance(cat,2,5,budget=200000)['complete']
            train=collect(root,cat,0)
            model=d.fit(train['scope'],train['records'],train['probes'])
            (root/'model.json').write_text(json.dumps(model,sort_keys=True)); model=json.loads((root/'model.json').read_text())
            test=collect(root,cat,1)
            result=d.evaluate(model,test['records'],test['probes'],scope=test['scope'])
            return dict(protocol='015C3B2B3A-fixed-work-probe-development',core=core,train=train,test=test,model=model,result=result)
    finally: os.sched_setaffinity(0,original)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
