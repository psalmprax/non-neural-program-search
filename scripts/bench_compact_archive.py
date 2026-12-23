"""Compare compact automatic routing, uncompressed per-domain and pooled fits."""
import json
from scientia_x.compact_archive import Compact, LIMIT, route
from scientia_x.witness_archive import transitions
from scientia_x.witness_memory import Memory
from scientia_x.witness_search import search
from bench_retention import examples, evaluate


def sample(base, kind, count):
    if kind != 'dense':
        yield from examples(base, kind, count)
        return
    from bench_witness_search import task
    for i in range(count):
        p, _ = task(base+2*i, 'train')
        yield p, search(p, fuse=True).receipt


def one(seed):
    bank = Compact()
    shared = Memory.empty()
    reference, held, frozen = {}, {}, {}
    for j, (kind, count) in enumerate([('binary', 64), ('repository', 448), ('dense', 96)]):
        model = Memory.empty()
        offset = seed+3000*j
        for p, r in sample(offset, kind, count):
            if bank.learn(p, r) is not None:
                raise ArithmeticError('unexpected eviction')
            for args in transitions(p, r):
                model.observe(*args)
                shared.observe(*args)
        reference[kind] = model
        held[kind] = list(sample(offset+1000, kind, 32))
        if not all(route(task) == route(p) for task, _ in held[kind]):
            raise ValueError('mixed test routes')
        frozen[kind] = bank.read(p).snapshot()
    raw, pin = bank.snapshot()
    restored = Compact.load(raw, pin)
    result = {}
    for kind, problems in held.items():
        first = problems[0][0]
        compact = restored.read(first)
        if frozen[kind] != compact.snapshot():
            raise ArithmeticError('checkpoint interference')
        result[kind] = dict(route=route(first), compact=evaluate(problems, compact),
                            full=evaluate(problems, reference[kind]), pooled=evaluate(problems, shared))
    return dict(seed=seed, bytes=len(raw), full_bytes=3*LIMIT, one_model_bytes=LIMIT,
                digest=pin, results=result, retained=True)


if __name__ == '__main__':
    print(json.dumps([one(s) for s in (1120000, 1140000, 1160000)], indent=2, allow_nan=False))
