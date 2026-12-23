"""Interleave repeated panels and completely new input panels."""
from time import perf_counter_ns
from collections import Counter
import json
from scientia_x.row_memory import RecurrentPanels
from scientia_x.witness_search import search,verify
from bench_row_memory import panel


def run(seed):
    a=panel(seed)[:24]
    b=panel(seed+1)[:24]
    stream=[]
    for i,(p,q) in enumerate(zip(a,b)):
        stream.extend([p,panel(seed+100+i)[0],q])
    search(stream[0],plan='cpu-O3',fuse=True)
    adaptive=RecurrentPanels(limit=2**20,threshold=3)
    results,counts,checks={'scalar':0,'routed':0},Counter(),Counter()
    for i,p in enumerate(stream):
        expected=None
        for route in list(results)[::1 if i%2 else -1]:
            start=perf_counter_ns()
            if route=='scalar':
                r=search(p,plan='cpu-O3',fuse=True).receipt
                live=verify(p,r)
            else:
                mode,r,live=adaptive.solve(p,plan='cpu-O3')
                counts[mode]+=1
            results[route]+=perf_counter_ns()-start
            checks[route]+=r.checks
            if live!=verify(p,r) or (expected is not None and expected!=live):
                raise ArithmeticError('verified survivor mismatch')
            expected=live
    return dict(seed=seed,tasks=len(stream),cache_bytes=adaptive.rows.bytes,counts=dict(counts),
                milliseconds={k:v/1e6 for k,v in results.items()},
                ratio=results['scalar']/results['routed'],checks=dict(checks))


if __name__=='__main__':
    print(json.dumps([run(s) for s in (77122,77123,77124)],indent=2))
