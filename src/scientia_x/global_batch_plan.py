"""Exact shared-target complete polynomial planning under a static action budget."""
from collections import Counter, defaultdict
from .deep_residual import _bounded, normal, evaluate, combine, vector
from .global_residual_plan import choose
from .multiplicative_index import quotient, ProbeLimit


def plan_batch(partitions, targets, capacity, charge):
    """Joint index allocation; each left/op scan can serve every target at once."""
    def tick():
        if not charge():
            raise ProbeLimit
    full = tuple(range(len(targets[0])))
    groups = defaultdict(list)
    queries = []
    fixed = 0
    for part, (A, B) in enumerate(partitions):
        if not B:
            continue
        for op in ('add', 'sub', 'rsub', 'mul'):
            for a in A:
                tick()
                av = a[2]
                support = full if op != 'mul' else tuple(i for i, x in enumerate(av) if x)
                keys = []
                for t, target in enumerate(targets):
                    tick()
                    if op == 'add':
                        key = tuple(y-x for x,y in zip(av,target))
                    elif op == 'sub':
                        key = tuple(x-y for x,y in zip(av,target))
                    elif op == 'rsub':
                        key = tuple(y+x for x,y in zip(av,target))
                    else:
                        if any(not x and y for x,y in zip(av,target)):
                            continue
                        key = tuple(quotient(target[i],av[i]) for i in support)
                    keys.append((t,key))
                idx = len(queries)
                mode = 'scan' if keys else 'skip'
                queries.append((part,op,a,support,tuple(keys),mode))
                if not keys:
                    fixed += 1
                elif not support:
                    fixed += len(B)
                else:
                    groups[part,support].append(idx)
    descriptions = []
    excluded = []
    probe_costs = {}
    group_keys = tuple(groups)
    for part,support in group_keys:
        B = partitions[part][1]
        n = len(B)
        ids = groups[part,support]
        scan = n*len(ids)
        # Building costs n, even if every query has no hits. If this lower
        # bound cannot save work (or the index cannot fit), skip profiling.
        lower = n+sum(min(n,len(queries[i][4])) for i in ids)
        if n>capacity or lower>=scan:
            excluded.append((len(descriptions), 'capacity' if n>capacity else 'dominated'))
            descriptions.append((n,scan,lower))
            continue
        count = Counter()
        for b in B:
            tick()
            count[tuple(b[2][i] for i in support)] += 1
        indexed = n
        for i in ids:
            cost = 0
            for _,key in queries[i][4]:
                tick()
                cost += 1+count[key]
            probe_costs[i] = cost
            indexed += min(n,cost)
        descriptions.append((n,scan,indexed))
    used,saved,picks = choose(descriptions,capacity,charge)
    selected = {group_keys[i] for i in picks}
    for i,(part,op,a,support,keys,mode) in enumerate(queries):
        tick()
        if mode=='scan' and (part,support) in selected and probe_costs[i]<len(partitions[part][1]):
            queries[i] = (part,op,a,support,keys,'probe')
    baseline = fixed+sum(s for _,s,_ in descriptions)
    return queries,selected,dict(status='OPTIMAL_SHARED_BATCH_LAYER_MODEL',capacity=capacity,
        entries=used,saved=saved,baseline=baseline,execution_cost=baseline-saved,
        fixed=fixed,groups=tuple(descriptions),selected=picks,lower_bound_groups=tuple(excluded))


def execute_batch(partitions, queries, selected, charge):
    """Yield each shared scan candidate once; individual indexed hits are tagged."""
    indexes = {}
    def tick():
        if not charge():
            raise ProbeLimit
    for part,op,a,support,keys,mode in queries:
        B = partitions[part][1]
        if mode=='skip':
            tick()
        elif mode=='scan':
            for b in B:
                yield op,a,b,None
        else:
            group = part,support
            assert group in selected
            if group not in indexes:
                index = defaultdict(list)
                for b in B:
                    tick()
                    index[tuple(b[2][i] for i in support)].append(b)
                indexes[group] = index
            for t,key in keys:
                tick()
                for b in indexes[group].get(key,()):
                    yield op,a,b,t


