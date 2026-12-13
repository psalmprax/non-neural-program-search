"""Exact minimax-regret restart schedules for a bounded complete-search portfolio.

Calibration is explicit, offline work. Optimality is conditional on the supplied
cost scenarios and the conservative failure-charge model, not an unknown task.
"""
from functools import lru_cache
from .deep_residual import search, _bounded
from .global_batch_plan import search_batch

STABLE_ARMS = ('separate_fixed', 'separate_global', 'shared_scan', 'shared_global')
ARMS = STABLE_ARMS + ('separate_adaptive',)
MAX_BUDGET = 2_000_000


class PlanningLimit(Exception):
    pass


def compile_policy(costs, *, planning_cap=100_000, execution_budget=MAX_BUDGET):
    """Minimize worst additive regret vs a clairvoyant single portfolio run.

    costs[s][a] is a cap-stable completion cost, or None (unavailable).
    An action pays one selection unit and either its actual completion cost
    or its entire allocated cap on failure (a conservative charge).
    Failure eliminates only scenarios predicted to complete. Caps need only
    be observed completion thresholds. The only outcome before completion
    is failure, so an optimal deterministic policy is a restart sequence.
    """
    costs = tuple(tuple(row) for row in costs)
    if not 1 <= len(costs) <= 12 or not 1 <= len(costs[0]) <= 4:
        raise ValueError('scenario/strategy count')
    if type(planning_cap) is not int or not 1 <= planning_cap <= 1_000_000:
        raise ValueError('planning cap')
    if type(execution_budget) is not int or not 1 <= execution_budget <= MAX_BUDGET:
        raise ValueError('execution budget')
    m = len(costs[0])
    if any(len(r) != m or not any(c is not None for c in r) or
           any(c is not None and (type(c) is not int or not 1 <= c <= MAX_BUDGET) for c in r)
           for r in costs):
        raise ValueError('invalid cost matrix')
    actions = tuple((a, cap) for a in range(m) for cap in sorted({r[a] for r in costs if r[a] is not None}))
    outcomes = tuple(tuple(row[a] if row[a] is not None and row[a] <= cap else None
                           for a, cap in actions) for row in costs)
    return compile_action_policy(actions, outcomes, planning_cap=planning_cap,
                                 execution_budget=execution_budget)


def compile_action_policy(actions, outcomes, *, planning_cap=100_000, execution_budget=MAX_BUDGET):
    """Exact policy over explicit (arm, cap) outcomes, including cap-sensitive arms.

    Outcome cost None denotes noncompletion at that action's cap. No monotonic
    runtime assumption is made across actions. Use rigid execution for this model.
    Optimality is relative to the declared action table, not unmeasured caps.
    """
    actions = tuple(tuple(a) for a in actions)
    outcomes = tuple(tuple(r) for r in outcomes)
    if not 1<=len(actions)<=64 or any(len(a)!=2 or type(a[0]) is not int or
            not 0<=a[0]<len(ARMS) or type(a[1]) is not int or
            not 1<=a[1]<=MAX_BUDGET for a in actions) or len(set(actions))!=len(actions):
        raise ValueError('action table')
    if not 1<=len(outcomes)<=12 or any(len(r)!=len(actions) or
            not any(c is not None for c in r) or any(c is not None and
            (type(c) is not int or not 1<=c<=actions[j][1]) for j,c in enumerate(r)) for r in outcomes):
        raise ValueError('outcome table')
    if type(planning_cap) is not int or not 1<=planning_cap<=1_000_000:
        raise ValueError('planning cap')
    if type(execution_budget) is not int or not 1<=execution_budget<=MAX_BUDGET:
        raise ValueError('execution budget')
    best = tuple(min(c for c in row if c is not None) for row in outcomes)
    work = 0

    @lru_cache(None)
    def dp(mask, budget):
        nonlocal work
        result = None
        for j, (a, cap) in enumerate(actions):
            if work >= planning_cap:
                raise PlanningLimit
            work += 1
            if cap+1 > budget:
                continue
            success = tuple(i for i,row in enumerate(outcomes) if mask & (1 << i) and row[j] is not None)
            if not success:
                continue
            remaining = mask ^ sum(1 << i for i in success)
            worst = max(1 + outcomes[i][j] - best[i] for i in success)
            tail = ()
            if remaining:
                continuation = dp(remaining, budget-1-cap)
                if continuation is None:
                    continue
                regret, tail = continuation
                worst = max(worst, 1 + cap + regret)
            candidate = (worst, ((a,cap),) + tail)
            if result is None or candidate < result:
                result = candidate
        return result

    try:
        optimum = dp((1 << len(outcomes))-1, execution_budget)
    except PlanningLimit:
        return dict(status='PLANNING_LIMIT', planning_attempts=work, schedule=(), worst_regret=None)
    if optimum is None:
        return dict(status='INFEASIBLE_MODEL_BUDGET', planning_attempts=work, schedule=(), worst_regret=None)
    regret,schedule = optimum
    totals = replay_actions(actions,outcomes,schedule)
    reservation = sum(1+cap for _,cap in schedule)
    assert max(t-b for t,b in zip(totals,best))==regret and reservation<=execution_budget
    return dict(status='OPTIMAL_FINITE_REGRET_MODEL', planning_attempts=work,
                schedule=schedule,worst_regret=regret,required_budget=reservation,
                execution_budget=execution_budget,worst_total=max(totals),scenario_totals=totals)


