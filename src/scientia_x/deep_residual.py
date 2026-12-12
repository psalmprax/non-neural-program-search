"""Bounded exact polynomial synthesis; research harness, not a production verdict."""
from collections import defaultdict
from fractions import Fraction
from .multiplicative_index import MultiplicativeIndex, ProbeLimit
from .global_residual_plan import make_plan, execute

OPS = ('add', 'sub', 'mul')


def combine(a, b, op):
    out = {} if op == 'mul' else dict(a)
    if op == 'mul':
        for p, c in a:
            for q, d in b:
                k = tuple(x+y for x, y in zip(p, q))
                out[k] = out.get(k, 0) + c*d
    else:
        for p, c in b:
            out[p] = out.get(p, 0) + (c if op == 'add' else -c)
    return tuple(sorted((p, c) for p, c in out.items() if c))


def normal(expr, n):
    if expr[0] == 'var':
        return ((tuple(int(i == expr[1]) for i in range(n)), 1),)
    if expr[0] == 'const':
        return (((0,)*n, expr[1]),) if expr[1] else ()
    return combine(normal(expr[1], n), normal(expr[2], n), expr[0])


def evaluate(expr, row):
    op = expr[0]
    if op == 'var':
        return row[expr[1]]
    if op == 'const':
        return expr[1]
    a, b = evaluate(expr[1], row), evaluate(expr[2], row)
    return a+b if op == 'add' else a-b if op == 'sub' else a*b


def vector(a, b, op):
    if op == 'add':
        return tuple(x+y for x,y in zip(a,b))
    if op == 'sub':
        return tuple(x-y for x,y in zip(a,b))
    return tuple(x*y for x,y in zip(a,b))


def _bounded(x, limit):
    return (type(x) in (int, Fraction) and abs(x) <= limit
            and Fraction(x).numerator.bit_length() <= 80
            and Fraction(x).denominator.bit_length() <= 80)


