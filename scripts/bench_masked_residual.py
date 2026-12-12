"""Matched physical ceilings for exact masked inverse multiplication development trials."""
import argparse
import json
import os
import random
import resource
import signal
import subprocess
import sys
import time
from itertools import product
from statistics import median

X,Y,O=('var',0),('var',1),('const',1)
X2,Y2=('mul',X,X),('mul',Y,Y)
S=('add',X2,Y2)
A,B=('add',X,O),('sub',Y,O)
GRID=tuple(product(range(-3,4),repeat=2))
# Public development cases; size is the search ceiling, not a minimality claim.
CASES=(
    ('sum7',7,S,GRID,True),
    ('product7',7,('mul',A,B),GRID,True),
    ('difference7',7,('sub',X2,Y2),GRID,True),
    ('offset9',9,('add',S,O),GRID,True),
    ('product9',9,('mul',X2,('add',Y2,O)),GRID,True),
    ('signed9',9,('sub',('mul',A,B),O),GRID,True),
    ('product11',11,('mul',S,X2),GRID,True),
    ('shift11',11,('mul',S,A),GRID,True),
    ('mixed11',11,('mul',('sub',X,Y),('mul',X2,Y)),GRID,True),
    ('sparse7',7,('mul',X,Y),((0,0),(1,0),(0,1)),False),
    ('zero7',7,('const',0),((0,0),),False),
    ('outside7',7,('mul',X2,('mul',X2,X)),GRID,False),
)
ARMS={'forward':(False,False),'add_inverse':(True,False),'full_inverse':(True,True)}
CAP,CPU,WALL,MEMORY,REPEATS=200000,3,10,512*1024**2,3


def configure_adaptive():
    """Fixed-seed public development extensions, not independent holdouts."""
    global CASES
    rng = random.Random(20261212)
    leaves = (X, Y, ('const',-1), ('const',0), O)
    def tree(size):
        if size == 1:
            return rng.choice(leaves)
        left = rng.choice(tuple(range(1,size-1,2)))
        return (rng.choice(('add','sub','mul')),tree(left),tree(size-1-left))
    CASES = CASES + tuple((f'seeded{size}-{i}',size,tree(size),GRID,True)
                         for size in (7,9,11) for i in range(3))
    # Degree d needs at least d variable leaves, hence >= 2*d-1 nodes.
    def monomial(xs):
        if len(xs)==1:
            return xs[0]
        mid=len(xs)//2
        return ('mul',monomial(xs[:mid]),monomial(xs[mid:]))
    CASES = CASES + tuple((f'degree{d}-{i}',2*d-1,monomial(xs),GRID,True)
                         for d in (4,5,6)
                         for i,xs in enumerate(((X,)*d,(X,)*(d-2)+(Y,)*2)))
    ARMS['adaptive'] = (True,True)


def independent_eval(e,row):
    op=e[0]
    if op=='var': return row[e[1]]
    if op=='const': return e[1]
    a,b=(independent_eval(x,row) for x in e[1:])
    if op=='add': return a+b
    if op=='sub': return a-b
    if op=='mul': return a*b
    raise ValueError(op)


def signature(e):
    # Seven distinct points per coordinate separate degree <= 6 polynomials.
    return tuple(independent_eval(e,row) for row in GRID)


def worker(index,arm):
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(CPU,CPU+1))
    try:
        from scientia_x.deep_residual import search
        name,size,ref,rows,first=CASES[index]
        target=tuple(independent_eval(ref,r) for r in rows)
        inv,mul=ARMS[arm]
        start=time.process_time_ns()
        result=search(rows,target,max_nodes=size,cap=CAP,inverse=inv,inverse_multiply=mul,adaptive_multiply=(arm=='adaptive'),first=first)
        cpu=time.process_time_ns()-start
        fits=result.pop('fits')
        sigs=sorted({signature(e) for e in fits})
        assert len(sigs)==len(fits)
        assert all(tuple(independent_eval(e,r) for r in rows)==target for e in fits)
        assert not first or all(s==signature(ref) for s in sigs)
        assert name!='outside7' or not fits
        assert result['attempts']<=CAP
        return dict(case=name,arm=arm,cpu_ns=cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    verified_fit=bool(fits) and first,compatible_count=len(fits),signatures=sigs,**result)
    except MemoryError:
        return dict(case=CASES[index][0],arm=arm,status='MEMORY_LIMIT')


def run(index,arm,*,adaptive=False):
    start=time.monotonic_ns()
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    try:
        p=subprocess.run([sys.executable,__file__,'--worker',str(index),arm]+(['--adaptive'] if adaptive else []),
                         capture_output=True,text=True,timeout=WALL,env=env)
    except subprocess.TimeoutExpired:
        result=dict(case=CASES[index][0],arm=arm,status='WALL_LIMIT')
    else:
        if p.returncode==-signal.SIGXCPU:
            result=dict(case=CASES[index][0],arm=arm,status='CPU_LIMIT')
        elif p.returncode==-signal.SIGKILL:
            result=dict(case=CASES[index][0],arm=arm,status='WORKER_TERMINATED')
        else:
            p.check_returncode()
            result=json.loads(p.stdout)
    return dict(parent_wall_ns=time.monotonic_ns()-start,**result)


def benchmark(repeats=REPEATS,*,adaptive=False):
    records=[]
    for repeat in range(repeats):
        for i in range(len(CASES)):
            modes=tuple(ARMS)
            for arm in modes[repeat:]+modes[:repeat]:
                records.append(dict(repeat=repeat,**run(i,arm,adaptive=adaptive)))
    for name,*_ in CASES:
        complete=[r['signatures'] for r in records if r['case']==name and r.get('complete')]
        assert not complete or all(s==complete[0] for s in complete)
    summary=[]
    for name,*_ in CASES:
        for arm in ARMS:
            rs=[r for r in records if r['case']==name and r['arm']==arm]
            observed=[r for r in rs if 'cpu_ns' in r]
            summary.append(dict(case=name,arm=arm,statuses=[r['status'] for r in rs],
                verified_fits=sum(r.get('verified_fit',False) for r in rs),
                median_search_cpu_ns=median(r['cpu_ns'] for r in observed) if observed else None,
                median_attempts=median(r['attempts'] for r in observed) if observed else None,
                median_peak_rss_kib=median(r['peak_rss_kib'] for r in observed) if observed else None))
    return dict(protocol=('RESIDUAL-ABLATION-004-development' if adaptive else 'RESIDUAL-ABLATION-003-development'),attempt_cap=CAP,cpu_limit_seconds=CPU,
                wall_limit_seconds=WALL,memory_limit_bytes=MEMORY,repeats=repeats,cases=len(CASES),
                summary=summary,records=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',nargs=2)
    parser.add_argument('--adaptive',action='store_true')
    parser.add_argument('--repeats',type=int,choices=(1,2,3),default=REPEATS)
    args=parser.parse_args()
    if args.adaptive:
        configure_adaptive()
    print(json.dumps(worker(int(args.worker[0]),args.worker[1]) if args.worker else benchmark(args.repeats,adaptive=args.adaptive),indent=2))
