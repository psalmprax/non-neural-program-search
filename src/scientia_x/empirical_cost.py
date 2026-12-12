"""Scoped empirical successful-completion forecasts, not latent runtime inference.

Training and calibration are chronological disjoint prefixes of a trusted
physical profile ledger. Failed, pending and censored trials score infinity.
No automatic worker dispatch, extrapolation or physical optimality claim.
"""
from fractions import Fraction
import hashlib
import json
from math import ceil

ARMS = ('ordinary', 'compact')


def _int(x, lo, hi, name):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(name)
    return x


def _digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _ratio(x):
    return x.numerator, x.denominator


def _scoped(records, scope):
    """Normalize exactly the profile ledger's six-field rows; preserve failures."""
    if not isinstance(scope, str) or not scope:
        raise ValueError('scope')
    out = []
    last = 0
    for rid, s, arm, c, w, data in records:
        _int(rid, 1, 2**63-1, 'trial id')
        if rid <= last:
            raise ValueError('duplicate or unordered trial id')
        last = rid
        if s != scope:
            continue
        if arm not in ARMS:
            raise ValueError('arm')
        _int(c, 1, 3600*10**6, 'CPU envelope')
        _int(w, 1, 3600*10**6, 'wall envelope')
        if data is None:
            status, cost = 'PENDING', None
        else:
            if not isinstance(data, dict) or type(data.get('complete')) is not bool or not isinstance(data.get('status'), str):
                raise ValueError('observation')
            status = data['status']
            if (status == 'COMPLETE') != data['complete'] or status == 'PENDING':
                raise ValueError('completion mismatch')
            cost = _int(data.get('cpu_us'), 0, c, 'measured CPU') if data['complete'] else None
        # Bind full receipt, including signatures and diagnostics, not only score.
        out.append((rid, arm, status, cost, _digest((c,w,data))))
    return tuple(out)


def _quantile(scores, alpha):
    """One-sided split-conformal order statistic; None denotes +infinity."""
    rank = ceil((len(scores)+1)*(1-alpha))
    ordered = sorted(scores, key=lambda x: (x is None, 0 if x is None else x))
    return rank, ordered[rank-1] if rank <= len(ordered) else None


def fit(records, scope, *, train_end, calibration_end, deadlines_us, alpha_num=1, alpha_den=10):
    """Freeze a descriptive success-CDF and marginal one-sided bound per arm.

    Cutoffs and deadlines must be chosen without examining evaluation outcomes.
    The coverage result needs exchangeability of calibration and future scores
    within each exact scope/arm. Chronological separation alone does not ensure it.
    """
    _int(train_end, 1, 2**63-2, 'training cutoff')
    _int(calibration_end, train_end+1, 2**63-1, 'calibration cutoff')
    _int(alpha_den, 2, 1000, 'alpha denominator')
    _int(alpha_num, 1, alpha_den-1, 'alpha numerator')
    alpha = Fraction(alpha_num, alpha_den)
    deadlines = tuple(deadlines_us)
    if not 1 <= len(deadlines) <= 64 or tuple(sorted(set(deadlines))) != deadlines:
        raise ValueError('ordered distinct deadlines')
    for d in deadlines:
        _int(d, 1, 3600*10**6, 'CPU deadline')
    # Never inspect evaluation outcomes while fitting.
    prefix = _scoped((r for r in records if r[0] <= calibration_end), scope)
    if not prefix or prefix[-1][0] != calibration_end or not any(r[0] == train_end for r in prefix):
        raise ValueError('cutoffs must identify scoped trials')
    arms = {}
    for arm in ARMS:
        train = [r for r in prefix if r[1] == arm and r[0] <= train_end]
        cal = [r for r in prefix if r[1] == arm and r[0] > train_end]
        if not train or not cal:
            raise ValueError('both splits require each arm')
        scores = [r[3] for r in cal]
        rank, upper = _quantile(scores, alpha)
        # Laplace-smoothed Bernoulli event estimates at fixed ordered deadlines.
        # This is not a calibrated probability guarantee or a latent cost PDF.
        probabilities = tuple(_ratio(Fraction(1+sum(r[3] is not None and r[3] <= d for r in train), len(train)+2)) for d in deadlines)
        arms[arm] = dict(train_count=len(train), calibration_count=len(cal),
                         train_noncompletion=sum(r[3] is None for r in train),
                         calibration_noncompletion=sum(r[3] is None for r in cal),
                         probabilities=probabilities, rank=rank, upper_cpu_us=upper,
                         status='FINITE_BOUND' if upper is not None else 'NO_FINITE_BOUND')
    body = dict(scope=scope, train_end=train_end, calibration_end=calibration_end,
                deadlines_us=deadlines, alpha=_ratio(alpha), prefix_digest=_digest(prefix), arms=arms,
                guarantee='MARGINAL_EXCHANGEABILITY_CONDITIONAL')
    return dict(body, digest=_digest(body))


def evaluate(model, records):
    """Report all post-cutoff outcomes; no updating or choosing from holdout data."""
    body = {k:v for k,v in model.items() if k != 'digest'}
    if model.get('digest') != _digest(body):
        raise ValueError('model digest mismatch')
    rs = _scoped(records, model['scope'])
    prefix = tuple(r for r in rs if r[0] <= model['calibration_end'])
    if _digest(prefix) != model['prefix_digest']:
        raise ValueError('training/calibration prefix changed')
    report = {}
    for arm in ARMS:
        obs = [r for r in rs if r[1] == arm and r[0] > model['calibration_end']]
        m = model['arms'][arm]; upper = m['upper_cpu_us']
        finite = upper is not None
        n = len(obs)
        covered = sum(r[3] is not None and r[3] <= upper for r in obs) if finite else None
        brier = []
        empirical = []
        for deadline, p in zip(model['deadlines_us'], m['probabilities']):
            labels = [int(r[3] is not None and r[3] <= deadline) for r in obs]
            empirical.append(sum(labels))
            brier.append(_ratio(sum((Fraction(*p)-y)**2 for y in labels)/n) if n else None)
        counts = {}
        for r in obs:
            counts[r[2]] = counts.get(r[2], 0)+1
        report[arm] = dict(evaluation_count=n, completed=sum(r[3] is not None for r in obs),
                           statuses=counts, finite_bound=finite, covered=covered,
                           coverage=_ratio(Fraction(covered,n)) if n and finite else None,
                           successes_by_deadline=tuple(empirical), brier_by_deadline=tuple(brier))
    return dict(model_digest=model['digest'], arms=report, status='DESCRIPTIVE_HOLDOUT_NOT_DRIFT_CERTIFICATE')


def fit_store(store, scope, **kwargs):
    """Read the trusted physical profile API, refusing quarantined stores."""
    with store.transaction() as db:
        records, totals = store.read(db)
    if totals['blocked']:
        raise ValueError('profile store blocked')
    return fit(records, scope, **kwargs)


def evaluate_store(model, store):
    with store.transaction() as db:
        records, totals = store.read(db)
    if totals['blocked']:
        raise ValueError('profile store blocked')
    return evaluate(model, records)
