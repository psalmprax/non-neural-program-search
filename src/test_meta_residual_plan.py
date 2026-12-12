from itertools import product
import random
import pytest
from scientia_x.meta_residual_plan import compile_policy, compile_action_policy, modeled_regret, execute_policy, run_arm, ARMS, STABLE_ARMS, replay_actions
from scientia_x.deep_residual import normal


def oracle(costs, budget=2_000_000):
    # Independent exhaustive enumeration of every productive restart path.
    actions = [(a,c) for a in range(len(costs[0])) for c in sorted({r[a] for r in costs if r[a] is not None})]
    def schedules(alive, prefix):
        if not alive:
            yield prefix
            return
        for a,c in actions:
            failed = [i for i in alive if costs[i][a] is None or costs[i][a]>c]
            if len(failed)<len(alive):
                yield from schedules(failed,prefix+((a,c),))
    def regret(schedule):
        worst=0
        for row in costs:
            total=0
            for a,c in schedule:
                if row[a] is not None and row[a]<=c:
                    total+=1+row[a]
                    break
                total+=1+c
            worst=max(worst,total-min(x for x in row if x is not None))
        return worst
    return min(((regret(s),s) for s in schedules(list(range(len(costs))),())
                if sum(1+c for _,c in s)<=budget),default=None)


def test_exact_schedule_against_exhaustive():
    rng=random.Random(707)
    for _ in range(150):
        costs=[[rng.choice((None,1,2,4,8,16)) for _ in range(3)] for _ in range(rng.randint(1,4))]
        for row in costs:
            if all(x is None for x in row): row[0]=1
        p=compile_policy(costs)
        assert p['worst_regret']==oracle(costs)[0]
        assert p['worst_total']==max(p['scenario_totals'])
        assert modeled_regret(costs,p['schedule'])==p['worst_regret']
        budget=rng.randint(1,35)
        ref=oracle(costs,budget)
        bounded=compile_policy(costs,execution_budget=budget)
        if ref is None:
            assert bounded['status']=='INFEASIBLE_MODEL_BUDGET' and not bounded['schedule']
        else:
            assert bounded['worst_regret']==ref[0] and bounded['required_budget']<=budget
    p=compile_policy(((1,4),(4,1)),planning_cap=1)
    assert p['status']=='PLANNING_LIMIT' and not p['schedule'] and p['worst_regret'] is None


def test_actual_execution_bound_and_miss():
    costs=((2,12,9,5),(16,5,8,12),(8,12,4,6))
    p=compile_policy(costs)
    for row in costs:
        def runner(arm,cap):
            c=row[ARMS.index(arm)]
            return dict(attempts=min(c,cap),complete=c<=cap,fits=('complete',) if c<=cap else ('partial',))
        r=execute_policy(p['schedule'],runner,cap=100)
        assert r['complete'] and r['scheduled_path'] and r['fits']==('complete',)
        assert r['attempts']-min(row)<=p['worst_regret']
    r=execute_policy(((1,3),),lambda a,c:dict(attempts=c,complete=False,fits=('partial',)),cap=10,elastic_final=False)
    assert not r['complete'] and r['attempts']==10 and not r['fits']
    assert r['trace'][-1]['phase']=='fallback'
    # A final elastic run avoids restarting a cap-stable solver when its
    # calibrated completion threshold was too low.
    def missed(arm,cap):
        return dict(attempts=min(cap,7),complete=cap>=7,fits=('complete',))
    rigid=execute_policy(((0,3),),missed,cap=20,elastic_final=False)
    elastic=execute_policy(((0,3),),missed,cap=20)
    assert rigid['attempts']==12 and elastic['attempts']==8
    assert elastic['scheduled_path'] and elastic['fits']==('complete',)
    with pytest.raises(ValueError):
        execute_policy(((0,2),),lambda a,c:dict(attempts=c+1,complete=True,fits=()),cap=10)


def test_real_portfolio_parity_and_bounds():
    rows=tuple(product(range(-2,3),repeat=2))
    targets=tuple(tuple(f(*row) for row in rows) for f in (lambda x,y:x*y,lambda x,y:x*x*y*y))
    rs=[run_arm(a,rows,targets,7,200000) for a in STABLE_ARMS]
    assert all(r['complete'] for r in rs)
    expected=[{normal(e,2) for e in f} for f in rs[0]['fits']]
    assert all([{normal(e,2) for e in f} for f in r['fits']]==expected for r in rs)
    p=compile_policy((tuple(r['attempts'] for r in rs),))
    def runner(a,cap): return run_arm(a,rows,targets,7,cap)
    r=execute_policy(p['schedule'],runner,cap=200000)
    assert r['complete'] and r['attempts']==1+min(x['attempts'] for x in rs)
    assert [{normal(e,2) for e in f} for f in r['fits']]==expected
    for cap in (1,100,1000):
        r=execute_policy(p['schedule'],runner,cap=cap)
        assert r['attempts']<=cap
        assert r['complete']==(r['status']=='COMPLETE')
        if not r['complete']: assert not r['fits']


def test_explicit_cap_sensitive_actions_against_exhaustive():
    rng=random.Random(144)
    actions=((0,4),(1,7),(4,3),(4,9),(3,12))
    for _ in range(100):
        table=tuple(tuple(rng.choice((None,1,cap)) for _,cap in actions) for _ in range(3))
        if any(all(v is None for v in row) for row in table):
            table=tuple(row if any(v is not None for v in row) else (1,)+row[1:] for row in table)
        budget=rng.randint(1,35)
        candidates=[]
        from itertools import permutations
        for n in range(1,4):
            for order in permutations(range(len(actions)),n):
                if sum(1+actions[j][1] for j in order)>budget: continue
                totals=[]
                for row in table:
                    paid=0
                    for j in order:
                        if row[j] is not None:
                            totals.append(paid+1+row[j]-min(v for v in row if v is not None)); break
                        paid+=1+actions[j][1]
                if len(totals)==len(table): candidates.append(max(totals))
        p=compile_action_policy(actions,table,execution_budget=budget)
        if not candidates:
            assert p['status']=='INFEASIBLE_MODEL_BUDGET'
        else:
            assert p['worst_regret']==min(candidates) and p['required_budget']<=budget
            assert replay_actions(actions,table,p['schedule'])==p['scenario_totals']
    # Cap-sensitive final actions must never be stretched even in elastic mode.
    r=execute_policy(((4,3),),lambda a,c:dict(attempts=c,complete=True,fits=()),cap=20)
    assert r['attempts']==4 and r['trace'][0]['cap']==3


def test_nontrivial_budgeted_restart_certificate():
    costs=((64,2,4,64),(8,16,1,8),(2,1,2,4),(16,64,64,32))
    p=compile_policy(costs,execution_budget=22)
    assert p['worst_regret']==6 and p['required_budget']==22
    assert p['schedule']==((1,2),(2,1),(0,16))
    assert compile_policy(costs,execution_budget=20)['worst_regret']==11
    assert compile_policy(costs,execution_budget=17)['status']=='INFEASIBLE_MODEL_BUDGET'
