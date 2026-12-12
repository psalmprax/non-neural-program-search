"""Exact bounded stochastic experiment design, conditional on a declared model.

Each required job is attempted once; a failure incurs a declared penalty and
is not a completed result. Optional proxy experiments reveal only an outcome.
Conditional independence given a fixed latent scenario is an assumption, not
an empirically calibrated physical timing model. No worker is launched here.
"""
from fractions import Fraction
from functools import lru_cache

ARMS = ('ordinary', 'compact')
PROXY = 'proxy'


def integer(x, lo, hi, name):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(name)
    return x


def ratio(x):
    return x.numerator, x.denominator


class Model:
    """Rows: (prior weight, ordinary outcomes, compact outcomes, proxy outcomes).

    Solve outcomes are (cost, completed_bool, weight); proxy outcomes are
    (cost, observation_label, weight). Weights normalize within each row/arm.
    Proxy cost is observed as well as its label. All costs share one unit.
    """
    def __init__(self, scenarios, *, failure_penalty):
        integer(failure_penalty, 0, 10**12, 'failure penalty')
        rows = tuple(scenarios)
        if not 1 <= len(rows) <= 8:
            raise ValueError('scenario count')
        priors, laws = [], []
        for row in rows:
            if len(row) != 4:
                raise ValueError('scenario shape')
            priors.append(integer(row[0], 1, 1000000, 'prior weight'))
            arms = []
            for i, raw in enumerate(row[1:]):
                raw = tuple(raw)
                if not 1 <= len(raw) <= 8:
                    raise ValueError('outcome count')
                seen, weights = set(), []
                for v in raw:
                    if len(v) != 3:
                        raise ValueError('outcome shape')
                    cost, label, w = v
                    integer(cost, 1, 10**12, 'cost')
                    integer(w, 1, 1000000, 'outcome weight')
                    if i < 2 and type(label) is not bool:
                        raise ValueError('completion flag')
                    if i == 2 and (not isinstance(label, str) or not 1 <= len(label) <= 64):
                        raise ValueError('proxy label')
                    key = (cost, label)
                    if key in seen:
                        raise ValueError('duplicate outcome')
                    seen.add(key)
                    weights.append((key, w))
                total = sum(w for _, w in weights)
                arms.append(tuple((k, Fraction(w, total)) for k, w in sorted(weights)))
            laws.append(tuple(arms))
        self.prior = tuple(Fraction(w, sum(priors)) for w in priors)
        self.laws = tuple(laws)
        self.failure_penalty = failure_penalty

    def belief(self, weights=None):
        b = self.prior if weights is None else tuple(weights)
        if (len(b) != len(self.prior) or any(type(x) not in (int, Fraction) or x < 0 for x in b)
                or sum(b) != 1):
            raise ValueError('normalized exact belief required')
        return tuple(map(Fraction, b))

    def predict(self, belief, action):
        """Return outcome probability and posterior, with zero mass omitted."""
        b = self.belief(belief)
        if action not in (*ARMS, PROXY):
            raise ValueError('action')
        a = (*ARMS, PROXY).index(action)
        joint = {}
        for i, prior in enumerate(b):
            if not prior:
                continue
            for key, p in self.laws[i][a]:
                joint.setdefault(key, [Fraction(0)]*len(b))[i] = prior*p
        return tuple((key, sum(v), tuple(x/sum(v) for x in v)) for key, v in sorted(joint.items()))

    def condition(self, belief, action, outcome):
        if not isinstance(outcome, (tuple, list)) or len(outcome) != 2 or type(outcome[0]) is not int:
            raise ValueError('outcome')
        if action in ARMS and type(outcome[1]) is not bool:
            raise ValueError('completion flag')
        if action == PROXY and not isinstance(outcome[1], str):
            raise ValueError('proxy label')
        for key, p, posterior in self.predict(belief, action):
            if key == tuple(outcome):
                return dict(status='CONDITIONED', probability=p, belief=posterior)
        return dict(status='MODEL_MISMATCH', probability=Fraction(0), belief=None)

    def loss(self, action, outcome):
        cost, label = outcome
        return cost + (self.failure_penalty if action in ARMS and not label else 0)


def plan(model, *, jobs, proxies=0, belief=None, state_cap=20000, branch_cap=500000):
    """Optimize expected total cost+failure penalty over finite request attempts.

    The proxy consumes a proxy allowance, not a required request. Solve
    outcomes consume one request whether successful or failed. The result
    exposes expected failure count; it is not a completion guarantee.
    Both state and outcome branch evaluations are charged to explicit caps.
    No partially optimized recommendation escapes an exhausted computation.
    """
    integer(jobs, 1, 16, 'jobs')
    integer(proxies, 0, 4, 'proxies')
    integer(state_cap, 1, 100000, 'state cap')
    integer(branch_cap, 1, 2000000, 'branch cap')
    b = model.belief(belief)
    states = branches = 0

    class Limit(Exception):
        pass

    @lru_cache(None)
    def outcomes(prior, action):
        return model.predict(prior, action)

    @lru_cache(None)
    def value(prior, n, k):
        nonlocal states, branches
        if not n:
            return Fraction(0), Fraction(0), None
        if states >= state_cap:
            raise Limit
        states += 1
        candidates = []
        for a in ('compact', 'ordinary') + ((PROXY,) if k else ()):
            cost = failures = Fraction(0)
            for observation, p, posterior in outcomes(prior, a):
                if branches >= branch_cap:
                    raise Limit
                branches += 1
                v, f, _ = value(posterior, n-(a != PROXY), k-(a == PROXY))
                cost += p*(model.loss(a, observation)+v)
                failures += p*(int(a in ARMS and not observation[1])+f)
            candidates.append((cost, failures, a))
        # Primary objective loss, secondary fewer expected failures. On ties
        # prefer a useful request over a proxy, and compact over ordinary.
        return min(candidates, key=lambda x: (x[0], x[1], ('compact','ordinary',PROXY).index(x[2])))

    try:
        v, f, a = value(b, jobs, proxies)
        direct, direct_fail, direct_a = value(b, jobs, 0)
        first = []
        for obs, p, posterior in outcomes(b, a):
            cv, cf, ca = value(posterior, jobs-(a != PROXY), proxies-(a == PROXY))
            first.append(dict(observation=obs, probability=ratio(p), posterior=tuple(map(ratio,posterior)),
                              continuation_cost=ratio(cv), continuation_failures=ratio(cf), next_action=ca))
    except Limit:
        return dict(status='PLANNING_LIMIT', action=None, states=states, branches=branches)
    fixed = {arm: jobs*sum(p*model.loss(arm,o) for o,p,_ in outcomes(b,arm)) for arm in ARMS}
    perfect = jobs*sum(prior*min(sum(p*model.loss(arm,o) for o,p in model.laws[i][j])
                       for j,arm in enumerate(ARMS)) for i,prior in enumerate(b))
    assert perfect <= v <= direct <= min(fixed.values())
    return dict(status='OPTIMAL_DECLARED_STOCHASTIC_MODEL', action=a, jobs=jobs, proxies=proxies,
                expected_loss=ratio(v), expected_failures=ratio(f), no_proxy_loss=ratio(direct),
                no_proxy_failures=ratio(direct_fail), no_proxy_action=direct_a,
                proxy_option_value=ratio(direct-v), perfect_information_loss=ratio(perfect),
                fixed_losses={k:ratio(x) for k,x in fixed.items()}, states=states, branches=branches,
                first_outcomes=tuple(first))
