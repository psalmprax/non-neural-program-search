"""Development comparisons including actual checkpoint restoration costs."""
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns
from scientia_x import continuation as c, resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import run_arm


def timed(fn):
    start=process_time_ns(); r=fn(); return r,process_time_ns()-start


def benchmark():
    records=[]
    with TemporaryDirectory() as d:
        for size in (7,9,11):
            root=Path(d); cat=root/f'cat{size}.db'
            build=rc.advance(cat,2,size-2,budget=200000)
            assert build['complete']
            s=rc.CatalogSession(cat,2,size-2)
            for name,rows in [('dense',tuple(product(range(-3,4),repeat=2))),('sparse',((0,0),(1,0),(0,1)))]:
                targets=tuple(dict.fromkeys(tuple(f(*r) for r in rows) for f in (lambda x,y:x+y,lambda x,y:x*y,lambda x,y:x**4*y*y)))
                ref=run_arm('shared_scan',rows,targets,size,200000)
                assert ref['complete']; sig=signature(ref,rows,targets)
                prefix=s.restored_polynomials+200
                result={}
                def launch(label,mode,budget):
                    return timed(lambda:c.advance(root/f'{size}-{name}-{label}.db',s,rows,targets,size,budget=budget,mode=mode))
                for label,mode in [('direct_scan','scan'),('direct_index','index')]:
                    r,ns=launch(label,mode,200000)
                    assert r['complete'] and signature(r,rows,targets)==sig
                    result[label]=dict(attempts=r['attempts'],cpu_ns=ns,counts=r['counts'])
                for label,first,last in [('resume_index','index','index'),('switch','scan','index')]:
                    a,an=launch(label,first,prefix)
                    assert not a['complete'] and a['attempts']==prefix and not a['fits']
                    b,bn=launch(label,last,200000)
                    assert b['complete'] and signature(b,rows,targets)==sig
                    assert a['attempts']+b['attempts']==b['cumulative']
                    assert b['counts']['vectors']==s.restored_polynomials
                    if first==last: assert b['counts']==result['direct_index']['counts']
                    else: assert b['switches']==1
                    result[label]=dict(attempts=b['cumulative'],prefix=a['attempts'],cpu_ns=an+bn,
                        restart_attempts=a['attempts']+result['direct_index']['attempts'],counts=b['counts'],
                        restored=b['restored'],switches=b['switches'])
                records.append(dict(size=size,case=name,build_attempts=build['attempts'],counts=[len(f) for f in ref['fits']],arms=result))
    return dict(protocol='RESIDUAL-ABLATION-011-continuation-development',records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