def search(rows, target, *, max_nodes, cap, inverse, first=False, tolerance=0,
           inverse_multiply=False, adaptive_multiply=False, global_plan=False, index_capacity=4096):
    """Enumerate minimal exact polynomial representatives lazily by AST size.

    A complete inverse run enumerates all compatible polynomials, not all
    incompatible final-layer polynomials. FIRST_FIT and LIMIT are incomplete.
    Attempt units count leaves, combinations, index insertions and probes;
    they are not equal CPU costs. No returned fit is an epistemic verdict.
    """
    if type(max_nodes) is not int or max_nodes not in (3,5,7,9,11):
        raise ValueError('node limit')
    if type(cap) is not int or not 1 <= cap <= 200000:
        raise ValueError('attempt cap')
    if not rows or len(rows) != len(target) or not 1 <= len(rows[0]) <= 2 or len(rows)>64:
        raise ValueError('rows')
    n = len(rows[0])
    if any(len(r)!=n for r in rows):
        raise ValueError('row width')
    if any(not _bounded(x, 100) for r in rows for x in r):
        raise ValueError('exact bounded inputs')
    if any(not _bounded(x, 10**12) for x in target):
        raise ValueError('exact bounded target')
    if not _bounded(tolerance, 10**12) or tolerance<0:
        raise ValueError('tolerance')
    if type(inverse) is not bool or type(first) is not bool:
        raise ValueError('boolean mode required')
    if type(inverse_multiply) is not bool or (inverse_multiply and not inverse):
        raise ValueError('inverse multiplication requires exact inverse mode')
    if type(adaptive_multiply) is not bool or (adaptive_multiply and not inverse_multiply):
        raise ValueError('adaptive multiplication requires inverse multiplication')
    if type(global_plan) is not bool or type(index_capacity) is not int or not 0 <= index_capacity <= 20000:
        raise ValueError('global planner configuration')
    if global_plan and (not inverse or not inverse_multiply or adaptive_multiply or first or tolerance):
        raise ValueError('global planner requires complete exact inverse search')
    if tolerance and inverse:
        raise ValueError('exact inverse is not an interval solver')
    target=tuple(target)
    layers, seen, fits = {}, set(), []
    attempts=probes=generated=0
    multiply_probes=multiply_insertions=multiply_impossible=0
    adaptive_scans=adaptive_indexes=adaptive_reuses=0
    planning_attempts=0
    certificate=None

    def result(status):
        return dict(status=status, attempts=attempts, probes=probes, generated=generated,
                    unique_visited=len(seen), fits=tuple(fits), complete=status=='COMPLETE',
                    multiply_probes=multiply_probes, multiply_insertions=multiply_insertions,
                    multiply_impossible=multiply_impossible, adaptive_scans=adaptive_scans,
                    adaptive_indexes=adaptive_indexes, adaptive_reuses=adaptive_reuses,
                    planning_attempts=planning_attempts, global_certificate=certificate)

    def tick():
        nonlocal attempts
        if attempts>=cap:
            return False
        attempts+=1
        return True

    def accept(expr,p,v,layer):
        nonlocal generated
        generated+=1
        if p in seen:
            return False
        seen.add(p)
        if layer is not None:
            layer.append((expr,p,v))
        if all(abs(a-b)<=tolerance for a,b in zip(v,target)):
            fits.append(expr)
            return first
        return False

    for size in range(1,max_nodes+1,2):
        layer=layers[size]=[]
        if size==1:
            for e in [('var',i) for i in range(n)]+[('const',c) for c in (-1,0,1)]:
                if not tick():
                    return result('LIMIT')
                if accept(e,normal(e,n),tuple(evaluate(e,r) for r in rows),layer):
                    return result('FIRST_FIT')
            continue
        last=size==max_nodes
        if last and global_plan:
            partitions = [(layers[l],layers[size-1-l]) for l in range(1,size,2) if l<=size-1-l]
            start = attempts
            try:
                queries, selected, certificate = make_plan(partitions,target,index_capacity,tick)
            except ProbeLimit:
                planning_attempts = attempts-start
                return result('LIMIT')
            planning_attempts = attempts-start
            if certificate['execution_cost'] > cap-attempts:
                return result('LIMIT')
            start = attempts
            for op,(a,ap,av),(b,bp,bv) in execute(partitions,queries,selected,tick):
                if not tick():
                    raise AssertionError('certified execution exceeded budget')
                if op=='rsub':
                    e=('sub',b,a); p=combine(bp,ap,'sub'); v=vector(bv,av,'sub')
                else:
                    e=(op,a,b); p=combine(ap,bp,op); v=vector(av,bv,op)
                accept(e,p,v,None)
            assert attempts-start == certificate['execution_cost']
            return result('COMPLETE')
        for l in range(1,size,2):
            r=size-1-l
            if l>r:
                continue
            A,B=layers[l],layers[r]
            index=None
            if last and inverse:
                index=defaultdict(list)
                for b in B:
                    if not tick():
                        return result('LIMIT')
                    index[b[2]].append(b)
            mul_index = MultiplicativeIndex(B, tick, full_index=index, remaining=lambda: cap-attempts) if last and inverse_multiply else None
            for op in ('add','sub','rsub','mul'):
                for a,ap,av in A:
                    if index is not None and op!='mul':
                        if not tick():
                            return result('LIMIT')
                        probes+=1
                        key=vector(target,av,'sub') if op=='add' else (vector(av,target,'sub') if op=='sub' else vector(target,av,'add'))
                        partners=index.get(key,())
                    elif op=='mul' and mul_index is not None:
                        before = (mul_index.probes, mul_index.insertions, mul_index.impossible,
                                  mul_index.adaptive_scans, mul_index.adaptive_indexes, mul_index.adaptive_reuses)
                        exhausted = False
                        try:
                            partners = mul_index.lookup(av, target, adaptive=adaptive_multiply)
                        except ProbeLimit:
                            exhausted = True
                        multiply_probes += mul_index.probes - before[0]
                        multiply_insertions += mul_index.insertions - before[1]
                        multiply_impossible += mul_index.impossible - before[2]
                        adaptive_scans += mul_index.adaptive_scans - before[3]
                        adaptive_indexes += mul_index.adaptive_indexes - before[4]
                        adaptive_reuses += mul_index.adaptive_reuses - before[5]
                        probes += mul_index.probes - before[0]
                        if exhausted:
                            return result('LIMIT')
                    else:
                        partners=B
                    for b,bp,bv in partners:
                        if not tick():
                            return result('LIMIT')
                        if op=='rsub':
                            e=('sub',b,a); p=combine(bp,ap,'sub'); v=vector(bv,av,'sub')
                        else:
                            e=(op,a,b); p=combine(ap,bp,op); v=vector(av,bv,op)
                        if accept(e,p,v,None if last else layer):
                            return result('FIRST_FIT')
    return result('COMPLETE')
