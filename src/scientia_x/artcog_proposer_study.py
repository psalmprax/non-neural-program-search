"""Existing protocol's six generated task families and production grammar."""
import json,statistics,time,tracemalloc,random
from .artcog_structure import _bits
from .artcog_proposer_scoring import score_programs
from .proposer_benchmark import TARGETS,_build_task
from .proposers import _training_mse,_exact_size_expressions,DiscoveryProblem,evaluate_expression

def study():
    records=[]
    for seed in (20261208,9012789):
        for i,(name,program) in enumerate(TARGETS):
            original,*_=_build_task(i,name,program,seed=seed,replicate=0)
            for count in (10,64):
                if count==10:task=original
                else:
                    rng=random.Random(seed+761*i+count);rows=tuple(dict(x=rng.uniform(-1.8,1.8),y=rng.uniform(-1.8,1.8)) for _ in range(count))
                    task=DiscoveryProblem('expanded-'+original.problem_id,('x','y'),rows,tuple(evaluate_expression(program,r) for r in rows),target_name='response')
                bank=tuple(p for s in _exact_size_expressions(task,(-1,0,1),('add','sub','mul'),5) for p in s)
                def old():return tuple(_training_mse(task,p) for p in bank)
                def live():return score_programs(task,bank,chunk_size=64,force_live=True)
                def routed():return score_programs(task,bank,chunk_size=64)
                arms=(old,live,routed)
                expect=tuple(map(_bits,old()));assert all(tuple(map(_bits,f()))==expect for f in arms[1:])
                times=[[],[],[]];peaks=[]
                for r in range(14):
                    for j in (r%3,(r+1)%3,(r+2)%3):
                        st=time.perf_counter_ns();arms[j]();elapsed=time.perf_counter_ns()-st
                        if r>=3:times[j].append(elapsed)
                for f in arms:tracemalloc.start();f();peaks.append(tracemalloc.get_traced_memory()[1]);tracemalloc.stop()
                info={};score_programs(task,bank,statistics_out=info)
                med=list(map(statistics.median,times))
                records.append(dict(seed=seed,family=name,candidates=len(bank),rows=len(task.train_x),live_ratio=med[0]/med[1],routed_ratio=med[0]/med[2],peak_bytes=peaks,raw_ns=times,score_bits_match=True,**info))
    return dict(scope='actual grammar / existing generated benchmark task families; 64-row extension; excludes enumeration',records=records,production_default=False)
if __name__=='__main__':print(json.dumps(study(),sort_keys=True))
