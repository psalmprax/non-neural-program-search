"""Bounded proof-carrying graph: exact rational polynomial and moment checks.

A proof is a result of replay, never a caller-supplied status. Pinning evidence
is not authentication or validation of its scientific claims.
"""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import prod

# Re-export existing helper names for representation_search and compatibility.
from ._rational_kernel import (
    MAX_BYTES, MAX_OPS, Budget, _json, _pin, _bounded, _q, _int,
    _exponent, _poly, _expr, _check_poly, _combine, _normal, _snapshot,
)
from .computational_dag import verify as _verify_dag, _validate as _validate_dag, pin as _dag_pin

from .dag_grid_verifier import verify_grid as _verify_grid

MAX_NODES = 256


def node(kind, payload, dependencies=()):
    if type(dependencies) not in (tuple,list) or len(dependencies)>8:
        raise ValueError('dependency limit')
    body = dict(kind=kind, payload=payload, dependencies=list(dependencies))
    _bounded(body)
    return dict(id=sha256(_json(body)).hexdigest(), **body)


def _fields(p, names):
    if type(p) is not dict or set(p) != set(names):
        raise ValueError('invalid payload fields')


def _claim(p):
    _fields(p, ('dimension','left','right'))
    d = _int(p['dimension'], 1, 4)
    return d, _expr(p['left'],d), _expr(p['right'],d)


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


def _dependency_layers(table):
    """Yield the original sorted readiness waves, indexing each edge once.

    This is not a priority-queue topological order: newly ready nodes must
    wait until the next wave, preserving proof-budget allocation and receipts.
    Caller has checked unique IDs, unique dependencies and their existence.
    """
    pending = {i: len(n['dependencies']) for i, n in table.items()}
    dependents = {i: [] for i in table}
    for i, record in table.items():
        for dependency in record['dependencies']:
            dependents[dependency].append(i)
    ready = sorted(i for i, count in pending.items() if not count)
    remaining = len(table)
    while remaining:
        if not ready:
            raise ValueError('cyclic graph')
        yield ready
        remaining -= len(ready)
        following = []
        for i in ready:
            for dependent in dependents[i]:
                pending[dependent] -= 1
                if not pending[dependent]:
                    following.append(dependent)
        ready = sorted(following)


def audit(nodes, *, trusted_pins=(), revoked_ids=(), max_ops=MAX_OPS):
    """Deterministically replay graph; return statuses and counted proof work.

    Trust lists come from outside the graph. Exact algebraic claims do not
    acquire truth from pinned empirical evidence. No arbitrary code executes.
    """
    if type(nodes) is not list or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError('graph size limit')
    nodes = _snapshot(nodes)
    if not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError('graph size limit')

    def freeze_pins(pins):
        if type(pins) not in (tuple,list,set,frozenset) or len(pins)>MAX_NODES:
            raise ValueError('invalid external trust pins')
        pins = tuple(pins)
        if len(pins)>MAX_NODES or any(not _pin(x) for x in pins):
            raise ValueError('invalid external trust pins')
        return set(pins)

    trusted, revoked = freeze_pins(trusted_pins), freeze_pins(revoked_ids)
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
    for ready in _dependency_layers(table):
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
                # Replay uses the DAG verifier, not proposer status.
                _fields(p, ('program','program_pin'))
                if len(ds)!=1 or table[ds[0]]['kind']!='claim':
                    raise ValueError('DAG proof must target a claim')
                d,_,_=claims[ds[0]]
                if _validate_dag(p['program'])[0]!=d or not _pin(p['program_pin']) or _dag_pin(p['program'])!=p['program_pin']:
                    raise ValueError('DAG proof commitment or dimension mismatch')
                conclusion=ds[0]
                if i not in revoked and done[ds[0]]!='QUARANTINED':
                    status='EXACT_PROOF'
                    for side in ('left','right'):
                        remaining_ops=budget.limit-budget.used
                        if remaining_ops<1:
                            status='BUDGET_EXHAUSTED';break
                        receipt=_verify_dag(p['program'],table[ds[0]]['payload'][side],dimension=d,
                                       expected_pin=p['program_pin'],max_ops=remaining_ops)
                        budget.charge(receipt['work'])
                        if receipt['status']!='EXACT_PROOF':
                            status=receipt['status'];break
            elif k=='grid_identity':
                # Separate proof rule: exact evaluation over an independently
                # sufficient grid, not the primary symbolic expansion kernel.
                _fields(p, ('program','program_pin','grid_mode'))
                if len(ds)!=1 or table[ds[0]]['kind']!='claim':
                    raise ValueError('grid proof must target a claim')
                d,left,right=claims[ds[0]]
                if left[0]!='poly' or right[0]!='poly':
                    raise ValueError('grid proof requires sparse polynomial leaves')
                mode=p['grid_mode']
                if type(mode) is not str or mode not in ('degree','support','auto'):
                    raise ValueError('invalid grid mode')
                if _validate_dag(p['program'])[0]!=d or not _pin(p['program_pin']) or _dag_pin(p['program'])!=p['program_pin']:
                    raise ValueError('grid proof commitment or dimension mismatch')
                conclusion=ds[0]
                if i not in revoked and done[ds[0]]!='QUARANTINED':
                    status='EXACT_PROOF'
                    # Identical canonical leaves need only one replay. Distinct
                    # leaves must both be verified against the pinned program.
                    for side in ('left',) if left==right else ('left','right'):
                        remaining_ops=budget.limit-budget.used
                        if remaining_ops<1:
                            status='BUDGET_EXHAUSTED';break
                        receipt=_verify_grid(p['program'],table[ds[0]]['payload'][side],
                                             p['program_pin'],max_work=remaining_ops,grid_mode=mode)
                        budget.charge(receipt['work'])
                        if receipt['status']!='EXACT_GRID_PROOF':
                            status='REJECTED' if receipt['status']=='COUNTEREXAMPLE' else 'BUDGET_EXHAUSTED'
                            break
            elif k=='transitive':
                _fields(p,())
                if len(ds)!=3 or table[ds[0]]['kind']!='claim' or any(table[j]['kind'] not in ('identity','transitive','dag_identity','grid_identity') for j in ds[1:]):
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
    # An unverified hypothesis remains a hypothesis; accepted proof nodes
    # separately provide its evidence, without mutating content-addressed IDs.
    return dict(schema='rme-graph-audit-v1',statuses=done,conclusions=conclusions,
                work=budget.used,work_limit=budget.limit)
