"""Frozen fixed-deadline endpoint audit and sequential risk monitor.

Only the bounded execution endpoint is observed. No imputation of latent
completion times after termination, no automatic dispatch, no drift immunity.
"""
from fractions import Fraction
from math import comb
from . import empirical_cost as ec


def _fraction(num, den):
    ec._int(den, 2, 1000, 'denominator')
    ec._int(num, 1, den-1, 'numerator')
    return Fraction(num, den)


def _rows(model, records):
    body = {k:v for k,v in model.items() if k != 'digest'}
    if model.get('digest') != ec._digest(body):
        raise ValueError('model digest mismatch')
    rs = ec._scoped(records, model['scope'])
    if ec._digest(tuple(r for r in rs if r[0] <= model['calibration_end'])) != model['prefix_digest']:
        raise ValueError('training/calibration prefix changed')
    return rs


def endpoint(status, cost, deadline):
    """Classify the *actual* bounded action, not hypothetical uncensored time."""
    if status == 'PENDING':
        return 'PENDING'
    if status != 'COMPLETE':
        return 'NONCOMPLETION'
    return 'SUCCESS' if cost <= deadline else 'LATE_COMPLETION'


def lower_tail(n, failures, q):
    """Exact lower-tail p-value for iid Bernoulli failure risk >= q."""
    ec._int(n, 1, 512, 'sample count')
    ec._int(failures, 0, n, 'failure count')
    q = Fraction(q)
    if not 0 < q < 1:
        raise ValueError('risk')
    a,b=q.numerator,q.denominator
    return Fraction(sum(comb(n,j)*a**j*(b-a)**(n-j) for j in range(failures+1)),b**n)


def freeze(model, records, *, baseline_end, deadline_us, risk_num=1, risk_den=10,
           alpha_num=1, alpha_den=20, monitor_cap=512):
    """Predeclare one deadline, risk target and family error allocation.

    Use a distinct chronological audit window after the forecast calibration.
    Caller must fix these choices before seeing audit/monitor outcomes.
    Four tests share alpha: two iid baseline tests and two sequential alarms.
    """
    ec._int(baseline_end, model['calibration_end']+1, 2**63-1, 'baseline cutoff')
    ec._int(deadline_us, 1, 3600*10**6, 'deadline')
    ec._int(monitor_cap, 1, 512, 'monitor cap')
    q, alpha = _fraction(risk_num,risk_den), _fraction(alpha_num,alpha_den)
    if deadline_us not in model['deadlines_us']:
        raise ValueError('deadline must be predeclared in forecast')
    rs = _rows(model, (r for r in records if r[0] <= baseline_end))
    if not rs or rs[-1][0] != baseline_end:
        raise ValueError('baseline cutoff must identify scoped trial')
    arms = {}
    for arm in ec.ARMS:
        labels = [endpoint(r[2],r[3],deadline_us) for r in rs
                  if r[1] == arm and r[0] > model['calibration_end']]
        if not 1 <= len(labels) <= 512:
            raise ValueError('baseline sample count')
        pending = labels.count('PENDING')
        failures = len(labels)-labels.count('SUCCESS')-pending
        p = None if pending else lower_tail(len(labels),failures,q)
        status = ('BASELINE_PENDING' if pending else 'IID_BASELINE_SUPPORTED'
                  if p <= alpha/4 else 'BASELINE_NOT_ESTABLISHED')
        arms[arm] = dict(count=len(labels),failures=failures,pending=pending,
                         pvalue=None if p is None else ec._ratio(p),status=status)
    body = dict(model_digest=model['digest'],scope=model['scope'],baseline_end=baseline_end,
                deadline_us=deadline_us,risk=ec._ratio(q),alpha=ec._ratio(alpha),
                per_test_alpha=ec._ratio(alpha/4),monitor_cap=monitor_cap,
                baseline_digest=ec._digest(rs),arms=arms)
    return dict(body,digest=ec._digest(body))


def sequential(labels, *, risk, alpha, cap):
    """Mixture likelihood-ratio e-process for conditional failure risk <= risk.

    Each fixed alternative exceeds risk. Stop at first pending receipt; never
    skip it. The first threshold crossing is sticky under append-only replay.
    No alarm is not proof of stability. Caller preallocates this test's alpha.
    """
    q, a = Fraction(risk), Fraction(alpha)
    if not 0 < q < 1 or not 0 < a < 1:
        raise ValueError('risk/alpha')
    ec._int(cap,1,512,'monitor cap')
    alternatives = tuple(q+(1-q)*Fraction(i,4) for i in (1,2,3))
    e = [Fraction(1)]*3
    first = None
    n = failures = late = noncompletion = 0
    status = 'NO_ALARM_YET'
    for rid,label in labels:
        if n == cap:
            status = 'MONITOR_CAP_REACHED'
            break
        if label == 'PENDING':
            status = 'PENDING_RECEIPT'
            break
        if label not in ('SUCCESS','NONCOMPLETION','LATE_COMPLETION'):
            raise ValueError('endpoint label')
        n += 1
        failed = label != 'SUCCESS'
        failures += failed
        late += label == 'LATE_COMPLETION'
        noncompletion += label == 'NONCOMPLETION'
        for j,p in enumerate(alternatives):
            e[j] *= p/q if failed else (1-p)/(1-q)
        if first is None and sum(e)/3 >= 1/a:
            first = rid
    if n == cap and status == 'NO_ALARM_YET':
        status = 'MONITOR_CAP_REACHED'
    return dict(processed=n,failures=failures,late_completions=late,noncompletions=noncompletion,
                evalue=ec._ratio(sum(e)/3),first_alarm_trial=first,
                status='RISK_ALARM' if first is not None else status,stream_status=status)


def monitor(model, frozen, records):
    body = {k:v for k,v in frozen.items() if k != 'digest'}
    if frozen.get('digest') != ec._digest(body) or frozen['model_digest'] != model['digest']:
        raise ValueError('monitor binding mismatch')
    rs = _rows(model,records)
    if ec._digest(tuple(r for r in rs if r[0] <= frozen['baseline_end'])) != frozen['baseline_digest']:
        raise ValueError('baseline prefix changed')
    reports = {}
    for arm in ec.ARMS:
        labels = [(r[0],endpoint(r[2],r[3],frozen['deadline_us'])) for r in rs
                  if r[1] == arm and r[0] > frozen['baseline_end']]
        d = sequential(labels,risk=Fraction(*frozen['risk']),alpha=Fraction(*frozen['per_test_alpha']),cap=frozen['monitor_cap'])
        d['baseline_status'] = frozen['arms'][arm]['status']
        reports[arm] = d
    return dict(monitor_digest=frozen['digest'],arms=reports,
                status='RISK_ALARM' if any(r['first_alarm_trial'] is not None for r in reports.values()) else 'NO_JOINT_ALARM_YET',
                guarantee='CONDITIONAL_RISK_NULL_NOT_DRIFT_IDENTIFICATION')


def monitor_store(model, frozen, store):
    with store.transaction() as db:
        rs,totals=store.read(db)
    if totals['blocked']:
        return dict(status='PROFILE_BLOCKED',reason=totals['blocked_reason'])
    return monitor(model,frozen,rs)
