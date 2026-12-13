"""Development replay benchmark: distinguish cold costs from exact workload reuse."""
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns
from scientia_x.cost_profiles import Profiles, calibrate, solve_profiled, signature, ARMS

GRID=tuple(product(range(-3,4),repeat=2))
ACTIONS=tuple((a,200000) for a in ARMS)
CASES=(('single7',7,GRID,(lambda x,y:x**4,)),
       ('pair9',9,GRID,(lambda x,y:x**5,lambda x,y:x**3*y*y)),
       ('sparse7',7,((0,0),(1,0),(0,1)),(lambda x,y:x,lambda x,y:y,lambda x,y:0)))


def timed(fn):
    start=process_time_ns(); result=fn(); return result,process_time_ns()-start


def benchmark():
    records=[]
    with TemporaryDirectory() as d:
        path=Path(d)/'profiles.db'
        for name,size,rows,functions in CASES:
            targets=tuple(tuple(f(*row) for row in rows) for f in functions)
            with Profiles(path) as s:
                cold,cold_ns=timed(lambda:solve_profiled(s,rows,targets,size,ACTIONS,budget=200001))
                assert cold['complete'] and cold['selection']=='UNMEASURED_BASELINE'
                cal,cal_ns=timed(lambda:calibrate(s,rows,targets,size,ACTIONS,budget=1000005))
                assert cal['coverage']==5 and cal['cache_hits']==1
            with Profiles(path) as s:
                rec=s.read(cal['task']); assert all(v[1] for v in rec.values())
                warm,warm_ns=timed(lambda:solve_profiled(s,rows,targets,size,ACTIONS,budget=200001))
                cached,cache_ns=timed(lambda:calibrate(s,rows,targets,size,ACTIONS,budget=1000005))
                assert cached['attempts']==0 and cached['cache_hits']==5
                assert warm['complete'] and warm['attempts']==1+min(v[0] for v in rec.values())
                assert signature(cold,rows,targets)==signature(warm,rows,targets)
                assert warm['selection']=='EXACT_OBSERVED_ACTION_MINIMUM'
                # Explicitly altered observation order is out of profile.
                unseen=solve_profiled(s,rows[::-1],tuple(t[::-1] for t in targets),size,ACTIONS,budget=200001)
                assert unseen['selection']=='UNMEASURED_BASELINE' and unseen['complete']
            records.append(dict(case=name,cold_attempts=cold['attempts'],incremental_calibration=cal['attempts'],
                full_calibration=cold['attempts']+cal['attempts'],warm_attempts=warm['attempts'],warm_arm=warm['arm'],
                replay_calibration=cached['attempts'],unseen_attempts=unseen['attempts'],cold_cpu_ns=cold_ns,
                calibration_cpu_ns=cal_ns,warm_cpu_ns=warm_ns,cache_cpu_ns=cache_ns,
                arm_attempts={a:rec[a,200000][0] for a in ARMS}))
    return dict(protocol='RESIDUAL-ABLATION-008-exact-profile-reuse',records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
