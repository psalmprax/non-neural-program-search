"""Matched development-only acquisition profile for increments 17/18.

Compare exact historical synthesis modules with the current module, holding
all production dependencies constant. Never infer physical memory or speed
from arithmetic costs. No independent generalization claim.
"""
from hashlib import sha1, sha256
from itertools import product
from random import Random
from statistics import median
from subprocess import check_output
from time import perf_counter_ns, process_time_ns
from types import ModuleType
import gc
import json
import platform
import sys
import tracemalloc

from scientia_x import rdte_residual_algebra as current
from scientia_x.reasoning_graph import node
from scientia_x._rational_kernel import MAX_OPS, Budget, _snapshot
from scientia_x.computational_dag import compile_dag, verify
from scientia_x.dag_grid_verifier import verify_grid
from scientia_x.obstruction_reasoning import diagnose
from scientia_x.reasoning_graph import audit

PATH = 'src/scientia_x/rdte_residual_algebra.py'
HISTORY = (
    ('before_dedup', 'e4dc6bd353fa95112865795b716035c3732d76a6', 'c2145ae6da029c5e8ce88292ac7c3e152249b6a7'),
    ('before_streaming', '66d335a7cfc758a136da6d9287e95a57b8f33dd7', 'fe8ec814030d5650c4952810de97dad7dac33e4d'),
)
REPEATS = 3
RSS_PILOT_CASES = ('power_duplicate', 'separable', 'mixed_4_1')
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


def acquire(module, claim, limit, *, mode='dag_portfolio'):
    return module.synthesize(claim, search=mode, independent=True,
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


def receipt_digest(result):
    payload = json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return sha256(payload.encode('utf-8')).hexdigest()


def all_arms():
    arms = {name: load_historical(name, rev, blob) for name, rev, blob in HISTORY}
    arms['current'] = current
    return arms


def linux_memory_bytes():
    counters = {}
    with open('/proc/self/status', encoding='ascii') as status:
        for line in status:
            field, _, value = line.partition(':')
            if field in ('VmRSS', 'VmHWM'):
                count, unit = value.split()
                if unit != 'kB' or int(count) <= 0:
                    raise RuntimeError('invalid Linux RSS counter: ' + line.strip())
                counters[field] = int(count) * 1024
    if counters.keys() != {'VmRSS', 'VmHWM'}:
        raise RuntimeError('Linux RSS counters unavailable')
    return counters


def rss_worker(case_name, arm_name):
    if case_name not in RSS_PILOT_CASES:
        raise ValueError('unknown RSS pilot case: ' + case_name)
    _, dimension, terms = next(case for case in cases() if case[0] == case_name)
    # Load all three arms before measuring, even though only one executes.
    arms = all_arms()
    claim = node('claim', dict(dimension=dimension, left=terms, right=[]))
    gc.collect()
    before = linux_memory_bytes()
    result = acquire(arms[arm_name], claim, MAX_OPS)
    after = linux_memory_bytes()
    validate(result, MAX_OPS)
    if after['VmHWM'] < before['VmHWM']:
        raise RuntimeError('Linux RSS high-water mark went backwards')
    return dict(pre_request_rss_bytes=before['VmRSS'],
                pre_request_high_water_bytes=before['VmHWM'],
                through_request_high_water_bytes=after['VmHWM'],
                receipt_sha256=receipt_digest(result))


def start_rss_worker(case, arm):
    output = check_output([sys.executable, __file__, '--rss-worker', case, arm], timeout=30)
    return json.loads(output)


def fresh_process_rss(rows, worker=start_rss_worker):
    if sys.platform != 'linux':
        return dict(status='UNSUPPORTED_PLATFORM', platform=sys.platform)
    timed = {row['case']: row['arms'] for row in rows if row['limit'] == MAX_OPS}
    pilot = {}
    for case in RSS_PILOT_CASES:
        reference = timed[case]
        names = list(reference)
        samples = {name: [] for name in names}
        for i in range(REPEATS):
            for name in names[i:] + names[:i]:
                sample = worker(case, name)
                if sample['receipt_sha256'] != reference[name]['receipt_sha256']:
                    raise AssertionError('RSS worker changed the in-process synthesis receipt')
                samples[name].append(sample)
        pilot[case] = {
            name: dict(samples=samples[name],
                       median_through_request_high_water_bytes=median(
                           s['through_request_high_water_bytes'] for s in samples[name]))
            for name in names
        }
    return dict(status='MEASURED', repeats=REPEATS, cases=pilot,
                scope='Linux child-process VmHWM through acquisition; includes startup and imports; not differential or production RSS')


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
                          costs=result.get('costs'), receipt_sha256=receipt_digest(result))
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


