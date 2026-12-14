"""Bounded rank-informed sum-of-products DAG proposal and exact replay.

Coefficient rank is a scheduling signal, not an arithmetic-cost lower
bound. No partition is permanently pruned and no optimum is claimed.
"""
from fractions import Fraction
import json
from ._rational_kernel import Budget, MAX_OPS, _bounded, _int, _json, _poly
from .computational_dag import compile_dag, verify
from .gsma_rank import certify_rank, _dot


def _support(p, d, mask, budget):
    budget.charge(1 + len(p)*d)
    cells = {(tuple(k if mask & (1 << j) else 0 for j,k in enumerate(e)),
              tuple(k if not mask & (1 << j) else 0 for j,k in enumerate(e))):c
             for e,c in p.items()}
    return cells, sorted({a for a,b in cells}), sorted({b for a,b in cells})


def _leaf(terms):
    return [[list(e),str(c)] for e,c in sorted(terms) if c]


def _decompose(p, d, mask, cert, budget, basis="column"):
    """Use a certified minor in either orientation of A=C B^-1 R."""
    cells, rows, cols = _support(p,d,mask,budget)
    r = cert['rank']
    inv = [[Fraction(x) for x in row] for row in cert['inverse']]
    terms = []
    for i in range(r):
        if basis == 'column':
            budget.charge(1+len(rows))
            left = _leaf((a,cells.get((a,cols[cert['cols'][i]]),Fraction(0))) for a in rows)
            right = []
            for b in cols:
                budget.charge(1)
                c = _dot(inv[i],[cells.get((rows[j],b),Fraction(0)) for j in cert['rows']],budget)
                if c:
                    right.append((b,c))
            right = _leaf(right)
        else:
            budget.charge(1+len(cols))
            right = _leaf((b,cells.get((rows[cert['rows'][i]],b),Fraction(0))) for b in cols)
            column = [row[i] for row in inv]
            left = []
            for a in rows:
                budget.charge(1)
                c = _dot([cells.get((a,cols[j]),Fraction(0)) for j in cert['cols']],column,budget)
                if c:
                    left.append((a,c))
            left = _leaf(left)
        # Unencodable factors are not mathematically false. They are
        # outside this bounded expression language.
        _poly(left,d); _poly(right,d)
        terms.append(['mul',left,right])
    # Balanced addition avoids gratuitous expression depth.
    while len(terms)>1:
        budget.charge(len(terms))
        terms = [['add',terms[i],terms[i+1]] if i+1<len(terms) else terms[i]
                 for i in range(0,len(terms),2)]
    return terms[0] if terms else []


def optimize_rank_dag(polynomial, *, dimension, max_ops=MAX_OPS,
                      max_partitions=7, max_candidates=7, basis="column"):
    """Rank and try bounded variable cuts under one counted work budget.

    Cheap support balance orders rank acquisition; certified estimated
    factor footprint r*(m+n) orders compilation. The actual compiled DAG
    cost chooses the winner, with exact replay against the original claim.
    Untried/unrepresentable cuts remain explicitly deferred or unresolved.
    A failure of required final verification exposes no selected program.
    Stable caller input is required during copying. No OS limits.
    """
    if type(basis) is not str or basis not in ('column','row'):
        raise ValueError('invalid basis orientation')
    d = _int(dimension,2,4)
    max_partitions = _int(max_partitions,0,7)
    max_candidates = _int(max_candidates,0,7)
    _bounded(polynomial)
    polynomial = json.loads(_json(polynomial))
    p = _poly(polynomial,d)
    budget = Budget(max_ops)
    out = dict(status='UNRESOLVED',scope='bounded_rank_informed_dag_no_pruning',
               work=0,partitions=[],compiled_candidates=0,basis=basis)

    def remaining():
        left=budget.limit-budget.used
        if not left:
            raise ArithmeticError('work budget exhausted')
        return left

    def compile_candidate(expr):
        c=compile_dag(expr,dimension=d,max_ops=remaining())
        budget.charge(c['work'])
        if c['status']!='COMPILED':
            raise ArithmeticError('compilation unresolved')
        return c

    def score(c):
        return c['shared_cost'],len(_json(c['program'])),c['program_pin']

    try:
        best=compile_candidate(polynomial)
        out['expanded_cost']=best['shared_cost']
        selected_mask=None
        cuts=[]
        for mask in range(1,(1<<d)-1,2):
            _,rows,cols=_support(p,d,mask,budget)
            rec=dict(mask=mask,shape=[len(rows),len(cols)],status='DEFERRED')
            cuts.append(rec)
        cuts.sort(key=lambda c:(-min(c['shape']),-c['shape'][0]*c['shape'][1],c['mask']))
        out['partitions']=cuts
        certified=[]
        for rec in cuts[:max_partitions]:
            report=certify_rank(polynomial,dimension=d,mask=rec['mask'],max_ops=remaining())
            budget.charge(report['work'])
            rec['rank_work']=report['work']
            if report['status']!='EXACT_RANK':
                rec['status']='UNRESOLVED_RANK'
                continue
            rec.update(status='CERTIFIED_DEFERRED',rank=report['rank'],
                       factor_footprint=report['rank']*sum(rec['shape']),
                       certificate=report['certificate'])
            certified.append(rec)
        certified.sort(key=lambda c:(c['factor_footprint'],c['rank'],c['mask']))
        for rec in certified[:max_candidates]:
            try:
                expr=_decompose(p,d,rec['mask'],rec['certificate'],budget,basis)
                candidate=compile_candidate(expr)
            except ValueError:
                rec['status']='UNRESOLVED_ENCODING'
                continue
            rec.update(status='COMPILED',arithmetic_cost=candidate['shared_cost'])
            out['compiled_candidates']+=1
            if score(candidate)<score(best):
                best,selected_mask=candidate,rec['mask']
        checked=verify(best['program'],polynomial,dimension=d,
                       expected_pin=best['program_pin'],max_ops=remaining())
        budget.charge(checked['work'])
        if checked['status']!='EXACT_PROOF' or checked['arithmetic_cost']!=best['shared_cost']:
            return out
        out.update(status='EXACT_PROOF',program=best['program'],program_pin=best['program_pin'],
                   selected_cost=checked['arithmetic_cost'],selected_mask=selected_mask,
                   storage_bytes=len(_json(best['program'])),verification_work=checked['work'])
        return out
    except ArithmeticError:
        return out
    finally:
        out['work']=budget.used
