"""Same-schema interference, protected return and pooled fallback after reload."""
import json
from time import perf_counter
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.validated_archive import ValidatedArchive
from scientia_x.compact_archive import Compact
from scientia_x.witness_search import search, verify
from scientia_x.witness_archive import transitions
from scientia_x.witness_memory import Memory


def stream(seed, shifted=False):
    rng = np.random.default_rng(seed)
    def sample(k):
        a = rng.integers(-5, 6, 8).tolist()
        xs = tuple(dict(x=x, y=y) for x in a for y in (-2, 2))
        if shifted:
            xs = tuple(dict(x=int(x), y=int(y)) for x, y in rng.integers(-8, 9, (15, 2)))
        ys = tuple((w['x'], w['y'], -w['x'], -w['y'], w['x']*w['y'], w['x']**2)[k] for w in xs)
        return DiscoveryProblem('public', ('x', 'y'), xs, ys, target_name='z')
    bank, old, baseline = ValidatedArchive('synthetic', capacity=8 if shifted else 2), Compact(), Memory.empty()
    evictions = 0
    kinds = 6 if shifted else 5
    schedules = [list(range(kinds)) for _ in range(25)] if shifted else [[k]*12 for k in range(kinds)]
    for i, batch in enumerate(schedules):
        for k in batch:
            p = sample(k)
            r = search(p, fuse=True).receipt
            evictions += bank.learn(p, r) is not None
            old.learn(p, r)
            for args in transitions(p, r):
                baseline.observe(*args)
        if i == 0:
            bank.protect(p)
    raw, pin = bank.snapshot()
    restored = bank.load(raw, pin, project='synthetic')
    held = [sample(k) for k in range(kinds) for _ in range(8)]
    reference = [verify(p, search(p).receipt) for p in held]
    report = {}
    for name, read in [('pooled', lambda p: baseline), ('schema', old.read), ('routed', restored.read)]:
        start = perf_counter()
        checks = []
        for p, expected in zip(held, reference):
            r = search(p, policy='predict', memory=read(p), fuse=True).receipt
            if verify(p, r) != expected:
                raise ArithmeticError('different survivors')
            checks.append(r.checks)
        report[name] = dict(seconds=perf_counter()-start, checks=sum(checks), first_family=sum(checks[:8]))
    return dict(seed=seed, bytes=len(raw), tasks=len(held), evictions=evictions,
                specialist_reads=sum(restored.select(p)[0]=='specialist' for p in held), results=report)


if __name__ == '__main__':
    import sys
    shifted = '--interleaved' in sys.argv
    print(json.dumps([stream(s, shifted) for s in ((2611, 2612, 2613) if shifted else (804, 805, 806))], indent=2))
