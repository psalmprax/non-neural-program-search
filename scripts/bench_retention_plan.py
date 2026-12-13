"""Complete-search retention evaluation, including plan compilation overhead."""
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns
from scientia_x import continuation as c, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm
from scientia_x.retention_plan import compile_schedule

GRIDS=(('dense',tuple(product(range(-3,4),repeat=2))),('sparse',((0,0),(1,0),(0,1))))
CAP=200000


def timed(fn):
    start=process_time_ns(); result=fn(); return result,process_time_ns()-start


def benchmark():
    records=[]
    with TemporaryDirectory() as d:
        d=Path(d)
        for size in (7,9,11):
            cat=d/f'catalog-{size}.db'
            assert rc.advance(cat,2,size-2,budget=CAP)['complete']
            s=rc.CatalogSession(cat,2,size-2)
            for name,rows in GRIDS:
                targets=tuple(dict.fromkeys(tuple(f(*row) for row in rows) for f in
                        (lambda x,y:x*y,lambda x,y:x*x+y*y,lambda x,y:x**4*y*y)))
                prefix=d/f'{size}-{name}'
                ref=run_arm('shared_scan',rows,targets,size,CAP)
                assert ref['complete']
                sig=signature(ref,rows,targets)
                plan,compile_ns=timed(lambda:compile_schedule(s,rows,targets,size,planning_cap=2000000))
                assert plan['status']=='OPTIMAL_ORDERED_ONE_INDEX_MODEL'
                modes={}
                for mode in ('scan','index','planned'):
                    r,ns=timed(lambda:c.advance(str(prefix)+f'-{mode}.db',s,rows,targets,size,
                           budget=CAP,mode=mode,plan=plan if mode=='planned' else None))
                    assert r['complete'] and signature(r,rows,targets)==sig
                    modes[mode]=dict(attempts=r['attempts'],total_attempts=r['total_attempts'],
                                    counts=r['counts'],cpu_ns=ns)
                assert modes['planned']['attempts']==plan['execution_cost']
                assert modes['planned']['attempts']<=min(modes[m]['attempts'] for m in ('scan','index'))
                assert modes['planned']['total_attempts']==plan['planning_attempts']+plan['execution_cost']
                path=str(prefix)+'-resumed.db'
                cut=plan['vectors']+100
                a,ns1=timed(lambda:c.advance(path,s,rows,targets,size,budget=cut,mode='planned',plan=plan))
                assert not a['complete'] and not a['fits']
                b,ns2=timed(lambda:c.advance(path,s,rows,targets,size,budget=CAP,mode='planned'))
                assert b['complete'] and signature(b,rows,targets)==sig
                assert a['attempts']+b['attempts']==plan['execution_cost']
                assert b['counts']==modes['planned']['counts']
                assert b['total_attempts']==modes['planned']['total_attempts']
                records.append(dict(size=size,grid=name,queries=len(plan['schedule']),
                    planning_attempts=plan['planning_attempts'],compile_cpu_ns=compile_ns,
                    modes=modes,resume_attempts=b['cumulative'],resume_cpu_ns=ns1+ns2,
                    compatible_counts=[len(f) for f in b['fits']]))
    return dict(protocol='RESIDUAL-ABLATION-012-ordered-retention-development',records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
