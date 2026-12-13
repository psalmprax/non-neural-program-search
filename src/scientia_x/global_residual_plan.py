"""Exact final-layer execution planning in a declared finite cost model."""
from collections import Counter, defaultdict
from .multiplicative_index import quotient, ProbeLimit


def choose(groups, capacity, charge):
    """0/1 knapsack: maximize saved execution attempts under entry capacity.

    groups are (entries, scan_cost, indexed_cost); ties use fewer entries,
    then the lexicographically smallest selected group tuple. Every DP
    transition is charged. No claim is made if the planning budget expires.
    """
    states = {0: (0, ())}
    for i, (n, scan, indexed) in enumerate(groups):
        gain = scan - indexed
        if gain <= 0 or n > capacity:
            continue
        nxt = dict(states)
        for used, (saved, picks) in states.items():
            if not charge():
                raise ProbeLimit
            u = used + n
            if u > capacity:
                continue
            candidate = (saved + gain, picks + (i,))
            old = nxt.get(u)
            if old is None or (-candidate[0], candidate[1]) < (-old[0], old[1]):
                nxt[u] = candidate
        states = nxt
    used, (saved, picks) = min(states.items(), key=lambda x: (-x[1][0], x[0], x[1][1]))
    return used, saved, picks


def make_plan(partitions, target, capacity, charge):
    """Plan all final-layer operations; profile exact bucket cardinalities.

    A group is (partition, support). All operators share a full-vector
    index when applicable. Each query may scan or probe a built index.
    Profile construction, query scoring and DP transitions are charged
    separately from planned execution; temporary profiles are discarded.
    """
    groups = defaultdict(list)
    queries = []
    full = tuple(range(len(target)))
    def tick():
        if not charge():
            raise ProbeLimit
    for part, (A, B) in enumerate(partitions):
        if not B:
            continue
        for op in ('add', 'sub', 'rsub', 'mul'):
            for a in A:
                tick()
                av = a[2]
                support = full
                if op == 'add':
                    key = tuple(y-x for x,y in zip(av,target))
                elif op == 'sub':
                    key = tuple(x-y for x,y in zip(av,target))
                elif op == 'rsub':
                    key = tuple(y+x for x,y in zip(av,target))
                else:
                    support = tuple(i for i,x in enumerate(av) if x)
                    if any(x == 0 and y != 0 for x,y in zip(av,target)):
                        queries.append((part,op,a,None,None,'skip'))
                        continue
                    key = tuple(quotient(target[i],av[i]) for i in support)
                idx = len(queries)
                if support:
                    groups[part,support].append((idx,key))
                queries.append((part,op,a,support,key,'scan'))
    descriptions = []
    hits = {}
    keys = tuple(groups)
    for part,support in keys:
        B = partitions[part][1]
        count = Counter()
        for b in B:
            tick()
            count[tuple(b[2][i] for i in support)] += 1
        n = len(B)
        scan = n*len(groups[part,support])
        indexed = n
        for idx,key in groups[part,support]:
            tick()
            hits[idx] = count[key]
            indexed += min(n,1+count[key])
        descriptions.append((n,scan,indexed))
    used,saved,picks = choose(descriptions,capacity,charge)
    selected = {keys[i] for i in picks}
    fixed = 0
    for i,(part,op,a,support,key,mode) in enumerate(queries):
        tick()
        n = len(partitions[part][1])
        if mode == 'skip':
            fixed += 1
        elif not support:
            fixed += n
        elif (part,support) in selected and 1+hits[i] < n:
            queries[i] = (part,op,a,support,key,'probe')
    baseline = fixed + sum(x[1] for x in descriptions)
    return queries, selected, dict(capacity=capacity,entries=used,
        baseline=baseline,execution_cost=baseline-saved,saved=saved,
        groups=tuple(descriptions),selected=picks,fixed=fixed,
        status='OPTIMAL_COMPLETE_LAYER_MODEL')


def execute(partitions, queries, selected, charge):
    """Yield candidate combinations, charging index work and skip/probes.

    Caller must charge each yielded combination before evaluating it.
    """
    indexes = {}
    def tick():
        if not charge():
            raise ProbeLimit
    for part,op,a,support,key,mode in queries:
        B = partitions[part][1]
        if mode == 'skip':
            tick()
            continue
        if mode == 'probe':
            group = part,support
            assert group in selected
            if group not in indexes:
                index = defaultdict(list)
                for b in B:
                    tick()
                    index[tuple(b[2][i] for i in support)].append(b)
                indexes[group] = index
            tick()
            B = indexes[group].get(key,())
        for b in B:
            yield op,a,b