def expanded_cse(claim, limit):
    """Benchmark-only expanded linear hash-consed DAG, with no factor search."""
    budget = Budget(limit)
    if limit < 2:
        return dict(status='UNRESOLVED_BUDGET', work=0)
    claim = _snapshot(claim)
    original = diagnose(claim, max_ops=limit//2)
    budget.charge(original['work'])
    result = dict(status='UNRESOLVED', original=original, stop='diagnosis')
    try:
        if original['repair_status'] != 'EXACT_PROOF':
            return result
        residual = original['residual']
        dimension = claim['payload']['dimension']

        def metered(step, action, field='work'):
            result['stop'] = step
            remaining = budget.limit-budget.used
            if remaining < 1:
                raise ArithmeticError('work budget exhausted')
            reply = action(remaining)
            budget.charge(reply[field])
            return reply

        compiled = metered('compile', lambda cap: compile_dag(
            residual, dimension=dimension, max_ops=cap))
        if compiled['status'] != 'COMPILED':
            return result
        program, pin = compiled['program'], compiled['program_pin']
        checked = metered('primary_proof', lambda cap: verify(
            program, residual, dimension=dimension, expected_pin=pin, max_ops=cap))
        if checked['status'] != 'EXACT_PROOF':
            return result
        cost = checked['arithmetic_cost']
        # The original experiment checks reference and selected slots even
        # when equal; preserve both proof checks and charge both to the cap.
        grids = []
        for _ in range(2):
            grid = metered('grid_proof', lambda cap: verify_grid(
                program, residual, pin, max_work=cap, grid_mode='auto'))
            if grid['status'] != 'EXACT_GRID_PROOF' or grid['arithmetic_cost'] != cost:
                return result
            grids.append(grid)
        corrected = node('claim', dict(dimension=dimension, left=claim['payload']['left'],
                         right=['add', claim['payload']['right'], residual]))
        proof = node('identity', {}, [corrected['id']])
        replay = metered('correction_audit', lambda cap: audit([corrected, proof], max_ops=cap))
        if replay['statuses'].get(proof['id']) != 'EXACT_PROOF':
            return result
        result.update(status='EXACT_NO_COST_GAIN', stop=None, costs=[cost, cost],
                      programs=[dict(program=program, pin=pin)]*2, independent_grid=grids,
                      repair_nodes=[corrected, proof])
        return result
    except (ValueError, ArithmeticError):
        return result
    finally:
        result['work'] = budget.used


def matched_outcome(baseline, portfolio):
    if baseline.get('original') != portfolio.get('original'):
        raise AssertionError('matched modes changed the input residual receipt')
    if baseline['status'] in SOLVED and portfolio['status'] in SOLVED:
        if baseline['costs'][0] != portfolio['costs'][0]:
            raise AssertionError('matched modes changed the expanded linear DAG cost')
        delta = portfolio['costs'][1] - baseline['costs'][1]
        comparison = 'portfolio_lower' if delta < 0 else 'baseline_lower' if delta > 0 else 'tie'
    elif baseline['status'] in SOLVED:
        comparison, delta = 'baseline_only_solved', None
    elif portfolio['status'] in SOLVED:
        comparison, delta = 'portfolio_only_solved', None
    else:
        comparison, delta = 'neither_solved', None
    return dict(result=comparison, selected_cost_delta=delta)


def conventional_pair(module, claim, limit):
    # All arms use the same hash-consing DAG compiler, proof engines, and
    # total budget. Both conventional arms are internal development controls.
    arms = dict(factor=acquire(module, claim, limit, mode='factor'),
                dag_portfolio=acquire(module, claim, limit, mode='dag_portfolio'),
                expanded_cse=expanded_cse(claim, limit))
    for result in arms.values():
        validate(result, limit)
    factor = matched_outcome(arms['factor'], arms['dag_portfolio'])
    factor['result'] = factor['result'].replace('baseline_', 'factor_')
    expanded = matched_outcome(arms['expanded_cse'], arms['dag_portfolio'])
    return dict(**factor, expanded_cse_vs_portfolio=expanded,
                arms={name: dict(status=r['status'], costs=r.get('costs'), work=r['work'],
                                 stop=r.get('stop'), receipt_sha256=receipt_digest(r))
                      for name, r in arms.items()})


def conventional_baseline_pilot(module):
    # Predeclared coverage uses all original constructed fixtures, at all
    # original work caps, including negative/abstention results.
    pairs = []
    counts = dict.fromkeys(('portfolio_lower', 'factor_lower', 'tie', 'factor_only_solved',
                           'portfolio_only_solved', 'neither_solved'), 0)
    expanded_counts = dict.fromkeys(('portfolio_lower', 'baseline_lower', 'tie',
                                    'baseline_only_solved', 'portfolio_only_solved', 'neither_solved'), 0)
    for name, dimension, terms in cases():
        claim = node('claim', dict(dimension=dimension, left=terms, right=[]))
        for limit in (100, 1000, MAX_OPS):
            pair = conventional_pair(module, claim, limit)
            pairs.append(dict(case=name, dimension=dimension, terms=terms, limit=limit, **pair))
            counts[pair['result']] += 1
            expanded_counts[pair['expanded_cse_vs_portfolio']['result']] += 1
    return dict(scope='constructed development controls; internal monomial factorization and expanded linear hash-consing; no external or held-out claim',
                counts=counts, expanded_cse_counts=expanded_counts, pairs=pairs)


def run():
    arms = all_arms()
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
                repeats=REPEATS, scope='constructed development controls; in-process timings and Python allocation peaks',
                cases=rows, fresh_process_rss_pilot=fresh_process_rss(rows),
                conventional_baseline_pilot=conventional_baseline_pilot(current))


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--rss-worker':
        print(json.dumps(rss_worker(*sys.argv[2:]), sort_keys=True))
    elif sys.argv[1:] == ['--current-only']:
        if git('diff', '--name-only', 'HEAD', '--', 'src').strip():
            raise RuntimeError('dirty production/test source tree')
        print(json.dumps(dict(schema='rdte-current-comparison-v1',
                              head=git('rev-parse', 'HEAD').decode().strip(),
                              conventional_baseline_pilot=conventional_baseline_pilot(current)),
                         sort_keys=True, indent=2))
    elif len(sys.argv) == 1:
        print(json.dumps(run(), sort_keys=True, indent=2))
    else:
        raise SystemExit('usage: bench_rdte_acquisition.py [--current-only]')
