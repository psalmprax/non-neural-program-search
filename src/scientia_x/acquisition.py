"""Finite-horizon acquisition economics; conditional models, not CPU forecasts.

No automatically launched calibration. The finite model assumes fixed exact
positive costs over repeated required solves, identical observations for
calibration and useful solves, and a declared discrete prior.
"""
from functools import lru_cache
from fractions import Fraction

ARMS=('ordinary','compact')


def _int(x,lo,hi,name):
    if type(x) is not int or not lo<=x<=hi: raise ValueError(name)
    return x


def _scenarios(scenarios):
    ss=tuple(tuple(s) for s in scenarios)
    if not 1<=len(ss)<=12 or any(len(s)!=3 for s in ss): raise ValueError('scenarios')
    for a,b,w in ss:
        _int(a,1,10**12,'ordinary cost'); _int(b,1,10**12,'compact cost'); _int(w,1,10**6,'weight')
    if len({s[:2] for s in ss})!=len(ss): raise ValueError('duplicate cost scenario')
    return ss


def _ratio(x,w):
    q=Fraction(x,w)
    return (q.numerator,q.denominator)


def compile_policy(scenarios,*,horizon,acquisition_overhead=0,state_cap=100000):
    """Exact Bayes expected cost over a declared finite deterministic model.

    Scenario rows (ordinary_cost, compact_cost, positive integer prior weight).
    The cost of the selected useful solve is observed exactly. Every action
    completes one required job. A standalone calibration observes the same
    cost without completing a job and also pays nonnegative overhead.
    Integer weighted sums avoid rounding and a capped computation abstains.
    """
    ss=_scenarios(scenarios); _int(horizon,1,128,'horizon')
    _int(acquisition_overhead,0,10**12,'acquisition overhead'); _int(state_cap,1,1000000,'state cap')
    full=(1<<len(ss))-1; visits=0
    class Limit(Exception): pass
    def indices(mask): return (i for i in range(len(ss)) if mask>>i&1)
    @lru_cache(None)
    def weight(mask): return sum(ss[i][2] for i in indices(mask))
    @lru_cache(None)
    def step(mask,a):
        groups={}; cost=0
        for i in indices(mask):
            v=ss[i][a]; groups[v]=groups.get(v,0)|(1<<i); cost+=v*ss[i][2]
        return cost,tuple(sorted(groups.items()))
    @lru_cache(None)
    def best(mask,n):
        nonlocal visits
        if not n: return (0,1)
        if visits>=state_cap: raise Limit
        visits+=1
        values=[]
        for a in range(2):
            cost,groups=step(mask,a)
            values.append((cost+sum(best(g,n-1)[0] for _,g in groups),a))
        # Prefer compact on exact ties, not on worse expected cost.
        return min(values,key=lambda x:(x[0],-x[1]))
    try:
        optimal,a=best(full,horizon)
        extra=[]
        for j in range(2):
            cost,groups=step(full,j)
            extra.append(cost+acquisition_overhead*weight(full)+sum(best(g,horizon)[0] for _,g in groups))
        if min(extra)<optimal: raise AssertionError('standalone calibration dominance')
        _,groups=step(full,a)
        branches=tuple(dict(observed_cost=v,scenario_indices=tuple(indices(g)),
                      remaining_expected_cost=_ratio(best(g,horizon-1)[0],weight(g))) for v,g in groups)
    except Limit:
        return dict(status='PLANNING_LIMIT',states=visits,mode=None)
    w=weight(full); static=[horizon*step(full,j)[0] for j in range(2)]
    perfect=horizon*sum(min(a,b)*p for a,b,p in ss)
    return dict(status='OPTIMAL_DECLARED_FINITE_MODEL',mode=ARMS[a],states=visits,horizon=horizon,
                expected_cost=_ratio(optimal,w),static_costs={ARMS[j]:_ratio(static[j],w) for j in range(2)},
                perfect_information_cost=_ratio(perfect,w),expected_saving_vs_compact=_ratio(static[1]-optimal,w),
                expected_learning_value=_ratio(min(static)-optimal,w),
                standalone_calibration_costs={ARMS[j]:_ratio(extra[j],w) for j in range(2)},
                extra_calibration_justified=False,branches=branches)


