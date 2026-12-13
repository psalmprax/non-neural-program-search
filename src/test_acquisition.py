"""Finite acquisition policy, empirical amortization and fresh-solve integration."""
from fractions import Fraction
import random
import shutil
import sys
import pytest

from scientia_x.acquisition import compile_policy, condition, screen, solve_required


def exhaustive(ss,h):
    if not h: return Fraction(0)
    totals=[]
    for arm in range(2):
        total=Fraction(0)
        weight=sum(s[2] for s in ss)
        for obs in {s[arm] for s in ss}:
            sub=[s for s in ss if s[arm]==obs]
            total+=Fraction(sum(s[2] for s in sub),weight)*(obs+exhaustive(sub,h-1))
        totals.append(total)
    return min(totals)


def test_finite_policy_against_exhaustive_oracle():
    rng=random.Random(15153)
    for _ in range(300):
        pairs=rng.sample([(a,b) for a in range(1,9) for b in range(1,9)],rng.randrange(1,6))
        ss=[(*p,rng.randrange(1,7)) for p in pairs]
        h=rng.randrange(1,5)
        r=compile_policy(ss,horizon=h,acquisition_overhead=rng.randrange(6))
        assert Fraction(*r['expected_cost'])==exhaustive(ss,h)
        assert Fraction(*r['perfect_information_cost'])<=Fraction(*r['expected_cost'])<=min(
            Fraction(*x) for x in r['static_costs'].values())
        assert all(Fraction(*v)>=Fraction(*r['expected_cost']) for v in r['standalone_calibration_costs'].values())
        assert not r['extra_calibration_justified']
        for branch in r['branches']:
            c=condition(ss,r['mode'],branch['observed_cost'])
            assert c['status']=='CONDITIONED'
            assert c['scenarios']==tuple(ss[j] for j in branch['scenario_indices'])
        assert condition(ss,r['mode'],999)['status']=='MODEL_MISMATCH'


def test_horizon_changes_useful_exploration_and_caps():
    ss=[(1,10,1),(20,10,3)]
    assert compile_policy(ss,horizon=1)['mode']=='compact'
    r=compile_policy(ss,horizon=5)
    assert r['mode']=='ordinary' and r['expected_cost']==(185,4)
    assert r['expected_learning_value']==(15,4)
    assert r['standalone_calibration_costs']==dict(ordinary=(54,1),compact=(225,4))
    r=compile_policy(ss,horizon=5,state_cap=1)
    assert r['status']=='PLANNING_LIMIT' and r['mode'] is None
    with pytest.raises(ValueError): compile_policy([(1,2,1),(1,2,2)],horizon=1)
    with pytest.raises(ValueError): compile_policy([(1,2,1)],horizon=True)
    with pytest.raises(ValueError): condition(ss,'ordinary',-1)


def choice(a=(10,20),b=(15,30)):
    return dict(mode='compact',min_samples=3,objective='cpu_us',
                profiles=dict(ordinary=dict(samples=3,uncertain=0,observed_range=a),
                              compact=dict(samples=3,uncertain=0,observed_range=b)))


def test_range_screen():
    c=choice()
    for i in range(1,201):
        r=screen(c,horizon=i,acquisition_cost_us=20*i)
        assert r['status']=='NO_POSITIVE_NET_SAVING_WITHIN_OBSERVED_RANGE_MODEL'
        assert r['earliest_break_even_solves']==i+1 and r['extra_trials']==0
        r=screen(c,horizon=i,acquisition_cost_us=0)
        assert r['status']=='POSSIBLE_NOT_ESTABLISHED' and r['conservative_break_even_solves'] is None
    r=screen(choice((10,20),(30,40)),horizon=11,acquisition_cost_us=100)
    assert r['status']=='POSITIVE_NET_SAVING_IF_RANGE_MODEL_HOLDS'
    assert r['conservative_break_even_solves']==11
    c['profiles']['ordinary']['uncertain']=1
    assert screen(c,horizon=100,acquisition_cost_us=0)['status']=='INSUFFICIENT_OR_UNCERTAIN_EVIDENCE'
    assert screen(dict(c,blocked=True),horizon=100,acquisition_cost_us=0)['status']=='PROFILE_BLOCKED'


@pytest.mark.skipif(sys.platform!='linux' or not shutil.which('prlimit') or not shutil.which('timeout'),
                    reason='Linux metered worker required')
def test_required_solves_do_not_launch_calibration(tmp_path):
    from scientia_x import physical_profiles as pp,resumable_catalog as rc
    from scientia_x.cost_profiles import signature
    from scientia_x.meta_residual_plan import run_arm
    rows=((0,0),(1,0),(0,1)); targets=((0,1,1),(0,0,0))
    cat=tmp_path/'catalog.db'
    assert rc.advance(cat,2,5,budget=200000)['complete']
    path=tmp_path/'profiles.db'
    limits=dict(cpu_budget_us=30_000_000,wall_budget_us=60_000_000,max_trials=3)
    ref=run_arm('shared_scan',rows,targets,7,200000)
    assert ref['complete']
    costs=[]
    for i in range(3):
        store=pp.Profiles(path,**limits)
        r=solve_required(store,cat,rows,targets,7,horizon=10,acquisition_cost_us=300000,
                         budget=10000,cpu=5,wall_ms=10000)
        assert r['complete'] and r['attempts']==1072
        assert signature(r,rows,targets)==signature(ref,rows,targets)
        assert r['profile_account']['trials']==i+1
        assert r['acquisition']['extra_trials']==0
        assert r['acquisition']['status']=='INSUFFICIENT_OR_UNCERTAIN_EVIDENCE'
        costs.append(r['observation']['cpu_us'])
        assert r['profile_account']['cpu_accounted_us']==sum(costs)
    r=solve_required(store,cat,rows,targets,7,horizon=10,acquisition_cost_us=300000,
                     budget=10000,cpu=5,wall_ms=10000)
    assert r['status']=='PROFILE_RESERVATION_LIMIT' and not r['fits']
    assert r['profile_account']['trials']==3
