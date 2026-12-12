"""Development benchmark of resumable grammar construction and cross-grid reuse."""
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns
from scientia_x import resumable_catalog as rc
from scientia_x.meta_residual_plan import run_arm
from scientia_x.cost_profiles import signature
from scientia_x.analytical_cost import geometry

GRIDS=(tuple(product(range(-3,4),repeat=2)),((0,0),(1,0),(0,1)),
       ((Fraction(1,2),0),(0,Fraction(-1,3)),(1,1)))


def timed(fn):
    start=process_time_ns(); result=fn(); return result,process_time_ns()-start


def build(path,ceiling):
    reports=[]; cpu=0
    for cap in (53,500,200000):
        r,ns=timed(lambda:rc.advance(path,2,ceiling,budget=cap)); reports.append(r); cpu+=ns
        if r['complete']: break
    assert reports[-1]['complete']
    spent=sum(r['attempts'] for r in reports)
    expected=5 if ceiling==1 else sum(geometry(2,ceiling)[::2])
    assert spent==expected==reports[-1]['cumulative']
    return dict(attempts=spent,restored_polynomials=sum(r['restored_polynomials'] for r in reports),
                cpu_ns=cpu,checkpoint_bytes=reports[-1]['checkpoint_bytes'],counts=reports[-1]['counts'],chunks=reports)


def benchmark():
    records=[]
    with TemporaryDirectory() as d:
        for size in (7,9,11):
            lower=Path(d)/f'lower{size}.db'; full=Path(d)/f'full{size}.db'
            low=build(lower,size-2); cat=build(full,size)
            sessions={}; opens={}
            for name,path,ceiling in [('lower',lower,size-2),('full',full,size)]:
                session,ns=timed(lambda:rc.CatalogSession(path,2,ceiling))
                sessions[name]=session
                opens[name]=dict(cpu_ns=ns,restored_polynomials=session.restored_polynomials)
            cases=[]
            for i,rows in enumerate(GRIDS):
                funcs=(lambda x,y:x*y,lambda x,y:x*x+y*y,lambda x,y:x**4*y*y)
                targets=tuple(dict.fromkeys(tuple(f(*row) for row in rows) for f in funcs))
                refs={}; sig=None
                for arm in ('separate_fixed','shared_scan','shared_global'):
                    r,ns=timed(lambda:run_arm(arm,rows,targets,size,2000000))
                    assert r['complete']
                    s=signature(r,rows,targets)
                    if sig is None: sig=s
                    assert sig==s
                    refs[arm]=dict(attempts=r['attempts'],cpu_ns=ns)
                modes={}
                for mode,path in [('catalog',full),('scan',lower),('global',lower)]:
                    r,ns=timed(lambda:rc.query(path,rows,targets,size,budget=2000000,mode=mode))
                    assert r['complete'] and signature(r,rows,targets)==sig
                    assert r['attempts']==r['materialized']+r['planning_attempts']+r['execution_attempts']
                    modes[mode]={k:v for k,v in r.items() if k not in ('fits','certificate')}
                    modes[mode]['cpu_ns']=ns
                    counts=[len(f) for f in r['fits']]
                for mode,name in [('catalog','full'),('scan','lower'),('global','lower')]:
                    r,ns=timed(lambda:sessions[name].query(rows,targets,size,budget=2000000,mode=mode))
                    assert r['complete'] and signature(r,rows,targets)==sig
                    assert r['attempts']==modes[mode]['attempts'] and r['restored_polynomials']==0
                    modes[mode]['session_cpu_ns']=ns
                cases.append(dict(grid=i,rows=len(rows),targets=len(targets),compatible_counts=counts,references=refs,reuse=modes))
            totals={arm:sum(c['references'][arm]['attempts'] for c in cases) for arm in cases[0]['references']}
            totals.update({mode:sum(c['reuse'][mode]['attempts'] for c in cases)+(cat if mode=='catalog' else low)['attempts'] for mode in cases[0]['reuse']})
            records.append(dict(size=size,lower_build=low,full_build=cat,session_open=opens,cases=cases,total_including_build=totals))
    return dict(protocol='RESIDUAL-ABLATION-010-resumable-catalog-development',records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
