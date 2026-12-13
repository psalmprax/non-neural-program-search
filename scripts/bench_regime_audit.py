"""Controlled paired same-core contention study; not an uncontrolled drift detector."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from scientia_x import regime_audit as ra, physical_profiles as pp, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))
CONFIG=dict(budget=10000,cpu=5,wall_ms=10000)
PAIRS=12
SEED=153221
CAP=500000


@contextmanager
def contention(enabled):
    info=dict(helper_cpu_us=0,helper_elapsed_us=0)
    if not enabled:
        yield info
        return
    # No shell, no network, one inherited-affinity child, self-terminates in 12s.
    start=time.monotonic_ns()
    p=subprocess.Popen([sys.executable,'-S','-c',
        'import time; end=time.monotonic()+12; print("ready",flush=True)\nwhile time.monotonic()<end: pass'],
        stdout=subprocess.PIPE,start_new_session=True)
    try:
        import select
        ready,_,_=select.select([p.stdout],[],[],5)
        if not ready or p.stdout.readline()!=b'ready\n': raise RuntimeError('helper readiness')
        yield info
        if os.waitid(os.P_PID,p.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT) is not None:
            raise RuntimeError('helper stopped before trial ended')
    finally:
        try: os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        _,status,usage=os.wait4(p.pid,0)
        p.returncode=os.waitstatus_to_exitcode(status)
        p.stdout.close()
        info.update(helper_cpu_us=round((usage.ru_utime+usage.ru_stime)*1000000),
                    helper_elapsed_us=(time.monotonic_ns()-start+999)//1000)


def benchmark():
    original=os.sched_getaffinity(0)
    core=min(original)
    os.sched_setaffinity(0,{core})
    try:
        with TemporaryDirectory() as d:
            root=Path(d); cat=root/'catalog.db'
            assert rc.advance(cat,2,5,budget=200000)['complete']
            ref=run_arm('shared_scan',ROWS,TARGETS,7,200000)
            assert ref['complete']; sig=signature(ref,ROWS,TARGETS)
            scope=pp.context(cat,ROWS,TARGETS,7,**CONFIG)[0]
            plan=ra.freeze(scope,arm='compact',pairs=PAIRS,cap_us=CAP,seed=SEED,intervention='same-core-busy-helper-v1')
            (root/'plan.json').write_text(json.dumps(plan,sort_keys=True))
            plan=json.loads((root/'plan.json').read_text())
            store=pp.Profiles(root/'trials.db',cpu_budget_us=120000000,wall_budget_us=240000000,max_trials=2*PAIRS)
            extras=[]
            for bit in plan['order']:
                for enabled in ((True,False) if bit else (False,True)):
                    with contention(enabled) as info:
                        r=store.trial(cat,ROWS,TARGETS,7,mode='compact',**CONFIG)
                        assert r['scope']==scope and 'observation' in r
                        if r['complete']: assert signature(r,ROWS,TARGETS)==sig
                        else: assert not r['fits']
                    extras.append(dict(treated=enabled,**info))
            report=ra.audit_store(plan,store)
            with store.transaction() as db: raw,account=store.read(db)
            return dict(protocol='015C3B2B2-paired-contention-development',core=core,plan=plan,records=raw,
                        helper=extras,account=account,report=report,reference_signature=sig)
    finally: os.sched_setaffinity(0,original)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
