"""Fused grouped complete search: no separate hit profiling or index rebuilds.

One index at a time; order may change, canonical compatible sets must not.
No claim of optimal strategy acquisition or physical cost optimality.
"""
from collections import defaultdict
from . import resumable_catalog as rc
from .cost_profiles import workload
from .continuation import key_for
from .deep_residual import combine, evaluate, vector


def solve(session, rows, targets, size, *, budget, capacity=4096):
    rows, targets, _ = workload(rows, targets, size)
    if session.n != len(rows[0]) or session.ceiling != size-2:
        raise rc.CheckpointError('session grammar mismatch')
    if type(budget) is not int or not 1<=budget<=2000000 or type(capacity) is not int or not 0<=capacity<=4096:
        raise ValueError('fused configuration')
    counts = dict.fromkeys(('vectors','setup','groups','insertions','probes','candidates'),0)
    spent = 0
    peak = built = skipped = 0
    seen = set(); fits = [[] for _ in targets]; positions = {t:i for i,t in enumerate(targets)}
    def tick(kind):
        nonlocal spent
        if spent == budget: return False
        spent += 1; counts[kind] += 1
        return True
    def result(complete):
        return dict(status='COMPLETE' if complete else 'LIMIT', complete=complete,
                    attempts=spent, counts=dict(counts), peak_index_entries=peak,
                    index_builds=built, impossible_queries=skipped,
                    fits=tuple(tuple(f) for f in fits) if complete else ())
    def accept(e,p,v):
        t=positions.get(v)
        if t is not None and p not in seen:
            seen.add(p); fits[t].append(e)
    layers={}
    for s, raw in session._raw.items():
        layer=layers[s]=[]
        for e,p in raw:
            if not tick('vectors'): return result(False)
            v=tuple(evaluate(e,r) for r in rows)
            layer.append((e,p,v)); accept(e,p,v)
    for A,B in rc.parts(layers,size):
        if not B: continue
        groups=defaultdict(list)
        for op in rc.OPS:
            for a in A:
                if not tick('setup'): return result(False)
                av=a[2]
                support=tuple(range(len(rows))) if op!='mul' else tuple(i for i,x in enumerate(av) if x)
                keys=tuple(dict.fromkeys(k for t in targets if (k:=key_for(op,av,t,support)) is not None))
                if not keys:
                    skipped+=1; continue
                groups[support].append((op,a,keys))
        for support, queries in groups.items():
            if not tick('groups'): return result(False)
            n=len(B); q=len(queries)
            # Even zero hits cannot recover construction + probe cost.
            indexed=bool(support) and n<=capacity and n+q<n*q
            buckets=None
            if indexed:
                buckets=defaultdict(list); built+=1
                for j,b in enumerate(B):
                    if not tick('insertions'): return result(False)
                    buckets[tuple(b[2][i] for i in support)].append(j)
                    peak=max(peak,j+1)
            for op,(a,ap,av),keys in queries:
                if indexed:
                    if not tick('probes'): return result(False)
                    # Distinct keys have disjoint buckets. Sorting restores B order.
                    partners=sorted(j for key in keys for j in buckets.get(key,()))
                else:
                    partners=range(n)
                for j in partners:
                    if not tick('candidates'): return result(False)
                    b,bp,bv=B[j]
                    if op=='rsub': e,p,v=('sub',b,a),combine(bp,ap,'sub'),vector(bv,av,'sub')
                    else: e,p,v=(op,a,b),combine(ap,bp,op),vector(av,bv,op)
                    if indexed and v not in positions: raise AssertionError('false index hit')
                    accept(e,p,v)
            # Release before constructing the next index.
            del buckets
    return result(True)