def replay_actions(actions, outcomes, schedule):
    """Replay explicit action outcomes, independent of the DP."""
    lookup={a:i for i,a in enumerate(actions)}
    totals=[]
    for row in outcomes:
        paid=0
        for a,cap in schedule:
            cost=row[lookup[a,cap]]
            paid+=1
            if cost is not None:
                totals.append(paid+cost)
                break
            paid+=cap
        else:
            raise ValueError('uncovered scenario')
    return tuple(totals)


def modeled_totals(costs, schedule):
    """Replay conservative costs for each scenario independently of the DP."""
    totals = []
    for row in costs:
        paid = 0
        for arm, cap in schedule:
            cost = row[arm]
            paid += 1
            if cost is not None and cost <= cap:
                paid += cost
                totals.append(paid)
                break
            paid += cap
        else:
            raise ValueError('uncovered scenario')
    return tuple(totals)


def modeled_regret(costs, schedule):
    return max(t-min(c for c in row if c is not None)
               for t,row in zip(modeled_totals(costs,schedule),costs))


def run_arm(arm, rows, targets, max_nodes, cap):
    """All arms require complete exact hypotheses; no first-fit promotion."""
    if arm not in ARMS or type(cap) is not int or not 1 <= cap <= MAX_BUDGET:
        raise ValueError('strategy/budget')
    if type(max_nodes) is not int or max_nodes not in (3,5,7,9,11):
        raise ValueError('node limit')
    if not rows or len(rows)>64 or not 1<=len(rows[0])<=2:
        raise ValueError('rows')
    if any(len(r)!=len(rows[0]) or any(not _bounded(x,100) for x in r) for r in rows):
        raise ValueError('exact bounded rows')
    targets=tuple(tuple(t) for t in targets)
    if not 1<=len(targets)<=16 or any(len(t)!=len(rows) or any(not _bounded(x,10**12) for x in t) for t in targets):
        raise ValueError('exact bounded targets')
    if len(set(targets))!=len(targets):
        raise ValueError('distinct target columns required')
    if arm.startswith('shared'):
        r = search_batch(rows, targets, max_nodes=max_nodes, cap=cap,
                         optimize=arm == 'shared_global')
        return dict(complete=r['complete'], attempts=r['attempts'], fits=r['fits'])
    fits, spent = [], 0
    for target in targets:
        if spent == cap:
            return dict(complete=False, attempts=spent, fits=tuple(fits))
        r = search(rows,target,max_nodes=max_nodes,cap=min(200_000,cap-spent),
                   inverse=True,inverse_multiply=True,global_plan=arm=='separate_global',
                   adaptive_multiply=arm=='separate_adaptive')
        spent += r['attempts']
        fits.append(r['fits'])
        if not r['complete']:
            return dict(complete=False, attempts=spent, fits=tuple(fits))
    return dict(complete=True, attempts=spent, fits=tuple(fits))


def execute_policy(schedule, runner, *, cap, fallback=0, elastic_final=True):
    """Run compiled schedule without consulting scenario labels or target ASTs.

    Actual spent attempts, including failed launches and one unit per
    dispatch, count toward cap. A miss may trigger a separately labeled
    fallback; the model guarantee does not apply to a truncated/fallback run.
    Incomplete hypotheses from different executions are never promoted.
    """
    schedule = tuple(tuple(x) for x in schedule)
    if type(cap) is not int or not 1 <= cap <= MAX_BUDGET:
        raise ValueError('execution cap')
    if type(elastic_final) is not bool:
        raise ValueError('elastic final flag')
    if type(fallback) is not int or not 0 <= fallback < len(ARMS):
        raise ValueError('fallback arm')
    if len(schedule)>12 or any(len(x)!=2 or type(x[0]) is not int or not 0<=x[0]<len(ARMS)
                                or type(x[1]) is not int or not 1<=x[1]<=MAX_BUDGET for x in schedule):
        raise ValueError('schedule')
    spent = 0
    trace = []
    def launch(arm, limit, phase):
        nonlocal spent
        spent += 1
        r = runner(ARMS[arm], limit)
        if type(r['attempts']) is not int or not 0<=r['attempts']<=limit:
            raise ValueError('runner violated budget')
        spent += r['attempts']
        trace.append(dict(arm=ARMS[arm], cap=limit, attempts=r['attempts'],
                          complete=bool(r['complete']), phase=phase))
        if r['complete']:
            return dict(status='COMPLETE',complete=True,attempts=spent,trace=tuple(trace),
                        fits=r['fits'],scheduled_path=(phase=='policy'))
    # For cap-stable arms the last action already covers all remaining model
    # scenarios; increasing its cap cannot change any modeled success cost.
    # Out-of-profile failures may instead consume the remaining budget.
    for i, (arm, limit) in enumerate(schedule):
        if cap-spent < limit+1:
            break
        if elastic_final and i == len(schedule)-1 and ARMS[arm] in STABLE_ARMS:
            limit = cap-spent-1
        result = launch(arm,limit,'policy')
        if result is not None:
            return result
    if cap-spent > 1:
        result = launch(fallback,cap-spent-1,'fallback')
        if result is not None:
            return result
    return dict(status='LIMIT',complete=False,attempts=spent,trace=tuple(trace),fits=(),scheduled_path=False)