def condition(scenarios,mode,observed_cost):
    """Exact model conditioning; unseen timings are an explicit mismatch."""
    ss=_scenarios(scenarios)
    if mode not in ARMS: raise ValueError('mode')
    _int(observed_cost,0,10**12,'observation')
    kept=tuple(s for s in ss if s[ARMS.index(mode)]==observed_cost)
    return dict(status='CONDITIONED' if kept else 'MODEL_MISMATCH',scenarios=kept)


def screen(choice,*,horizon,acquisition_cost_us):
    """Descriptive amortization sensitivity under the observed extrema.

    The prospective incremental acquisition cost is declared by the caller;
    it is not inferred from prior runs. No extra trial is authorized here.
    """
    _int(horizon,1,10**6,'horizon'); _int(acquisition_cost_us,0,10**15,'acquisition cost')
    out=dict(horizon=horizon,acquisition_cost_us=acquisition_cost_us,extra_trials=0,
             scope='OBSERVED_RANGE_SENSITIVITY_NOT_PREDICTION',mode=choice['mode'])
    if choice.get('blocked') or choice['mode'] is None:
        return dict(out,status='PROFILE_BLOCKED')
    p=choice['profiles']
    if any(p[a]['uncertain'] or p[a]['samples']<choice['min_samples'] or p[a]['observed_range'] is None for a in ARMS):
        return dict(out,status='INSUFFICIENT_OR_UNCERTAIN_EVIDENCE')
    lo,hi=p['ordinary']['observed_range']; clo,chi=p['compact']['observed_range']
    optimistic=max(0,chi-lo); pessimistic=max(0,clo-hi)
    # Strictly positive net saving, not merely equality.
    earliest=acquisition_cost_us//optimistic+1 if optimistic else None
    conservative=acquisition_cost_us//pessimistic+1 if pessimistic else None
    label='NO_POSITIVE_NET_SAVING_WITHIN_OBSERVED_RANGE_MODEL' if horizon*optimistic<=acquisition_cost_us else 'POSSIBLE_NOT_ESTABLISHED'
    if conservative is not None and horizon>=conservative: label='POSITIVE_NET_SAVING_IF_RANGE_MODEL_HOLDS'
    return dict(out,status=label,optimistic_per_solve_us=optimistic,pessimistic_per_solve_us=pessimistic,
                earliest_break_even_solves=earliest,conservative_break_even_solves=conservative,
                optimistic_net_us=horizon*optimistic-acquisition_cost_us)


def solve_required(store,catalog,rows,targets,size,*,horizon,acquisition_cost_us,
                   objective='cpu_us',min_samples=3,margin_bps=500,**configuration):
    """Use actual scoped profiles; execute at most one required solve.

    No finite model is silently fitted to timing samples. The screen is an
    advisory sensitivity analysis, not a physical strategy certificate.
    """
    from . import physical_profiles as pp
    scope=pp.context(catalog,rows,targets,size,**configuration)[0]
    choice=store.choose(scope,objective=objective,min_samples=min_samples,margin_bps=margin_bps)
    gate=screen(choice,horizon=horizon,acquisition_cost_us=acquisition_cost_us)
    if choice['mode'] is None:
        return dict(status='PROFILE_BLOCKED',complete=False,fits=(),decision=choice,acquisition=gate)
    r=store.trial(catalog,rows,targets,size,mode=choice['mode'],**configuration)
    if r['scope']!=scope:
        from .cost_profiles import ProfileConflict
        raise ProfileConflict('physical scope changed before required solve')
    return dict(r,decision=choice,acquisition=gate)
