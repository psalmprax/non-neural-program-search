"""Matched one-shot worker benchmark on development-only synthetic tasks.

The same structured requests go through the trusted legacy guard and the
fresh interpreter. No callback serialization, no pool reuse, no holdout
labels in requests. This measures whole-request cost, not pure import time.
"""
import argparse
from hashlib import sha256
import io
import json
from math import sin
import os
from random import Random
from statistics import median
import sys
import time

# Set library limits before importing SCIENTIA-X/numerical dependencies.
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
             'NUMEXPR_NUM_THREADS', 'NUMEXPR_MAX_THREADS', 'BLIS_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS'):
    os.environ[name] = '1'

import numpy  # Match the original benchmark's preloaded legacy parent.

from scientia_x import api, DiscoveryBudget, DiscoveryProblem, Evidence, rdte
from scientia_x._fork_guard import single_native_task
from scientia_x._structured_transport import _write_request, run_request
from scientia_x.isolation import IsolationError, run_isolated
from scientia_x.portfolio import DiscoveryPortfolio

BUDGET = DiscoveryBudget(max_queries=0, max_seconds=10, cpu_seconds=8,
                         memory_bytes=4*1024**3)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                             allow_nan=False).encode()).hexdigest()


def request_digest(request):
    # The structured request is a shallow frozen view, not plain JSON.
    # Preserve the old canonical decoded-wire digest outside measured calls.
    output = io.BytesIO()
    _write_request(request, output, time.monotonic()+BUDGET.max_seconds,
                   normalize_mappings=True)
    return digest(json.load(output))


def fixtures():
    names = ('x', 'z')
    def exact(tag, points):
        rows = tuple(dict(zip(names, p)) for p in points)
        return DiscoveryProblem(tag, names, rows, tuple(x*x+z*z for x,z in points))
    x,z = (('var', n) for n in names)
    train = exact('exact-dev', rdte.design(2))
    evidence = Evidence(exact('exact-check', ((-5,6),(0,7),(4,-4),(7,0),(3,5))),
                        reference=('add', ('mul', x, x), ('mul', z, z)))
    yield 'rdte', train, evidence, {}

    rng = Random(82)
    def numerical(tag, n):
        rows = tuple({'x': rng.uniform(-2,2)} for _ in range(n))
        return DiscoveryProblem(tag, ('x',), rows, tuple(sin(r['x']**2) for r in rows))
    yield 'science', numerical('numeric-dev',48), Evidence(
        numerical('numeric-check',16), tolerance=1e-8), {'folds':3}


def invoke(arm, request):
    metrics = {}
    start = time.monotonic()
    try:
        if arm == 'legacy':
            # run_isolated still checks its native-thread contract. Never
            # force an unsafe fork to obtain a comparison.
            value = run_isolated(api._structured_dispatch, request['operation'],
                                 request['data'], timeout=BUDGET.max_seconds,
                                 memory_bytes=BUDGET.memory_bytes,
                                 cpu_seconds=BUDGET.cpu_seconds,
                                 output_bytes=BUDGET.output_bytes, metrics=metrics)
        else:
            value = run_request(request, deadline=start+BUDGET.max_seconds,
                                memory_bytes=BUDGET.memory_bytes,
                                cpu_seconds=BUDGET.cpu_seconds,
                                output_bytes=BUDGET.output_bytes, metrics=metrics,
                                normalize_mappings=True)
    except IsolationError as exc:
        if arm == 'legacy' and exc.status == 'UNSUPPORTED':
            return None, dict(status=exc.status)
        raise
    return value, dict(status='OK', wall_us=int((time.monotonic()-start)*1e6),
                       receipt=digest(value), **metrics)


def measure(strategy, operation, request, repeats):
    samples = {'legacy': [], 'fresh': []}
    expected = None
    outcome = None
    for i in range(repeats):
        # Alternate order to limit systematic scheduling/warmup bias.
        for arm in (('legacy','fresh') if i%2 == 0 else ('fresh','legacy')):
            value, row = invoke(arm, request)
            samples[arm].append(row)
            if value is not None:
                if expected is not None and value != expected:
                    raise RuntimeError(f'{strategy} {operation}: receipt mismatch')
                expected, outcome = value, value
    if outcome is None:
        raise RuntimeError('no worker result')
    profile = {}
    for arm, rows in samples.items():
        valid = [r for r in rows if r['status'] == 'OK']
        profile[arm] = dict(completed=len(valid), attempts=len(rows),
                            median_wall_us=median(r['wall_us'] for r in valid) if valid else None,
                            median_cpu_us=median(r['cpu_us'] for r in valid) if valid else None,
                            max_peak_kib=max((r['peak_kib'] for r in valid), default=None))
    return outcome, dict(strategy=strategy, operation=operation,
                         request_digest=request_digest(request), receipt=digest(outcome),
                         samples=samples, profile=profile)


def run(repeats):
    baseline_eligible = single_native_task()
    reports = []
    for strategy, train, evidence, options in fixtures():
        inputs, _, _ = api._splits(train, evidence)
        args = (train, inputs, BUDGET, strategy, options, DiscoveryPortfolio(),
                None, None, None, None, bytearray(1))
        request = api._structured_request(api._propose, args)
        if 'train_y' in request['data']['inputs']:
            raise RuntimeError('reserved labels leaked')
        proposed, profile = measure(strategy, 'propose', request, repeats)
        if proposed['status'] != 'CANDIDATE':
            raise RuntimeError(f'{strategy}: unexpected proposal status')
        reports.append(profile)
        args = (train, inputs, None, evidence.alpha, evidence.reference,
                proposed['candidate'], [], BUDGET, options, None, None)
        request = api._structured_request(api._verify, args)
        checked, profile = measure(strategy, 'verify', request, repeats)
        if checked['status'] != 'CHECKED' or len(checked['predictions']) != len(evidence.holdout.train_y):
            raise RuntimeError(f'{strategy}: verification incomplete')
        if max(abs(p-y) for p,y in zip(checked['predictions'], evidence.holdout.train_y)) > evidence.tolerance:
            raise RuntimeError(f'{strategy}: development prediction mismatch')
        if strategy == 'rdte' and not checked['proof']:
            raise RuntimeError('missing exact reference proof')
        reports.append(profile)
    return dict(schema=1, repeats=repeats, python=sys.version.split()[0],
                legacy_eligible_at_start=baseline_eligible, rows=reports,
                legacy_parent_numpy_preloaded='numpy' in sys.modules,
                limits=dict(wall_s=BUDGET.max_seconds, cpu_s=BUDGET.cpu_seconds,
                            address_space_bytes=BUDGET.memory_bytes),
                limitations='Synthetic development-only; whole request including startup, not pure startup or general speedup.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repeats', type=int, default=5, choices=range(1,11))
    args = p.parse_args()
    print(json.dumps(run(args.repeats), indent=2, allow_nan=False))
