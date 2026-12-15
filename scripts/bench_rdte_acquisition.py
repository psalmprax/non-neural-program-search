"""Matched development-only acquisition profile for increments 17/18.

Compare exact historical synthesis modules with the current module, holding
all production dependencies constant. Never infer physical memory or speed
from arithmetic costs. No independent generalization claim.
"""
from hashlib import sha1
from itertools import product
from random import Random
from statistics import median
from subprocess import check_output
from time import perf_counter_ns, process_time_ns
from types import ModuleType
import gc
import json
import platform
import tracemalloc

from scientia_x import rdte_residual_algebra as current
from scientia_x.reasoning_graph import node
from scientia_x._rational_kernel import MAX_OPS

PATH = 'src/scientia_x/rdte_residual_algebra.py'
HISTORY = (
    ('before_dedup', 'e4dc6bd353fa95112865795b716035c3732d76a6', 'c2145ae6da029c5e8ce88292ac7c3e152249b6a7'),
    ('before_streaming', '66d335a7cfc758a136da6d9287e95a57b8f33dd7', 'fe8ec814030d5650c4952810de97dad7dac33e4d'),
)
REPEATS = 3
SOLVED = {'EXACT_COMPRESSED_REPAIR', 'EXACT_NO_COST_GAIN'}


def git(*args):
    return check_output(['git', *args])


def load_historical(name, revision, expected_blob):
    # Fail rather than compare against a changed dependency environment.
    changed = git('diff', '--name-only', revision, 'HEAD', '--', 'src').decode().splitlines()
    if any(p != PATH and not p.startswith('src/test_') for p in changed):
        raise RuntimeError('historical dependency mismatch: ' + revision)
    if git('diff', '--name-only', 'HEAD', '--', 'src').strip():
        raise RuntimeError('dirty production/test source tree')
    source = git('show', revision + ':' + PATH)
    blob = sha1(b'blob ' + str(len(source)).encode() + b'\0' + source).hexdigest()
    if blob != expected_blob:
        raise RuntimeError('unexpected historical source blob')
    # Only the two fixed, committed historical modules are loaded. Their
    # relative imports resolve to the same installed production dependencies.
    module = ModuleType('scientia_x._profile_' + name)
    module.__package__ = 'scientia_x'
    exec(compile(source, revision + ':' + PATH, 'exec'), module.__dict__)
    return module


def cases():
    # Fixed constructed controls: powers, signed sparse, separable and mixed
    # multivariate polynomials. Not a held-out or representative scientific set.
    yield 'power_duplicate', 1, [[[2], '1']]
    yield 'power_binary', 1, [[[6], '1']]
    yield 'power_mixed', 1, [[[k], '1' if k % 2 else '-2/3'] for k in range(1, 7)]
    yield 'signed_sparse', 2, [[[0, 0], '-2'], [[0, 3], '1'], [[2, 1], '2/3'], [[3, 0], '-1']]
    yield 'separable', 2, [[[i, j], str((i+1)*(j+1))] for i, j in product(range(3), repeat=2)]
    rng = Random(17018)
    for d in (2, 3, 4):
        basis = [e for e in product(range(3), repeat=d) if 0 < sum(e) <= 4]
        for trial in range(2):
            terms = [[list(e), str(rng.choice((-2, -1, 1, 2)))]
                     for e in sorted(rng.sample(basis, min(8, len(basis))))]
            yield f'mixed_{d}_{trial}', d, terms


def acquire(module, claim, limit):
    return module.synthesize(claim, search='dag_portfolio', independent=True,
                             independent_grid_mode='auto', max_ops=limit)


def signature(result):
    # All receipts and selected proof inputs must be identical for mutually
    # solved cases; only synthesis metering is allowed to change.
    return {k: v for k, v in result.items() if k != 'work'}


def validate(result, limit):
    if not 0 <= result['work'] <= limit:
        raise AssertionError('work budget violated')
    if result['status'] in SOLVED:
        if result['costs'][1] > result['costs'][0]:
            raise AssertionError('baseline regressed')
        if len(result['independent_grid']) != 2 or any(
                r['status'] != 'EXACT_GRID_PROOF' for r in result['independent_grid']):
            raise AssertionError('independent proof missing')
    elif 'programs' in result:
        raise AssertionError('unresolved synthesis returned executable')


def profile(arms, claim, limit):
    rows = {name: {'wall_ns': [], 'cpu_ns': [], 'python_peak_bytes': []}
            for name in arms}
    results = {name: acquire(module, claim, limit) for name, module in arms.items()}
    for result in results.values():
        validate(result, limit)
    names = list(arms)
    # Rotate ordering to reduce systematic run-order bias. Timing and allocation
    # measurements are separate; tracemalloc is off during timed acquisition.
    for i in range(REPEATS):
        for name in names[i:] + names[:i]:
            module = arms[name]
            gc.collect()
            start, cpu = perf_counter_ns(), process_time_ns()
            result = acquire(module, claim, limit)
            wall_ns, cpu_ns = perf_counter_ns()-start, process_time_ns()-cpu
            if result != results[name]:
                raise AssertionError('nondeterministic synthesis')
            rows[name]['wall_ns'].append(wall_ns)
            rows[name]['cpu_ns'].append(cpu_ns)
            del result
            gc.collect()
            tracemalloc.start()
            try:
                result = acquire(module, claim, limit)
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            if result != results[name]:
                raise AssertionError('instrumentation changed result')
            rows[name]['python_peak_bytes'].append(peak)
            del result
    for name, result in results.items():
        rows[name].update(status=result['status'], work=result['work'],
                          costs=result.get('costs'))
        rows[name]['median'] = {k: median(rows[name][k])
                                for k in ('wall_ns', 'cpu_ns', 'python_peak_bytes')}
    for a, b in (('before_dedup', 'before_streaming'),
                 ('before_streaming', 'current'), ('before_dedup', 'current')):
        if results[a]['status'] in SOLVED and results[b]['status'] in SOLVED:
            if signature(results[a]) != signature(results[b]):
                raise AssertionError('mutually solved receipt mismatch: ' + a + '/' + b)
    # Increment 18 changes retention only, not outcomes or charges.
    if results['before_streaming'] != results['current']:
        raise AssertionError('streaming changed full synthesis receipt')
    return rows


def run():
    arms = {name: load_historical(name, rev, blob) for name, rev, blob in HISTORY}
    arms['current'] = current
    rows = []
    for name, d, terms in cases():
        claim = node('claim', dict(dimension=d, left=terms, right=[]))
        rows.append(dict(case=name, dimension=d, limit=MAX_OPS,
                         terms=terms, arms=profile(arms, claim, MAX_OPS)))
        # Metered budget sensitivity is checked without noisy timing repeats.
        for limit in (100, 1000):
            results = {key: acquire(module, claim, limit) for key, module in arms.items()}
            for result in results.values():
                validate(result, limit)
            if results['before_streaming'] != results['current']:
                raise AssertionError('streaming changed bounded receipt')
            rows.append(dict(case=name, dimension=d, limit=limit,
                             terms=terms, arms={key: dict(status=r['status'], work=r['work'],
                                                         costs=r.get('costs'))
                                                for key, r in results.items()}))
    return dict(schema='rdte-acquisition-profile-v1', python=platform.python_version(),
                platform=platform.platform(), head=git('rev-parse', 'HEAD').decode().strip(),
                historical=[dict(arm=n, revision=r, blob=b) for n, r, b in HISTORY],
                repeats=REPEATS, scope='constructed development controls; Python allocations, not RSS',
                cases=rows)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, indent=2))
