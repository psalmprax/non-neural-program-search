"""Reproducible paired study; synthetic benchmark, not production admission."""
import json, statistics, time, tracemalloc, platform
from .artcog_structure import evaluate_tree,evaluate_shared,_case,_ranking,_bits
from .artcog_liveness import evaluate_live

def study():
    arms=(evaluate_tree,evaluate_shared,evaluate_live); records=[]
    for seed in (2512,98231,452971):
        for s in (0,.25,.5,.9):
            p,r,t=_case(seed,s); expected=evaluate_tree(p,r); vals=evaluate_live(p,r)
            assert [[_bits(v) for v in x] for x in expected]==[[_bits(v) for v in x] for x in vals]
            assert _ranking(expected,t)==_ranking(vals,t)
            times=[[] for _ in arms]; peaks=[]
            for i in range(26):
                for j in (i%3,(i+1)%3,(i+2)%3):
                    start=time.perf_counter_ns(); _ranking(arms[j](p,r),t); elapsed=time.perf_counter_ns()-start
                    if i>=5: times[j].append(elapsed)
            for f in arms:
                tracemalloc.start();f(p,r);peaks.append(tracemalloc.get_traced_memory()[1]);tracemalloc.stop()
            med=list(map(statistics.median,times)); info={};evaluate_live(p,r,statistics_out=info)
            records.append(dict(seed=seed,sharing=s,tree_over_live=med[0]/med[2],tree_over_old=med[0]/med[1],peak_bytes=peaks,raw_ns=times,**info))
    return dict(records=records,python=platform.python_version(),scope='synthetic only',promotion=False)
if __name__=='__main__': print(json.dumps(study(),sort_keys=True))
