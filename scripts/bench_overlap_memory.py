"""Disjoint target laws on overlapping, never identical panels."""
import json
from time import perf_counter_ns
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.overlap_memory import OverlapMemory
from scientia_x.row_memory import RecurrentPanels
from scientia_x.witness_search import search,verify

def run(seed):
    g=np.random.default_rng(seed)
    bank=OverlapMemory()
    existing=RecurrentPanels()
    shared=g.integers(-12,13,size=(16,3))
    rows=[]
    for i in range(72):
        count=12 if i<36 else 8
        values=np.concatenate((shared[:count],g.integers(-512,513,size=(16-count,3))))
        x,y,z=values.T
        target=[x+y*z,x*y-z,(x+y)*z, x-y+z][i%4]
        rows.append(DiscoveryProblem('shift',('x','y','z'),
                    tuple(dict(zip(('x','y','z'),map(int,r))) for r in values),tuple(map(int,target)),target_name='goal'))
    search(rows[0],plan='cpu-O3',fuse=True)
    total={k:0 for k in ('cold','panel','overlap')}; partial=scalar=0
    for i,p in enumerate(rows):
        ref=None
        routes=list(total)
        for route in routes[i%3:]+routes[:i%3]:
            start=perf_counter_ns()
            if route=='cold':
                r=search(p,plan='cpu-O3',fuse=True).receipt
                fit=verify(p,r)
            elif route=='panel':
                _,r,fit=existing.solve(p,plan='cpu-O3')
            else:
                r,fit,stats=bank.solve(p,plan='cpu-O3')
                partial+=bool(stats['cached'])
                scalar+=stats['scalar_checks']
            total[route]+=perf_counter_ns()-start
            if fit!=verify(p,r) or (ref is not None and fit!=ref):
                raise ArithmeticError('independent audit disagrees')
            ref=fit
    return dict(seed=seed,tasks=len(rows),partial_hits=partial,scalar_checks=scalar,
                bytes=bank.rows.bytes,milliseconds={k:v/1e6 for k,v in total.items()},
                ratio=total['cold']/total['overlap'])
if __name__=='__main__':
    print(json.dumps([run(s) for s in (919,920,921)],indent=2))
