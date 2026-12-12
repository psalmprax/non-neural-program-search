"""Exact ordered one-index retention planning for complete continuation.

The cost model charges query setup, scans, builds, batch probes and hits.
Profiling and optimization are separately charged; physical costs differ.
"""
from collections import Counter
import hashlib
from pathlib import Path


class PlanLimit(RuntimeError):
    pass


def planner_id():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def optimal_schedule(queries, *, capacity, charge):
    """Each query is (group, entries, scan_count, hit_count).

    group=None means scan only; hit_count=None means impossible, skip for free
    after setup. A retained index may survive scans. Building evicts the old
    index. No prefetch, multiple indexes, reordering or first-fit objective.
    Return exact execution cost, with deterministic tie breaking.
    """
    if type(capacity) is not int or capacity < 0:
        raise ValueError('capacity')
    queries = tuple(queries)
    # All states can scan, so their scan-relative costs stay unchanged.
    # Only the current query's group can acquire a cheaper state. Track the
    # global best in O(1) instead of visiting every retained state each time.
    states = {None: (0, 0)}  # (relative cost, negative index-choice bit mask)
    best = (0, 0)
    baseline = forced = 0
    def tick():
        if not charge():
            raise PlanLimit('optimization budget')
    for i, (group, entries, scan, hits) in enumerate(queries):
        if type(entries) is not int or type(scan) is not int or entries < 0 or scan < 0:
            raise ValueError('query cost')
        if hits is not None and (type(hits) is not int or not 0 <= hits <= scan):
            raise ValueError('hit count')
        tick()
        bit = 1 << (len(queries)-1-i)
        baseline += 1
        if hits is None:
            forced |= bit
            continue
        baseline += scan
        if group is None or entries > capacity:
            continue
        delta = 1+hits-scan
        tick()
        candidate = (best[0]+entries+delta, best[1]-bit)
        old = states.get(group)
        if old is not None:
            tick()
            candidate = min(old, candidate, (old[0]+delta, old[1]-bit))
        states[group] = candidate
        best = min(best, candidate)
    mask = -best[1] | forced
    schedule = tuple('index' if mask & (1 << (len(queries)-1-i)) else 'scan'
                     for i in range(len(queries)))
    return baseline+best[0], schedule


def compile_schedule(session, rows, targets, size, *, capacity=4096, planning_cap=200000):
    """Profile exact union hit counts and solve the fixed-order retention model.

    Profiles are transient, not execution indexes. No solution is claimed if
    the profile or DP budget expires. Vector, histogram-entry, key and
    transition charges are separate from execution and checkpoint restore.
    """
    from . import resumable_catalog as rc
    from .continuation import key_for, checkpoint_identity
    from .cost_profiles import workload
    from .deep_residual import evaluate
    rows, targets, task = workload(rows, targets, size)
    if session.n != len(rows[0]) or session.ceiling != size-2:
        raise rc.CheckpointError('session grammar mismatch')
    if type(capacity) is not int or not 0 <= capacity <= 4096 or type(planning_cap) is not int or not 1 <= planning_cap <= 2000000:
        raise ValueError('planner configuration')
    work = 0
    def charge():
        nonlocal work
        if work >= planning_cap:
            return False
        work += 1
        return True
    def tick():
        if not charge():
            raise PlanLimit('profiling budget')
    try:
        layers = {}
        for s, layer in session._raw.items():
            layers[s] = []
            for e, p in layer:
                tick()
                layers[s].append(tuple(evaluate(e, r) for r in rows))
        queries = []
        for part, (A, B) in enumerate(rc.parts(layers, size)):
            profiles = {}
            for op in rc.OPS:
                for av in A:
                    tick()
                    support = tuple(range(len(rows))) if op != 'mul' else tuple(i for i, x in enumerate(av) if x)
                    keys = []
                    for target in targets:
                        tick()
                        key = key_for(op, av, target, support)
                        if key is not None:
                            keys.append(key)
                    n = len(B)
                    if not keys:
                        queries.append((None, n, n, None))
                        continue
                    if not support or n > capacity:
                        queries.append((None, n, n, 0))
                        continue
                    if support not in profiles:
                        profile = Counter()
                        for b in B:
                            tick()
                            profile[tuple(b[i] for i in support)] += 1
                        profiles[support] = profile
                    # Distinct projected keys refer to disjoint buckets.
                    hits = 0
                    for key in set(keys):
                        tick()
                        hits += profiles[support][key]
                    queries.append(((part, support), n, n, hits))
        cost, schedule = optimal_schedule(queries, capacity=capacity, charge=charge)
    except PlanLimit:
        return dict(status='PLANNING_LIMIT', planning_attempts=work, schedule=(), execution_cost=None)
    vectors = sum(map(len, layers.values()))
    return dict(status='OPTIMAL_ORDERED_ONE_INDEX_MODEL', planning_attempts=work,
                identity=checkpoint_identity(session, task, capacity), planner_id=planner_id(),
                task=task, capacity=capacity, schedule=schedule,
                execution_cost=cost+vectors, vectors=vectors)
