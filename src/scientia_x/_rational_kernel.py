"""Shared bounded rational arithmetic kernel for DAG and proof graph replay.

The algorithms, canonical encodings, limits and work charges are extracted
unchanged from reasoning_graph. This module has no dependency on either
consumer. Shared code is not an independent mathematical verifier.
"""
from fractions import Fraction
import json
import re

MAX_BYTES = 2_000_000
MAX_OPS = 100_000


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def _pin(x):
    return type(x) is str and re.fullmatch('[0-9a-f]{64}', x) is not None


def _bounded(value):
    # Reject hostile non-JSON data and excessive depth before serialization.
    stack = [(value, 0)]
    count, text_bytes = 0, 0
    while stack:
        x, depth = stack.pop()
        count += 1
        if count > 100_000 or depth > 16:
            raise ValueError('JSON structure limit')
        if type(x) is dict:
            if len(x) > 256 or any(type(k) is not str or len(k) > 128 for k in x):
                raise ValueError('invalid JSON object')
            text_bytes += sum(len(k)*12+4 for k in x)
            stack.extend((v, depth+1) for v in x.values())
        elif type(x) is list:
            if len(x) > 1024:
                raise ValueError('array limit')
            stack.extend((v, depth+1) for v in x)
        elif type(x) is str:
            if len(x) > 512:
                raise ValueError('string limit')
            text_bytes += len(x)*12+2
        elif type(x) is int:
            if x.bit_length() > 64:
                raise ValueError('integer limit')
        elif x is not None and type(x) is not bool:
            raise ValueError('non-JSON value')
        if text_bytes + count*32 > MAX_BYTES:
            raise ValueError('conservative serialized size limit')
    if len(_json(value)) > MAX_BYTES:
        raise ValueError('serialized size limit')


def _snapshot(value):
    """Copy bounded, exact JSON values before commitment checks and replay.

    This is not a transactional snapshot of a concurrently edited graph.
    Validate the actual captured values, never call user copy hooks.
    """
    count, text_bytes = 0, 0

    def capture(x, depth):
        nonlocal count, text_bytes
        count += 1
        if count > 100_000 or depth > 16:
            raise ValueError('JSON structure limit')
        if type(x) is dict:
            if len(x) > 256:
                raise ValueError('invalid JSON object')
            items = tuple(x.items())
            if len(items) > 256 or any(type(k) is not str or len(k) > 128 for k, _ in items):
                raise ValueError('invalid JSON object')
            text_bytes += sum(len(k)*12+4 for k, _ in items)
        elif type(x) is list:
            if len(x) > 1024:
                raise ValueError('array limit')
            items = tuple(x)
            if len(items) > 1024:
                raise ValueError('array limit')
        elif type(x) is str:
            if len(x) > 512:
                raise ValueError('string limit')
            text_bytes += len(x)*12+2
        elif type(x) is int:
            if x.bit_length() > 64:
                raise ValueError('integer limit')
        elif x is not None and type(x) is not bool:
            raise ValueError('non-JSON value')
        if text_bytes + count*32 > MAX_BYTES:
            raise ValueError('conservative serialized size limit')
        if type(x) is dict:
            return {k: capture(v, depth+1) for k, v in items}
        if type(x) is list:
            return [capture(v, depth+1) for v in items]
        return x

    captured = capture(value, 0)
    if len(_json(captured)) > MAX_BYTES:
        raise ValueError('serialized size limit')
    return captured


def _q(x):
    if type(x) is not str or not re.fullmatch(r'-?(0|[1-9][0-9]{0,17})(/[1-9][0-9]{0,17})?', x):
        raise ValueError('invalid bounded rational')
    q = Fraction(x)
    if str(q) != x:
        raise ValueError('noncanonical rational')
    return q


def _int(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError('integer outside bounds')
    return x


def _exponent(x, d, degree):
    if type(x) is not list or len(x) != d:
        raise ValueError('invalid exponent vector')
    t = tuple(_int(k, 0, degree) for k in x)
    if sum(t) > degree:
        raise ValueError('degree limit')
    return t


def _poly(x, d):
    if type(x) is not list or len(x) > 64:
        raise ValueError('polynomial term limit')
    result = {}
    last = None
    for term in x:
        if type(term) is not list or len(term) != 2:
            raise ValueError('invalid polynomial term')
        e, q = _exponent(term[0], d, 6), _q(term[1])
        if not q or (last is not None and e <= last):
            raise ValueError('polynomial terms must be sorted, unique and nonzero')
        last = e
        result[e] = q
    return result


def _expr(x, d, depth=0):
    if depth > 10 or type(x) is not list:
        raise ValueError('invalid expression')
    # Canonical sparse polynomial leaves, or explicit AST.
    if not x or type(x[0]) is list:
        return ('poly', tuple(_poly(x,d).items()))
    op = x[0]
    if op in ('add','mul') and len(x)==3:
        return (op,_expr(x[1],d,depth+1),_expr(x[2],d,depth+1))
    if op=='neg' and len(x)==2:
        return (op,_expr(x[1],d,depth+1))
    if op=='pow' and len(x)==3:
        return (op,_expr(x[1],d,depth+1),_int(x[2],0,6))
    raise ValueError('unknown expression operation')


class Budget:
    def __init__(self, limit):
        self.limit = _int(limit, 1, MAX_OPS)
        self.used = 0

    def charge(self, n):
        if self.used + n > self.limit:
            raise ArithmeticError('work budget exhausted')
        self.used += n


def _check_poly(p):
    if len(p)>256 or any(sum(e)>12 or max(c.numerator.bit_length(),c.denominator.bit_length())>4096 for e,c in p.items()):
        raise ArithmeticError('intermediate polynomial limit')
    return p


def _combine(a,b,op,budget):
    if op=='add':
        budget.charge(len(a)+len(b)+1)
        out=dict(a)
        for e,c in b.items():
            v=out.get(e,Fraction(0))+c
            if v: out[e]=v
            else: out.pop(e,None)
        return _check_poly(out)
    budget.charge(len(a)*len(b)*2+1)
    out={}
    for e,c in a.items():
        for f,v in b.items():
            g=tuple(x+y for x,y in zip(e,f))
            q=out.get(g,Fraction(0))+c*v
            if q: out[g]=q
            else: out.pop(g,None)
            _check_poly(out)
    return out


def _normal(expr,d,budget):
    budget.charge(1)
    op=expr[0]
    if op=='poly':
        budget.charge(len(expr[1]))
        return dict(expr[1])
    a=_normal(expr[1],d,budget)
    if op=='neg':
        budget.charge(len(a))
        return {e:-v for e,v in a.items()}
    if op=='pow':
        out={(0,)*d:Fraction(1)}
        for _ in range(expr[2]): out=_combine(out,a,'mul',budget)
        return out
    return _combine(a,_normal(expr[2],d,budget),op,budget)


