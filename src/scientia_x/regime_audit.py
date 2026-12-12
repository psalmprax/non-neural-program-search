"""Frozen paired regime comparison on bounded wall loss, not causal drift inference."""
from fractions import Fraction
from itertools import product
import random
from . import empirical_cost as ec


def freeze(scope, *, arm, pairs, cap_us, seed, intervention, alpha_num=1, alpha_den=20):
    if not isinstance(scope,str) or not scope or arm not in ec.ARMS:
        raise ValueError('scope/arm')
    ec._int(pairs,1,16,'pairs'); ec._int(cap_us,1,3600*10**6,'loss cap')
    ec._int(seed,0,2**64-1,'seed'); ec._int(alpha_den,2,1000,'alpha denominator')
    ec._int(alpha_num,1,alpha_den-1,'alpha numerator')
    if not isinstance(intervention,str) or not 1<=len(intervention)<=128:
        raise ValueError('intervention')
    rng=random.Random(seed)
    body=dict(scope=scope,arm=arm,pairs=pairs,cap_us=cap_us,seed=seed,intervention=intervention,
              alpha=ec._ratio(Fraction(alpha_num,alpha_den)),
              order=tuple(rng.getrandbits(1) for _ in range(pairs)))
    return dict(body,digest=ec._digest(body))


def randomization(differences):
    """One-sided paired sharp-null randomization reference, exact with ties."""
    ds=tuple(differences)
    if not 1<=len(ds)<=16 or any(type(d) is not int or abs(d)>3600*10**6 for d in ds):
        raise ValueError('differences')
    observed=sum(ds)
    count=sum(sum(s*d for s,d in zip(signs,ds))>=observed for signs in product((-1,1),repeat=len(ds)))
    return Fraction(count,2**len(ds))


def audit(plan, records):
    """Dedicated ledger, all paired slots retained; no success-only filtering.

    Order bit 0 means control then intervention; 1 means reversed.
    Caller must actually apply the assigned intervention and prevent carryover.
    Digests bind receipts, not physical treatment compliance or randomization.
    """
    if ec._digest({k:v for k,v in plan.items() if k!='digest'})!=plan.get('digest'):
        raise ValueError('plan digest')
    expected=freeze(plan['scope'],arm=plan['arm'],pairs=plan['pairs'],cap_us=plan['cap_us'],seed=plan['seed'],
                    intervention=plan['intervention'],alpha_num=plan['alpha'][0],alpha_den=plan['alpha'][1])
    if expected['digest']!=plan.get('digest'):
        raise ValueError('plan mismatch')
    raw=tuple(records); rs=ec._scoped(raw,plan['scope'])
    if len(rs)!=len(raw) or len(raw)>2*plan['pairs'] or any(r[0]!=i+1 or r[1]!=plan['arm'] for i,r in enumerate(rs)):
        raise ValueError('dedicated paired ledger required')
    if len(raw)<2*plan['pairs'] or any(r[2]=='PENDING' for r in rs):
        return dict(status='INCOMPLETE_EVIDENCE',pvalue=None,completed_slots=len(raw),promote=False)
    cap=plan['cap_us']; losses=[]; noncomplete=0
    for (_,_,status,_,_),(_,_,_,_,w,data) in zip(rs,raw):
        if status=='COMPLETE':
            losses.append(min(cap,ec._int(data.get('wall_us'),0,w,'measured wall')))
        else:
            losses.append(cap); noncomplete+=1
    control=[]; treated=[]
    for i,bit in enumerate(plan['order']):
        a,b=losses[2*i:2*i+2]
        control.append(b if bit else a); treated.append(a if bit else b)
    ds=tuple(b-a for a,b in zip(control,treated)); p=randomization(ds)
    status='INTERVENTION_DEGRADATION_SUPPORTED_IF_DESIGN_HOLDS' if p<=Fraction(*plan['alpha']) else 'DEGRADATION_NOT_ESTABLISHED'
    evidence=ec._digest(rs)
    return dict(status=status,pvalue=ec._ratio(p),control_losses_us=tuple(control),intervention_losses_us=tuple(treated),
                differences_us=ds,mean_difference_us=ec._ratio(Fraction(sum(ds),len(ds))),
                noncompletions=noncomplete,plan_digest=plan['digest'],evidence_digest=evidence,
                promote=False,recalibration='FRESH_SCOPE_AND_INDEPENDENT_VALIDATION_REQUIRED' if p<=Fraction(*plan['alpha']) else 'NO_AUTOMATIC_CHANGE')


def audit_store(plan, store):
    with store.transaction() as db:
        rs,totals=store.read(db)
    if totals['blocked']:
        return dict(status='PROFILE_BLOCKED',reason=totals['blocked_reason'],pvalue=None,promote=False)
    return audit(plan,rs)


def review_recalibration(plan, records, candidate_model, candidate_frozen, candidate_records):
    """Recompute a candidate's evidence, never activate it automatically.

    Distinct scope is necessary, not proof of a later independent experiment.
    Candidate CPU reliability is not a wall-contention effect estimate.
    """
    from . import deadline_monitor as dm
    old=audit(plan,records)
    if old['status']!='INTERVENTION_DEGRADATION_SUPPORTED_IF_DESIGN_HOLDS':
        return dict(status='REGIME_EVIDENCE_NOT_ESTABLISHED',promote=False)
    if candidate_model['scope']==plan['scope']:
        raise ValueError('fresh candidate scope required')
    raw=tuple(candidate_records)
    rebuilt=ec.fit(raw,candidate_model['scope'],train_end=candidate_model['train_end'],
                   calibration_end=candidate_model['calibration_end'],deadlines_us=candidate_model['deadlines_us'],
                   alpha_num=candidate_model['alpha'][0],alpha_den=candidate_model['alpha'][1])
    if rebuilt['digest']!=candidate_model['digest']:
        raise ValueError('candidate forecast mismatch')
    rebuilt_audit=dm.freeze(candidate_model,raw,baseline_end=candidate_frozen['baseline_end'],
                             deadline_us=candidate_frozen['deadline_us'],risk_num=candidate_frozen['risk'][0],
                             risk_den=candidate_frozen['risk'][1],alpha_num=candidate_frozen['alpha'][0],
                             alpha_den=candidate_frozen['alpha'][1],monitor_cap=candidate_frozen['monitor_cap'])
    if rebuilt_audit['digest']!=candidate_frozen['digest']:
        raise ValueError('candidate audit mismatch')
    m=dm.monitor(candidate_model,candidate_frozen,raw)
    ready=all(candidate_model['arms'][a]['upper_cpu_us'] is not None
              and candidate_model['arms'][a]['upper_cpu_us']<=candidate_frozen['deadline_us']
              and candidate_frozen['arms'][a]['status']=='IID_BASELINE_SUPPORTED'
              and m['arms'][a]['status']=='NO_ALARM_YET' and m['arms'][a]['processed']>0 for a in ec.ARMS)
    return dict(status='CANDIDATE_EVIDENCE_READY_FOR_REVIEW' if ready else 'CANDIDATE_EVIDENCE_INSUFFICIENT',
                promote=False,old_evidence_digest=old['evidence_digest'],candidate_digest=candidate_model['digest'],
                audit_digest=candidate_frozen['digest'],monitor=m,
                limitation='NO_AUTOMATIC_ACTIVATION_OR_INDEPENDENCE_CERTIFICATE')
