"""Optional rank exploration over a caller-supplied, replayed baseline.

The baseline's acquisition is external and must be charged by the caller.
No cross-call trust, permanent exclusion, or automatic default promotion.
"""
import json
from ._rational_kernel import Budget, MAX_OPS, _bounded, _int, _json, _poly
from .computational_dag import verify
from .gsma_rank_dag import optimize_rank_dag


def optimize_rank_portfolio(polynomial, baseline, *, dimension, expected_pin,
                            max_ops=MAX_OPS, max_rank_ops=20000):
    """Keep a verified baseline if optional rank trials fail or cost more.

    Replay the supplied baseline before exploring either orientation. Split
    the optional counted-work allowance between the two independent trials;
    their own exact replay is mandatory. Compare arithmetic cost, serialized
    program size, then pin. Total work includes baseline replay and both
    attempted trials, but not the caller's prior baseline acquisition.
    Caller must provide stable authorized inputs while copying. No OS limits.
    """
    d = _int(dimension,2,4)
    cap = _int(max_rank_ops,0,MAX_OPS)
    budget = Budget(max_ops)
    _bounded(polynomial); _bounded(baseline)
    polynomial = json.loads(_json(polynomial))
    baseline = json.loads(_json(baseline))
    _poly(polynomial,d)
    out = dict(status='UNRESOLVED',scope='verified_baseline_optional_rank_portfolio',
               work=0,rank_work=0,rank_trials=[],max_rank_ops=cap)
    checked = verify(baseline,polynomial,dimension=d,expected_pin=expected_pin,
                     max_ops=budget.limit)
    budget.charge(checked['work'])
    out.update(work=budget.used,baseline_verification_work=checked['work'])
    if checked['status'] != 'EXACT_PROOF':
        if checked['status']=='REJECTED': out['status']='REJECTED'
        return out
    best = dict(program=baseline,program_pin=expected_pin,
                selected_cost=checked['arithmetic_cost'],
                storage_bytes=len(_json(baseline)),verification_work=checked['work'],
                selected_origin='baseline')
    out['baseline_cost']=best['selected_cost']
    allowance=min(cap,budget.limit-budget.used)
    out['rank_allowance']=allowance

    def score(item):
        return item['selected_cost'],item['storage_bytes'],item['program_pin']

    for basis,limit in zip(('column','row'),(allowance//2,allowance-allowance//2)):
        trial=dict(basis=basis,limit=limit,status='DEFERRED',work=0)
        out['rank_trials'].append(trial)
        if not limit:
            continue
        candidate=optimize_rank_dag(polynomial,dimension=d,max_ops=limit,basis=basis)
        budget.charge(candidate['work'])
        out['rank_work']+=candidate['work']
        trial.update(status=candidate['status'],work=candidate['work'])
        if candidate['status']=='EXACT_PROOF':
            trial['arithmetic_cost']=candidate['selected_cost']
            if score(candidate)<score(best):
                best={key:candidate[key] for key in ('program','program_pin','selected_cost',
                                                    'storage_bytes','verification_work')}
                best['selected_origin']=basis
    out.update(best,status='EXACT_PROOF',work=budget.used)
    return out
