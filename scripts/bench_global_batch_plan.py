"""Compare amortized complete search with shared and separate exact baselines."""
import argparse
import hashlib
from itertools import product
import json
import os
import resource
import signal
import subprocess
import sys
import time
from statistics import median

GRID=tuple(product(range(-3,4),repeat=2))
BASE=(lambda x,y:x*x+y*y,lambda x,y:x*x*y*y,lambda x,y:x**3*y,lambda x,y:x**4)
MID=BASE+(lambda x,y:x**5,lambda x,y:x**3*y*y,lambda x,y:x**4*y)
DEEP=MID+(lambda x,y:x**6,lambda x,y:x**4*y*y,lambda x,y:x**3*y**3)
CASES={
    'degree7-batch4':(7,GRID,tuple(tuple(f(*r) for r in GRID) for f in BASE)),
    'degree9-batch7':(9,GRID,tuple(tuple(f(*r) for r in GRID) for f in MID)),
    'degree11-batch10':(11,GRID,tuple(tuple(f(*r) for r in GRID) for f in DEEP)),
    'degree11-single':(11,GRID,(tuple(DEEP[-1](*r) for r in GRID),)),
    'degree11-pair':(11,GRID,tuple(tuple(f(*r) for r in GRID) for f in DEEP[-2:])),
    'sparse7-batch4':(7,((0,0),(1,0),(0,1)),((0,0,0),(0,1,1),(1,0,1),(2,-1,0))),
}
ARMS=('separate_fixed','separate_global','shared_scan','shared_global')
CAP,CPU,WALL,MEMORY=2000000,15,30,512*1024**2


def evaluate(e,row):
    op=e[0]
    if op=='var': return row[e[1]]
    if op=='const': return e[1]
    a,b=(evaluate(x,row) for x in e[1:])
    if op=='add': return a+b
    if op=='sub': return a-b
    if op=='mul': return a*b
    raise ValueError(op)


def audit(c):
    groups=c['groups']; cap=c['capacity']; picks=c['selected']; fixed=c['fixed']
    assert tuple(sorted(set(picks)))==tuple(picks)
    assert all(0<=i<len(groups) for i in picks)
    assert c['entries']==sum(groups[i][0] for i in picks)<=cap
    assert c['execution_cost']==fixed+sum(i if j in picks else s for j,(_,s,i) in enumerate(groups))
    assert c['baseline']==fixed+sum(s for _,s,_ in groups)
    assert c['saved']==c['baseline']-c['execution_cost']
    for i,reason in c.get('lower_bound_groups',()):
        n,s,b=groups[i]
        assert i not in picks and (n>cap if reason=='capacity' else b>=s)
    states={0:fixed}
    for n,s,i in groups:
        nxt={}
        for used,cost in states.items():
            for k,v in ((used,cost+s),(used+n,cost+i)):
                if k<=cap: nxt[k]=min(nxt.get(k,v),v)
        states=nxt
    assert min((v,k) for k,v in states.items())==(c['execution_cost'],c['entries'])


def worker(case,arm):
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(CPU,CPU+1))
    try:
        from scientia_x.deep_residual import search
        from scientia_x.global_batch_plan import search_batch
        size,rows,targets=CASES[case]
        start=time.process_time_ns()
        total=planning=0
        certs=[]
        if arm.startswith('shared'):
            r=search_batch(rows,targets,max_nodes=size,cap=CAP,optimize=arm=='shared_global')
            total=r['attempts']; planning=r['planning_attempts']; fits=r['fits']; complete=r['complete']
            if r['certificate'] is not None: certs.append(r['certificate'])
        else:
            fits=[]; complete=True
            for t in targets:
                if total>=CAP:
                    complete=False; break
                r=search(rows,t,max_nodes=size,cap=min(200000,CAP-total),inverse=True,inverse_multiply=True,
                         global_plan=arm=='separate_global')
                total+=r['attempts']; planning+=r['planning_attempts']; fits.append(r['fits'])
                complete=complete and r['complete']
                if r['global_certificate'] is not None: certs.append(r['global_certificate'])
        cpu=time.process_time_ns()-start
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        for c in certs: audit(c)
        sigs=[]
        for target,fs in zip(targets,fits):
            assert all(tuple(evaluate(e,r) for r in rows)==target for e in fs)
            s=sorted({tuple(evaluate(e,r) for r in GRID) for e in fs})
            assert len(s)==len(fs)
            sigs.append(s)
        if complete and rows==GRID:
            assert all(s==[t] for s,t in zip(sigs,targets)) and len(sigs)==len(targets)
        assert total<=CAP
        return dict(case=case,arm=arm,status='COMPLETE' if complete else 'LIMIT',attempts=total,
                    planning_attempts=planning,cpu_ns=cpu,peak_rss_kib=rss,counts=[len(s) for s in sigs],
                    signature=hashlib.sha256(json.dumps(sigs,separators=(',',':')).encode()).hexdigest(),
                    certificates=certs)
    except MemoryError:
        return dict(case=case,arm=arm,status='MEMORY_LIMIT')


def run(case,arm):
    start=time.monotonic_ns()
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    try:
        p=subprocess.run([sys.executable,__file__,'--worker',case,arm],capture_output=True,text=True,timeout=WALL,env=env)
    except subprocess.TimeoutExpired:
        r=dict(case=case,arm=arm,status='WALL_LIMIT')
    else:
        if p.returncode==-signal.SIGXCPU: r=dict(case=case,arm=arm,status='CPU_LIMIT')
        elif p.returncode==-signal.SIGKILL: r=dict(case=case,arm=arm,status='WORKER_TERMINATED')
        else:
            p.check_returncode(); r=json.loads(p.stdout)
    return dict(parent_wall_ns=time.monotonic_ns()-start,**r)


def benchmark(repeats):
    records=[]
    for repeat in range(repeats):
        for case in CASES:
            for arm in ARMS[repeat:]+ARMS[:repeat]: records.append(dict(repeat=repeat,**run(case,arm)))
    summary=[]
    for case in CASES:
        complete=[r for r in records if r['case']==case and r['status']=='COMPLETE']
        assert complete and len({r['signature'] for r in complete})==1
        for arm in ARMS:
            rs=[r for r in records if r['case']==case and r['arm']==arm]
            done=[r for r in rs if r['status']=='COMPLETE']
            assert done, (case,arm,rs)
            assert len({r['attempts'] for r in done})==1
            summary.append(dict(case=case,arm=arm,complete=len(done),statuses=[r['status'] for r in rs],
                attempts=done[0]['attempts'],planning_attempts=done[0]['planning_attempts'],
                median_search_cpu_ns=median(r['cpu_ns'] for r in done),
                median_peak_rss_kib=median(r['peak_rss_kib'] for r in done)))
    return dict(protocol='RESIDUAL-ABLATION-006-shared-global-development',cases=len(CASES),repeats=repeats,
                attempt_cap=CAP,cpu_limit_seconds=CPU,wall_limit_seconds=WALL,memory_limit_bytes=MEMORY,
                summary=summary,records=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',nargs=2)
    parser.add_argument('--repeats',type=int,choices=(1,2,3),default=3)
    args=parser.parse_args()
    print(json.dumps(worker(*args.worker) if args.worker else benchmark(args.repeats),indent=2))
