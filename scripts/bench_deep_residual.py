"""Repeated isolated CPU/RSS observations, not a physical-cost equivalence claim."""
import json
import resource
import subprocess
import sys
import time
from itertools import product
from statistics import median
from scientia_x.deep_residual import search, evaluate
from scientia_x import verify_polynomial_equivalence

X,Y,ONE=('var',0),('var',1),('const',1)
SQUARE=('mul',X,X)
SUM=('add',SQUARE,('mul',Y,Y))
FIXTURES={7:SUM,9:('add',SUM,ONE),11:('mul',SUM,SQUARE)}
ROWS=tuple(product(range(-3,4),repeat=2))
CAP=100000
REPEATS=3


def ast(e):
    if e[0]=='var': return ('var',('x','y')[e[1]])
    if e[0]=='const': return e
    return (e[0],ast(e[1]),ast(e[2]))


def worker(size, inverse):
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    ref=FIXTURES[size]
    target=tuple(evaluate(ref,r) for r in ROWS)
    start=time.process_time_ns()
    wall=time.perf_counter_ns()
    result=search(ROWS,target,max_nodes=size,cap=CAP,inverse=inverse,first=True)
    wall=time.perf_counter_ns()-wall
    cpu=time.process_time_ns()-start
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    verified=bool(result['fits']) and verify_polynomial_equivalence(
        ast(result['fits'][0]),ast(ref),variables=('x','y')).status=='VERIFIED_EQUIVALENT'
    assert verified and result['status']=='FIRST_FIT' and not result['complete']
    assert 0<result['attempts']<=CAP
    return dict(size=size,inverse=inverse,cpu_ns=cpu,wall_ns=wall,
                peak_process_rss_kib=rss,verified=verified,reference=ref,**result)


def benchmark():
    runs=[]
    for repeat in range(REPEATS):
        for size in FIXTURES:
            for mode in ((False,True) if repeat%2==0 else (True,False)):
                p=subprocess.run([sys.executable,__file__,'--worker',str(size),str(int(mode))],
                    capture_output=True,text=True,check=True,timeout=90)
                runs.append(dict(repeat=repeat,**json.loads(p.stdout)))
    summary=[]
    for size in FIXTURES:
        for mode in (False,True):
            rs=[r for r in runs if r['size']==size and r['inverse']==mode]
            assert len(rs)==REPEATS and len({r['attempts'] for r in rs})==1
            summary.append(dict(size=size,inverse=mode,attempts=rs[0]['attempts'],
                median_cpu_ns=median(r['cpu_ns'] for r in rs),
                median_wall_ns=median(r['wall_ns'] for r in rs),
                median_peak_process_rss_kib=median(r['peak_process_rss_kib'] for r in rs)))
    return dict(protocol='RESIDUAL-ABLATION-002-development',rows=len(ROWS),
                attempt_cap=CAP,repeats=REPEATS,memory_cap_bytes=512*1024**2,
                cpu_cap_seconds=60,summary=summary,runs=runs)


if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--worker':
        print(json.dumps(worker(int(sys.argv[2]),bool(int(sys.argv[3])))))
    elif len(sys.argv)==1:
        print(json.dumps(benchmark(),indent=2))
    else:
        raise SystemExit('invalid arguments')