def search_batch(rows, targets, *, max_nodes, cap, index_capacity=4096, optimize=True):
    """Complete exact search for distinct targets on common rows; no first-fit claim.

    Shared lower layers and scan candidates are evaluated once. A plan includes
    target-dependent profiling overhead, and insufficient budgets fail closed.
    Index capacity counts retained entries, not byte memory or temporary profiles.
    """
    if type(max_nodes) is not int or max_nodes not in (3,5,7,9,11):
        raise ValueError('node limit')
    if type(cap) is not int or not 1<=cap<=2000000:
        raise ValueError('attempt cap')
    if type(index_capacity) is not int or not 0<=index_capacity<=20000 or type(optimize) is not bool:
        raise ValueError('planner configuration')
    if not rows or len(rows)>64 or not 1<=len(rows[0])<=2:
        raise ValueError('rows')
    n=len(rows[0])
    if any(len(r)!=n or any(not _bounded(x,100) for x in r) for r in rows):
        raise ValueError('exact bounded rows')
    targets=tuple(tuple(t) for t in targets)
    if not 1<=len(targets)<=16 or any(len(t)!=len(rows) or any(not _bounded(x,10**12) for x in t) for t in targets):
        raise ValueError('exact bounded targets')
    if len(set(targets))!=len(targets):
        raise ValueError('distinct target columns required')
    positions={t:i for i,t in enumerate(targets)}
    layers,seen={},set()
    fits=[[] for _ in targets]
    attempts=planning=lower=execution=0
    certificate=None
    def tick():
        nonlocal attempts
        if attempts>=cap:
            return False
        attempts+=1
        return True
    def result(status):
        return dict(status=status,complete=status=='COMPLETE',attempts=attempts,
                    lower_attempts=lower,planning_attempts=planning,execution_attempts=execution,
                    fits=tuple(tuple(f) for f in fits),certificate=certificate)
    def accept(expr,p,v,layer,expected=None):
        if expected is not None:
            assert positions.get(v)==expected
        if p in seen:
            return
        seen.add(p)
        if layer is not None:
            layer.append((expr,p,v))
        t=positions.get(v)
        if t is not None:
            fits[t].append(expr)
    def candidate(op,a,b,layer,expected=None):
        ae,ap,av=a; be,bp,bv=b
        if op=='rsub':
            accept(('sub',be,ae),combine(bp,ap,'sub'),vector(bv,av,'sub'),layer,expected)
        else:
            accept((op,ae,be),combine(ap,bp,op),vector(av,bv,op),layer,expected)
    for size in range(1,max_nodes+1,2):
        layer=layers[size]=[]
        if size==1:
            for e in [('var',i) for i in range(n)]+[('const',c) for c in (-1,0,1)]:
                if not tick():
                    lower=attempts
                    return result('LIMIT')
                accept(e,normal(e,n),tuple(evaluate(e,r) for r in rows),layer)
            continue
        parts=[(layers[l],layers[size-1-l]) for l in range(1,size,2) if l<=size-1-l]
        if size==max_nodes:
            lower=attempts
            if optimize:
                try:
                    queries,selected,certificate=plan_batch(parts,targets,index_capacity,tick)
                except ProbeLimit:
                    planning=attempts-lower
                    return result('LIMIT')
                planning=attempts-lower
                if certificate['execution_cost']>cap-attempts:
                    return result('LIMIT')
                for op,a,b,expected in execute_batch(parts,queries,selected,tick):
                    if not tick():
                        raise AssertionError('certified execution exceeded budget')
                    candidate(op,a,b,None,expected)
                execution=attempts-lower-planning
                assert execution==certificate['execution_cost']
                return result('COMPLETE')
        for A,B in parts:
            for op in ('add','sub','rsub','mul'):
                for a in A:
                    for b in B:
                        if not tick():
                            if size==max_nodes:
                                execution=attempts-lower
                            else:
                                lower=attempts
                            return result('LIMIT')
                        candidate(op,a,b,None if size==max_nodes else layer)
    execution=attempts-lower
    return result('COMPLETE')
