"""Bounded proof-carrying graph: exact rational polynomial and moment checks.

A proof is a result of replay, never a caller-supplied status. Pinning evidence
is not authentication or validation of its scientific claims.
"""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import prod
import re

MAX_NODES = 256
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


def node(kind, payload, dependencies=()):
    if type(dependencies) not in (tuple,list) or len(dependencies)>8:
        raise ValueError('dependency limit')
    body = dict(kind=kind, payload=payload, dependencies=list(dependencies))
    _bounded(body)
    return dict(id=sha256(_json(body)).hexdigest(), **body)


def _fields(p, names):
    if type(p) is not dict or set(p) != set(names):
        raise ValueError('invalid payload fields')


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


def _claim(p):
    _fields(p, ('dimension','left','right'))
    d = _int(p['dimension'], 1, 4)
    return d, _expr(p['left'],d), _expr(p['right'],d)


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


def _eval(poly, point, budget):
    budget.charge(len(poly)*(len(point)*13+2))
    return sum((c*prod(x**k for x,k in zip(point,e)) for e,c in poly.items()), Fraction(0))


def _annihilator(p, budget):
    # Independently verify the existing RDTE moment certificate, not solver status.
    _fields(p, ('points','degree','target','weights'))
    points, weights = p['points'], p['weights']
    degree = _int(p['degree'], 2, 3)
    if type(points) is not list or not 4 <= len(points) <= 64 or type(weights) is not list or len(weights) != len(points):
        raise ValueError('invalid design size')
    if type(points[0]) is not list:
        raise ValueError('invalid coordinate')
    d = _int(len(points[0]), 2, 4)
    coords = []
    for row in points:
        if type(row) is not list or len(row) != d:
            raise ValueError('invalid coordinate')
        coords.append(tuple(_int(x,-128,128) for x in row))
    if len(set(coords)) != len(coords):
        raise ValueError('duplicate coordinate')
    w = [_q(x) for x in weights]
    target = _exponent(p['target'],d,degree)
    if sum(x>0 for x in target)<2:
        raise ValueError('target must be mixed')
    basis = [e for e in product(range(degree+1),repeat=d) if sum(e)<=degree]
    budget.charge(len(basis)*len(coords)*(d*4+2))
    valid = all(sum(v*prod(x**k for x,k in zip(row,e)) for row,v in zip(coords,w)) == int(e==target) for e in basis)
    return valid


