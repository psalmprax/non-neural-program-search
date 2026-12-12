"""Matched isolated physical-cost and resume comparison for fused checkpoints."""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns, monotonic_ns

CAP=200000
MEMORY=512*1024**2
CPU=15
WALL=30
CASES=tuple((s,g) for s in (7,9,11) for g in ('dense','sparse','collision','zero'))
ARMS=('ordinary','compact','ordinary_resume','compact_resume')


def data(grid):
    if grid=='collision':
        return ((0,0),(1,0)),tuple((0,k) for k in range(-7,9))
    rows={'dense':tuple(product(range(-3,4),repeat=2)),
          'sparse':((0,0),(1,0),(0,1)),
          'zero':((0,0),(0,0))}[grid]
    targets=tuple(dict.fromkeys(tuple(f(*row) for row in rows) for f in
                   (lambda x,y:x*y,lambda x,y:x*x+y*y,lambda x,y:x**4*y*y)))
    return rows,targets


def worker(cat,size,grid,arm):
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU,(CPU,CPU+1))
    try:
        from scientia_x import persistent_fused as pf, resumable_catalog as rc
        from scientia_x.cost_profiles import signature
        rows,targets=data(grid)
        start=process_time_ns(); s=rc.CatalogSession(cat,2,size-2); opening=process_time_ns()-start
        with TemporaryDirectory() as d:
            path=Path(d)/'state.db'
            guard=arm.startswith('compact')
            kw=dict(lifetime=CAP,guarded=guard)
            start=process_time_ns(); wall=monotonic_ns()
            if arm.endswith('_resume'):
                a=pf.advance(path,s,rows,targets,size,budget=sum(map(len,s._raw.values()))+200,**kw)
                assert not a['complete'] and not a['fits']
                r=pf.advance(path,s,rows,targets,size,budget=CAP,**kw)
                assert a['attempts']+r['attempts']==r['cumulative']
            else:
                r=pf.advance(path,s,rows,targets,size,budget=CAP,**kw)
            elapsed=process_time_ns()-start; wall=monotonic_ns()-wall
            rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            out=dict(size=size,grid=grid,arm=arm,status=r['status'],attempts=r['cumulative'],
                 counts=r['counts'],peak_index_entries=r['peak_index_entries'],
                 peak_projection_refs=r['peak_projection_refs'],index_builds=r['index_builds'],
                 avoided_indexes=r['avoided_indexes'],classic_dominated_groups=r['classic_dominated_groups'],
                 universal_hit_queries=r['universal_hit_queries'],search_cpu_ns=elapsed,
                 search_wall_ns=wall,session_cpu_ns=opening,peak_rss_kib=rss,
                 snapshot_bytes=r['checkpoint_bytes'],sqlite_bytes=path.stat().st_size)
            if r['complete']:
                out['signature']=signature(r,rows,targets)
                out['compatible_counts']=list(map(len,r['fits']))
            else:
                assert not r['fits']
            return out
    except MemoryError:
        return dict(size=size,grid=grid,arm=arm,status='MEMORY_LIMIT')


def run(cat,size,grid,arm):
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    start=monotonic_ns()
    try:
        p=subprocess.run([sys.executable,__file__,'--worker',str(cat),str(size),grid,arm],
                         capture_output=True,text=True,timeout=WALL,env=env)
    except subprocess.TimeoutExpired:
        r=dict(size=size,grid=grid,arm=arm,status='WALL_LIMIT')
    else:
        if p.returncode==-signal.SIGXCPU: r=dict(size=size,grid=grid,arm=arm,status='CPU_LIMIT')
        elif p.returncode==-signal.SIGKILL: r=dict(size=size,grid=grid,arm=arm,status='WORKER_TERMINATED')
        else:
            p.check_returncode(); r=json.loads(p.stdout)
    return dict(parent_wall_ns=monotonic_ns()-start,**r)


def benchmark(repeats):
    from scientia_x import resumable_catalog as rc
    from scientia_x.cost_profiles import signature
    from scientia_x.meta_residual_plan import run_arm
    records=[]; catalogs={}; references={}
    with TemporaryDirectory() as d:
        for size in (7,9,11):
            p=Path(d)/f'catalog-{size}.db'
            r=rc.advance(p,2,size-2,budget=CAP)
            assert r['complete']; catalogs[size]=p
        for size,grid in CASES:
            rows,targets=data(grid)
            ref=run_arm('shared_scan',rows,targets,size,CAP)
            assert ref['complete']
            references[size,grid]=signature(ref,rows,targets)
        for rep in range(repeats):
            for size,grid in CASES:
                for arm in ARMS[rep:]+ARMS[:rep]:
                    r=run(catalogs[size],size,grid,arm)
                    if r['status']=='COMPLETE':
                        assert r['signature']==references[size,grid]
                        assert r['attempts']==sum(r['counts'].values())<=CAP
                    records.append(dict(repeat=rep,**r))
    return dict(protocol='RESIDUAL-ABLATION-014-persistent-fused-development',
        repeats=repeats,attempt_cap=CAP,cpu_limit_seconds=CPU,wall_limit_seconds=WALL,
        memory_limit_bytes=MEMORY,records=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',nargs=4)
    parser.add_argument('--repeats',type=int,choices=(1,2,3),default=3)
    args=parser.parse_args()
    if args.worker:
        cat,size,grid,arm=args.worker
        report=worker(cat,int(size),grid,arm)
    else:
        report=benchmark(args.repeats)
    print(json.dumps(report,indent=2))
