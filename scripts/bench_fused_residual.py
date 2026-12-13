"""Compare grouped fused search with the existing persistent search strategies."""
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns
from scientia_x import continuation as c, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm
from scientia_x.retention_plan import compile_schedule
from scientia_x.fused_residual import solve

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
                ref=run_arm('shared_scan',rows,targets,size,CAP)
                assert ref['complete']
                sig=signature(ref,rows,targets)
                fused,ns=timed(lambda:solve(s,rows,targets,size,budget=CAP))
                assert fused['complete'] and signature(fused,rows,targets)==sig
                plan,pns=timed(lambda:compile_schedule(s,rows,targets,size,planning_cap=2000000))
                assert plan['status']=='OPTIMAL_ORDERED_ONE_INDEX_MODEL'
                modes={}
                for mode in ('scan','index','planned'):
                    r,elapsed=timed(lambda:c.advance(d/f'{size}-{name}-{mode}.db',s,rows,targets,size,
                        budget=CAP,mode=mode,plan=plan if mode=='planned' else None))
                    assert r['complete'] and signature(r,rows,targets)==sig
                    modes[mode]=dict(attempts=r['attempts'],total_attempts=r['total_attempts'],
                        cpu_ns=elapsed+(pns if mode=='planned' else 0))
                assert fused['attempts']==sum(fused['counts'].values())
                records.append(dict(size=size,grid=name,fused_attempts=fused['attempts'],
                    counts=fused['counts'],peak_index_entries=fused['peak_index_entries'],
                    index_builds=fused['index_builds'],fused_cpu_ns=ns,modes=modes,
                    compatible_counts=[len(f) for f in fused['fits']]))
    return dict(protocol='RESIDUAL-ABLATION-013-fused-development',records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
