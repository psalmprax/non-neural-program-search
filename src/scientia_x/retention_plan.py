"""Exact ordered one-index retention planning for complete continuation.

The cost model charges query setup, scans, builds, batch probes and hits.
Profiling and optimization are separately charged; physical costs differ.
"""
from collections import defaultdict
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
    states = {None: (0, ())}
    for group, entries, scan, hits in queries:
        if type(entries) is not int or type(scan) is not int or entries < 0 or scan < 0:
            raise ValueError('query cost')
        if hits is not None and (type(hits) is not int or not 0 <= hits <= scan):
            raise ValueError('hit count')
        nxt = {}
        def offer(state, value):
            if not charge():
                raise PlanLimit('optimization budget')
            old = nxt.get(state)
            if old is None or value < old:
                nxt[state] = value
        for retained, (cost, path) in states.items():
            if hits is None:
                offer(retained, (cost + 1, path + ('index',)))
                continue
            offer(retained, (cost + 1 + scan, path + ('scan',)))
            if group is not None and entries <= capacity:
                build = 0 if retained == group else entries
                offer(group, (cost + 2 + build + hits, path + ('index',)))
        states = nxt
    return min(states.values())


def compile_schedule(session, rows, targets, size, *, capacity=4096, planning_cap=200000):
    """Profile exact union hit counts and solve the fixed-order retention model.

    Profiles are transient, not execution indexes. No solution is claimed if
    the profile or DP budget expires. Vector, histogram-entry, key, hit and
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
                        profile = defaultdict(list)
                        for j, b in enumerate(B):
                            tick()
                            profile[tuple(b[i] for i in support)].append(j)
                        profiles[support] = profile
                    hits = set()
                    for key in set(keys):
                        tick()
                        for j in profiles[support].get(key, ()):
                            tick()
                            hits.add(j)
                    queries.append(((part, support), n, n, len(hits)))
        cost, schedule = optimal_schedule(queries, capacity=capacity, charge=charge)
    except PlanLimit:
        return dict(status='PLANNING_LIMIT', planning_attempts=work, schedule=(), execution_cost=None)
    vectors = sum(map(len, layers.values()))
    return dict(status='OPTIMAL_ORDERED_ONE_INDEX_MODEL', planning_attempts=work,
                identity=checkpoint_identity(session, task, capacity), planner_id=planner_id(),
                task=task, capacity=capacity, schedule=schedule,
                execution_cost=cost+vectors, vectors=vectors)
