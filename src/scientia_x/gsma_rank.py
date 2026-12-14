"""Bounded exact coefficient-flattening ranks for structural attention.

This is matrix rank over Q for a declared polynomial variable partition,
not tensor rank, border rank, a runtime estimate, or a pruning policy.
"""
from fractions import Fraction
from hashlib import sha256
from ._rational_kernel import Budget, MAX_OPS, _bounded, _int, _json, _poly, _q

MAX_AXIS = 16
MAX_BITS = 4096


def _matrix(polynomial, dimension, mask, budget):
    d = _int(dimension, 2, 4)
    _int(mask, 1, (1 << d)-2)
    if not mask & 1:
        raise ValueError('canonical partition must contain axis zero')
    _bounded(polynomial)
    p = _poly(polynomial, d)
    budget.charge(1 + len(p)*d)
    split = {(tuple(k for j,k in enumerate(e) if mask & (1 << j)),
              tuple(k for j,k in enumerate(e) if not mask & (1 << j))):c
             for e,c in p.items()}
    rows = sorted({a for a,b in split})
    cols = sorted({b for a,b in split})
    if max(len(rows), len(cols)) > MAX_AXIS:
        raise ArithmeticError('matrix shape limit')
    budget.charge(len(rows)*len(cols))
    a = [[split.get((r,c),Fraction(0)) for c in cols] for r in rows]
    pin = sha256(_json([d,mask,polynomial])).hexdigest()
    return a, pin


def _guard(x):
    if max(x.numerator.bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ArithmeticError('coefficient limit')
    return x


def _dot(a,b,budget):
    if len(a) != len(b):
        raise AssertionError('shape invariant')
    value = Fraction(0)
    for x,y in zip(a,b):
        budget.charge(2)
        value = _guard(value + _guard(x*y))
    return value


def _pivot_indices(a,budget):
    if not a:
        return [], []
    work = [row[:] for row in a]
    order = list(range(len(a)))
    rows,cols = [],[]
    r = 0
    for j in range(len(a[0])):
        found = None
        for i in range(r,len(a)):
            budget.charge(1)
            if work[i][j]:
                found = i
                break
        if found is None:
            continue
        work[r],work[found] = work[found],work[r]
        order[r],order[found] = order[found],order[r]
        rows.append(order[r]); cols.append(j)
        for i in range(r+1,len(a)):
            budget.charge(1)
            if not work[i][j]:
                continue
            budget.charge(1)
            ratio = _guard(work[i][j]/work[r][j])
            for k in range(j,len(a[0])):
                budget.charge(2)
                work[i][k] = _guard(work[i][k]-_guard(ratio*work[r][k]))
        r += 1
        if r == len(a):
            break
    return rows,cols


def _inverse(a, budget):
    n = len(a)
    work = [row[:] + [Fraction(i==j) for j in range(n)] for i,row in enumerate(a)]
    for j in range(n):
        found = None
        for i in range(j,n):
            budget.charge(1)
            if work[i][j]:
                found=i; break
        if found is None:
            raise ArithmeticError('singular pivot minor')
        work[j],work[found] = work[found],work[j]
        pivot = work[j][j]
        for k in range(2*n):
            budget.charge(1)
            work[j][k] = _guard(work[j][k]/pivot)
        for i in range(n):
            if i==j:
                continue
            budget.charge(1)
            factor=work[i][j]
            if factor:
                for k in range(2*n):
                    budget.charge(2)
                    work[i][k] = _guard(work[i][k]-_guard(factor*work[j][k]))
    return [row[n:] for row in work]


def verify_rank(polynomial, certificate, *, dimension, mask, max_ops=MAX_OPS):
    """Check rank by inverse witness and exact full-matrix reconstruction.

    No pivot search or elimination in the checker. The supplied polynomial
    and partition are the authority; the certificate's hash is not trust.
    Counted work is not a hard CPU/memory limit.
    """
    budget=Budget(max_ops)
    out=dict(status='UNRESOLVED',work=0)
    _bounded(certificate)
    try:
        a,pin=_matrix(polynomial,dimension,mask,budget)
        m,n=len(a),len(a[0]) if a else 0
        if type(certificate) is not dict or set(certificate)!={'schema','pin','rank','rows','cols','inverse'}:
            raise ValueError('invalid rank certificate schema')
        if certificate['schema']!='gsma-flattening-rank-v1' or certificate['pin']!=pin:
            out['status']='REJECTED'; return out
        r=_int(certificate['rank'],0,min(m,n))
        rows,cols,inv=(certificate[k] for k in ('rows','cols','inverse'))
        if any(type(x) is not list or len(x)!=r for x in (rows,cols,inv)):
            raise ValueError('invalid witness shape')
        rows=[_int(x,0,m-1) for x in rows]; cols=[_int(x,0,n-1) for x in cols]
        if len(set(rows))!=r or len(set(cols))!=r:
            raise ValueError('duplicate pivot index')
        if any(type(row) is not list or len(row)!=r for row in inv):
            raise ValueError('invalid inverse shape')
        inv=[[_q(x) for x in row] for row in inv]
        # B * inverse = I implies rank(A) >= r. Reconstruction
        # A = A[:,J] * inverse * A[I,:] implies rank(A) <= r.
        minor=[[a[i][j] for j in cols] for i in rows]
        inverse_cols=list(zip(*inv))
        for i in range(r):
            for j in range(r):
                if _dot(minor[i],inverse_cols[j],budget)!=int(i==j):
                    out['status']='REJECTED'; return out
        for i in range(m):
            weights=[_dot([a[i][j] for j in cols],c,budget) for c in inverse_cols]
            for j in range(n):
                budget.charge(1)
                if _dot(weights,[a[k][j] for k in rows],budget)!=a[i][j]:
                    out['status']='REJECTED'; return out
        out.update(status='EXACT_RANK',rank=r,shape=[m,n],pin=pin)
        return out
    except ArithmeticError:
        return out
    finally:
        out['work']=budget.used


def certify_rank(polynomial, *, dimension, mask, max_ops=MAX_OPS):
    """Generate and replay a certificate under a single counted work cap."""
    budget=Budget(max_ops)
    out=dict(status='UNRESOLVED',work=0)
    try:
        a,pin=_matrix(polynomial,dimension,mask,budget)
        rows,cols=_pivot_indices(a,budget)
        inv=_inverse([[a[i][j] for j in cols] for i in rows],budget)
        encoded=[[str(x) for x in row] for row in inv]
        # Existing canonical input rational limit is tighter than intermediate
        # bit bounds; an unencodable witness is unresolved, not false.
        try:
            for row in encoded:
                for value in row:
                    _q(value)
        except ValueError:
            return out
        cert=dict(schema='gsma-flattening-rank-v1',pin=pin,rank=len(rows),rows=rows,cols=cols,inverse=encoded)
        remaining=budget.limit-budget.used
        if not remaining:
            return out
        checked=verify_rank(polynomial,cert,dimension=dimension,mask=mask,max_ops=remaining)
        budget.charge(checked['work'])
        if checked['status']=='EXACT_RANK':
            out.update(status='EXACT_RANK',rank=checked['rank'],shape=checked['shape'],
                       certificate=cert,verification_work=checked['work'])
        return out
    except ArithmeticError:
        return out
    finally:
        out['work']=budget.used
