"""Transfer across distinct schemas, numeric supports and target families."""
import json
from time import perf_counter_ns
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.transfer_memory import TransferMemory
from scientia_x.overlap_memory import OverlapMemory
from scientia_x.witness_search import search,verify


def run(seed):
    g=np.random.default_rng(seed)
    cache,overlap=TransferMemory(),OverlapMemory()
    total={k:0 for k in ('cold','overlap','structure')}
    stages=[]
    for phase,(low,high,names) in enumerate((
        (-30,31,('x','z','s')), (101,401,('height','width','depth')),
        (-1024,-501,('charge','duration','current')), (501,1001,('u','v','w')))):
        hits=0
        before=total.copy()
        for i in range(36):
            values=g.integers(low,high,size=(16,3))
            a,b,c=values.T
            target=(a+b+c,(a-b)*c,a*b+c,a-b*c)[phase]
            p=DiscoveryProblem('generated',names,tuple(dict(zip(names,map(int,row))) for row in values),
                               tuple(map(int,target)))
            # Warm the shared compiler once. Structural caches still start empty.
            if phase==0 and i==0:
                verify(p,search(p,plan='cpu-O3',fuse=True).receipt)
            routes=list(total)
            expected=None
            for k in routes[i%3:]+routes[:i%3]:
                t=perf_counter_ns()
                if k=='cold':
                    r=search(p,plan='cpu-O3',fuse=True).receipt
                    fit=verify(p,r)
                elif k=='overlap':
                    r,fit,_=overlap.solve(p,plan='cpu-O3')
                else:
                    r,fit,meta=cache.solve(p,plan='cpu-O3')
                    hits+=meta['route']=='transfer'
                total[k]+=perf_counter_ns()-t
                if fit!=verify(p,r) or (expected is not None and fit!=expected) or not fit:
                    raise ArithmeticError('survivor disagreement')
                expected=fit
        stages.append(dict(phase=phase,transfers=hits,ms={k:(total[k]-before[k])/1e6 for k in total}))
    return dict(seed=seed,tasks=144,stages=stages,ratio=total['cold']/total['structure'],
                numeric_and_key_bytes=cache.bytes,grammar=meta)
if __name__=='__main__':
    print(json.dumps([run(i) for i in (208,209,210)],indent=2))
