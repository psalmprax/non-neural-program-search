"""Development-only factorial ablation on a separating integer grid."""
from itertools import combinations_with_replacement, product
from operator import add, sub, mul
import argparse
import json
import resource
import subprocess
import sys
import time

ROWS = tuple(product(range(-2, 3), repeat=2))
LEAVES = (('var', 0), ('var', 1), ('const', -1), ('const', 0), ('const', 1))
ARMS = {
    'raw_forward': (False, False, False),
    'dedup_forward': (True, False, False),
    'raw_inverse': (False, True, False),
    'dedup_inverse': (True, True, False),
    'raw_mul_first': (False, False, True),
    'dedup_mul_first': (True, False, True),
}
LIMITS = (1250, 2500, 3750, 5000, 7500, 12500, 25000)
OPS = {'add': add, 'sub': sub, 'mul': mul}


def column(expr):
    kind = expr[0]
    if kind == 'var':
        return tuple(row[expr[1]] for row in ROWS)
    if kind == 'const':
        return (expr[1],) * len(ROWS)
    return tuple(map(OPS[kind], column(expr[1]), column(expr[2])))


def normal(expr):
    """Independent exact coefficient expansion, used only for scoring."""
    kind = expr[0]
    if kind == 'var':
        return {(1, 0) if expr[1] == 0 else (0, 1): 1}
    if kind == 'const':
        return {(0, 0): expr[1]} if expr[1] else {}
    a, b = normal(expr[1]), normal(expr[2])
    out = {} if kind == 'mul' else a.copy()
    if kind == 'mul':
        for (i, j), c in a.items():
            for (k, l), d in b.items():
                key = (i+k, j+l)
                out[key] = out.get(key, 0) + c*d
    else:
        for key, c in b.items():
            out[key] = out.get(key, 0) + (c if kind == 'add' else -c)
    return {key: c for key, c in out.items() if c}


def targets():
    # Full syntactic grammar, independent of the search's pruning and order.
    layer3 = [(op, a, b) for op in OPS for a, b in product(LEAVES, repeat=2)]
    layer5 = [(op, a, b) for op in OPS for x, y in product(LEAVES, layer3)
              for a, b in ((x, y), (y, x))]
    by_normal = {}
    for expr in (*LEAVES, *layer3, *layer5):
        by_normal.setdefault(tuple(sorted(normal(expr).items())), expr)
    result = [(column(expr), expr) for expr in by_normal.values()]
    assert len(result) == len({v for v, _ in result}) == 112
    return result


def search(target, arm, limit):
    dedup, inverse, mul_first = ARMS[arm]
    if type(limit) is not int or limit < 1:
        raise ValueError('positive integer work limit required')
    if len(target) != len(ROWS) or any(type(v) is not int for v in target):
        raise ValueError('exact integer grid target required')
    work = evaluations = probes = duplicates = 0
    seen = set()
    leaves, pairs = [], []
    order = ('mul', 'add', 'sub', 'rsub') if mul_first else ('add', 'sub', 'rsub', 'mul')

    def result(expr, status):
        return dict(program=expr, status=status, work=work, evaluations=evaluations,
                    probes=probes, duplicates=duplicates)

    def consider(expr, values, size, layer=None):
        nonlocal work, evaluations, duplicates
        cost = size * len(ROWS)
        if work + cost > limit:
            return result(None, 'WORK_LIMIT')
        work += cost
        evaluations += 1
        if values == target:
            return result(expr, 'FIT')
        if layer is not None:
            if dedup and values in seen:
                duplicates += 1
            else:
                layer.append((expr, values))
                seen.add(values)
        return None

    for expr in LEAVES:
        if work + len(ROWS) > limit:
            return result(None, 'WORK_LIMIT')
        out = consider(expr, column(expr), 1, leaves)
        if out is not None:
            return out
    for op in order:
        if op == 'rsub':
            continue  # ordered subtraction already covers both directions
        operands = product(leaves, repeat=2) if op == 'sub' else combinations_with_replacement(leaves, 2)
        for (a, av), (b, bv) in operands:
            if work + 3*len(ROWS) > limit:
                return result(None, 'WORK_LIMIT')
            out = consider((op, a, b), tuple(map(OPS[op], av, bv)), 3, pairs)
            if out is not None:
                return out
    index = {}
    if inverse:
        for expr, values in pairs:
            index.setdefault(values, expr)
    for op in order:
        for a, av in leaves:
            if inverse and op != 'mul':
                cost = 3 * len(ROWS)
                if work + cost > limit:
                    return result(None, 'WORK_LIMIT')
                work += cost
                probes += 1
                required = tuple(map(sub, target, av)) if op == 'add' else (
                    tuple(map(sub, av, target)) if op == 'sub' else tuple(map(add, target, av)))
                b = index.get(required)
                if b is None:
                    continue
                if work + 5*len(ROWS) > limit:
                    return result(None, 'WORK_LIMIT')
                expr = ('sub', b, a) if op == 'rsub' else (op, a, b)
                # Independently re-evaluate the entire proposed AST.
                out = consider(expr, column(expr), 5)
                if out is not None:
                    return out
                raise AssertionError('exact inverse failed')
            else:
                for b, bv in pairs:
                    if work + 5*len(ROWS) > limit:
                        return result(None, 'WORK_LIMIT')
                    expr = ('sub', b, a) if op == 'rsub' else (op, a, b)
                    values = tuple(map(sub, bv, av)) if op == 'rsub' else tuple(map(OPS[op], av, bv))
                    out = consider(expr, values, 5)
                    if out is not None:
                        return out
    return result(None, 'NO_FIT')


def worker(arm, limit):
    cases = targets()
    records = []
    for i, (values, reference) in enumerate(cases):
        start = time.process_time_ns()
        found = search(values, arm, limit)
        elapsed = time.process_time_ns() - start
        expr = found.pop('program')
        verified = expr is not None and normal(expr) == normal(reference)
        assert expr is None or verified, (arm, i, expr, reference)
        assert found['work'] <= limit
        records.append(dict(case=i, verified=verified, search_cpu_ns=elapsed,
                            program=expr, reference=reference, **found))
    return dict(arm=arm, budget=limit, solved=sum(r['verified'] for r in records),
                search_cpu_ns=sum(r['search_cpu_ns'] for r in records),
                peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                total_work=sum(r['work'] for r in records), records=records)


def benchmark():
    results = []
    for limit in LIMITS:
        for arm in ARMS:
            p = subprocess.run([sys.executable, __file__, '--worker', arm, str(limit)],
                               capture_output=True, text=True, check=True, timeout=120)
            results.append(json.loads(p.stdout))
    return dict(protocol='RESIDUAL-ABLATION-001', cases=112, rows=len(ROWS),
                memory_cap_bytes=512*1024**2, worker_cpu_cap_seconds=90,
                scope='development integer grid, five AST nodes', results=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', nargs=2)
    args = parser.parse_args()
    if args.worker:
        resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
        resource.setrlimit(resource.RLIMIT_CPU, (90, 90))
        print(json.dumps(worker(args.worker[0], int(args.worker[1]))))
    else:
        print(json.dumps(benchmark(), indent=2))
