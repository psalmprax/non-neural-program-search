"""Break-even on repeated features with different target laws. Includes warmup costs."""
from time import perf_counter_ns
import json
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.row_memory import RowMemory
from scientia_x.witness_search import search, verify
from scientia_x.validated_archive import ValidatedArchive


def panel(seed, dimension=3, rows=16):
    rng = np.random.default_rng(seed)
    names = tuple('abcd'[:dimension])
    values = rng.integers(-12, 13, (rows, dimension))
    values[:3] = 0
    data = tuple(dict(zip(names, map(int, row))) for row in values)
    laws = {}
    for a in values.T:
        for b in values.T:
            for c in values.T:
                for v in (a*b+c, a*b-c, a-b*c, (a+b)*c, (a-b)*c):
                    ys = tuple(map(int, v))
                    laws.setdefault(ys, DiscoveryProblem('panel', names, data, ys))
    return list(laws.values())


def run(seed):
    tasks = panel(seed)[:48]
    bank = ValidatedArchive('family', 8)
    for p in panel(seed+400)[:12]:
        bank.learn(p, search(p).receipt)
    # Use one compiled CPU implementation for both input order and routed indexing.
    search(tasks[0], plan='cpu-O3', fuse=True)
    cache = RowMemory()
    start = perf_counter_ns()
    if not cache.prime(tasks[0]):
        raise ArithmeticError('panel does not fit')
    setup = perf_counter_ns()-start
    results = {k: [] for k in ('scalar', 'archive', 'panel', 'ordered')}
    checks = {k: 0 for k in results}
    for i, p in enumerate(tasks):
        expected = None
        names = list(results)
        for route in names[i%4:]+names[:i%4]:
            start = perf_counter_ns()
            if route == 'scalar':
                r = search(p, plan='cpu-O3', fuse=True).receipt
                survivors = verify(p, r)
            elif route == 'archive':
                _, out, survivors = bank.solve(p)
                r = out.receipt
            else:
                _, r, survivors = cache.solve(p, plan='cpu-O3', reorder=route=='ordered')
            results[route].append(perf_counter_ns()-start)
            checks[route] += r.checks
            # Independent audit outside timing, even for the warm route.
            if survivors != verify(p, r) or (expected is not None and survivors != expected):
                raise ArithmeticError('survivor mismatch')
            expected = survivors
    times = {k: (sum(v)+(setup if k in ('panel', 'ordered') else 0))/1e6 for k,v in results.items()}
    return dict(seed=seed, tasks=len(tasks), bytes=cache.bytes, setup_ms=setup/1e6,
                total_ms=times, checks=checks, ratio=times['scalar']/times['ordered'])


if __name__ == '__main__':
    print(json.dumps([run(i) for i in (312, 313, 314)], indent=2))
