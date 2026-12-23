"""Replay a domain before and after a long, verified stream from another domain."""
import json
import numpy as np
from bench_witness_search import task
from scientia_x.witness_archive import Archive, transitions
from scientia_x.witness_memory import Memory, transition
from scientia_x.witness_search import search, verify


def examples(base, split, count):
    for i in range(count):
        problem, _ = task(base+i, split)
        yield problem, search(problem, fuse=True).receipt


def evaluate(held, memory):
    checks, errors = [], []
    for p, r in held:
        result = search(p, policy="predict", memory=memory, fuse=True)
        if verify(p, result.receipt) != verify(p, r):
            raise ArithmeticError("changed survivor set")
        checks.append(result.receipt.checks)
        for key, before, after in transitions(p, r):
            errors.append(np.square(memory.predict(key)[:4] - transition(before, after)).mean())
    return dict(checks=sum(checks), mse=float(np.mean(errors)), writes=memory.writes)


def trial(seed):
    bank = Archive(2)
    for p, r in examples(seed, 'binary', 64):
        bank.learn('binary', p, r)
    held = list(examples(seed+1000, 'binary', 48))
    frozen = bank.read('binary')
    shared = frozen.fork()
    before = evaluate(held, frozen)
    stream_checks = 0
    for p, r in examples(seed+2000, 'repository', 448):
        stream_checks += r.checks
        bank.learn('repository', p, r)
        for args in transitions(p, r):
            shared.observe(*args)
    raw, pin = bank.snapshot()
    restored = Archive.restore(raw, expected_digest=pin)
    recalled = restored.read('binary')
    after = evaluate(held, recalled)
    if after != before or recalled.snapshot() != frozen.snapshot():
        raise ArithmeticError("isolated model changed")
    new_held = list(examples(seed+3000, 'repository', 48))
    return dict(seed=seed, intervening_writes=shared.writes-frozen.writes,
                intervening_checks=stream_checks, bytes=len(raw), digest=pin,
                binary=dict(before=before, routed=after, pooled=evaluate(held, shared),
                            cold=evaluate(held, Memory.empty())),
                repository=dict(routed=evaluate(new_held, restored.read('repository')),
                                pooled=evaluate(new_held, shared), cold=evaluate(new_held, Memory.empty())))


if __name__ == '__main__':
    print(json.dumps([trial(i) for i in (780000, 790000, 800000)], indent=2, allow_nan=False))