def audit(nodes, *, trusted_pins=(), revoked_ids=(), max_ops=MAX_OPS):
    """Deterministically replay graph; return statuses and counted proof work.

    Trust lists come from outside the graph. Exact algebraic claims do not
    acquire truth from pinned empirical evidence. No arbitrary code executes.
    """
    if type(nodes) is not list or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError('graph size limit')
    _bounded(nodes)
    for pins in (trusted_pins,revoked_ids):
        if type(pins) not in (tuple,list,set,frozenset) or len(pins)>MAX_NODES or any(not _pin(x) for x in pins):
            raise ValueError('invalid external trust pins')
    trusted, revoked = set(trusted_pins),set(revoked_ids)
    table = {}
    for n in nodes:
        _fields(n, ('id','kind','payload','dependencies'))
        deps = n['dependencies']
        if (not _pin(n['id']) or type(n['kind']) is not str or type(deps) is not list
                or len(deps)>8 or any(not _pin(x) for x in deps) or len(set(deps))!=len(deps)):
            raise ValueError('invalid graph node')
        if n['id'] in table or n != node(n['kind'],n['payload'],deps):
            raise ValueError('duplicate or tampered node')
        table[n['id']]=n
    if any(d not in table for n in nodes for d in n['dependencies']):
        raise ValueError('missing dependency')
    if not revoked <= table.keys():
        raise ValueError('unknown revoked node')
    budget = Budget(max_ops)
    done, conclusions, claims = {},{},{}
    remaining=set(table)
    while remaining:
        ready=sorted(i for i in remaining if all(d in done for d in table[i]['dependencies']))
        if not ready:
            raise ValueError('cyclic graph')
        for i in ready:
            n=table[i];k,p,ds=n['kind'],n['payload'],n['dependencies']
            status, conclusion='UNRESOLVED',None
            # Structural semantics remain validated even for quarantined nodes.
            if k=='claim':
                if ds: raise ValueError('claim cannot have dependencies')
                claims[i]=_claim(p)
                status='HYPOTHESIS'
            elif k=='evidence':
                _fields(p,('pin','scope'))
                if ds or not _pin(p['pin']) or p['scope'] not in ('observational','statistical'):
                    raise ValueError('invalid evidence node')
                status='PINNED_EVIDENCE' if p['pin'] in trusted else 'UNRESOLVED'
            elif k=='annotation':
                _fields(p,('category','text'))
                if p['category'] not in ('assumption','cost','uncertainty') or type(p['text']) is not str:
                    raise ValueError('invalid annotation')
                status='UNVERIFIED_ANNOTATION'
            elif k in ('identity','counterexample'):
                if len(ds)!=1 or table[ds[0]]['kind']!='claim':
                    raise ValueError('proof must target a claim')
                d,left,right=claims[ds[0]]
                conclusion=ds[0]
                if k=='identity':
                    _fields(p,())
                else:
                    _fields(p,('point',))
                    if type(p['point']) is not list or len(p['point'])!=d:
                        raise ValueError('invalid counterexample point')
                    point=[_q(x) for x in p['point']]
                if i not in revoked and not any(done[j]=='QUARANTINED' for j in ds):
                    try:
                        if k=='identity':
                            status='EXACT_PROOF' if _normal(left,d,budget)==_normal(right,d,budget) else 'REJECTED'
                        else:
                            status='EXACT_COUNTEREXAMPLE' if _eval(_normal(left,d,budget),point,budget)!=_eval(_normal(right,d,budget),point,budget) else 'REJECTED'
                    except ArithmeticError:
                        status='BUDGET_EXHAUSTED'
            elif k=='dag_identity':
                # Local import avoids a module cycle: the DAG verifier shares
                # the bounded exact arithmetic kernel, not proposer status.
                from .computational_dag import verify, _validate, pin
                _fields(p, ('program','program_pin'))
                if len(ds)!=1 or table[ds[0]]['kind']!='claim':
                    raise ValueError('DAG proof must target a claim')
                d,_,_=claims[ds[0]]
                if _validate(p['program'])[0]!=d or not _pin(p['program_pin']) or pin(p['program'])!=p['program_pin']:
                    raise ValueError('DAG proof commitment or dimension mismatch')
                conclusion=ds[0]
                if i not in revoked and done[ds[0]]!='QUARANTINED':
                    status='EXACT_PROOF'
                    for side in ('left','right'):
                        remaining_ops=budget.limit-budget.used
                        if remaining_ops<1:
                            status='BUDGET_EXHAUSTED';break
                        receipt=verify(p['program'],table[ds[0]]['payload'][side],dimension=d,
                                       expected_pin=p['program_pin'],max_ops=remaining_ops)
                        budget.charge(receipt['work'])
                        if receipt['status']!='EXACT_PROOF':
                            status=receipt['status'];break
            elif k=='transitive':
                _fields(p,())
                if len(ds)!=3 or table[ds[0]]['kind']!='claim' or any(table[j]['kind'] not in ('identity','transitive','dag_identity') for j in ds[1:]):
                    raise ValueError('transitivity requires claim and two proof nodes')
                conclusion=ds[0]
                if all(done[j]=='EXACT_PROOF' for j in ds[1:]) and i not in revoked and done[ds[0]]!='QUARANTINED':
                    d,l,r=claims[ds[0]]
                    a,b,c=claims[conclusions[ds[1]]];e,f,g=claims[conclusions[ds[2]]]
                    try:
                        budget.charge(1)  # structural comparison, not bit-complexity metering
                        status='EXACT_PROOF' if d==a==e and l==b and c==f and g==r else 'REJECTED'
                    except ArithmeticError:
                        status='BUDGET_EXHAUSTED'
            elif k=='annihilator':
                if ds: raise ValueError('moment certificate is self-contained')
                try:
                    status='EXACT_MOMENT_CERTIFICATE' if _annihilator(p,budget) else 'REJECTED'
                except ArithmeticError:
                    status='BUDGET_EXHAUSTED'
            else:
                raise ValueError('unknown proof rule')
            if i in revoked or any(done[j]=='QUARANTINED' for j in ds):
                status='QUARANTINED'
            done[i]=status
            conclusions[i]=conclusion
            remaining.remove(i)
    # An unverified hypothesis remains a hypothesis; accepted proof nodes
    # separately provide its evidence, without mutating content-addressed IDs.
    return dict(schema='rme-graph-audit-v1',statuses=done,conclusions=conclusions,
                work=budget.used,work_limit=budget.limit)
