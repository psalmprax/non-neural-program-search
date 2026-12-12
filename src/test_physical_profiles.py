"""Physical profiles: conservative selection, bounded trials and mathematical parity."""
from concurrent.futures import ThreadPoolExecutor
import shutil
import sqlite3
import subprocess
import sys
import threading

import pytest

from scientia_x import physical_profiles as pp, metered_fused as mf, resumable_catalog as rc
from scientia_x.cost_profiles import ProfileConflict, signature
from scientia_x.meta_residual_plan import run_arm

pytestmark=pytest.mark.skipif(sys.platform!='linux' or not shutil.which('prlimit') or
                             not shutil.which('timeout'),reason='Linux util-linux/coreutils limits required')

ROWS=((0,0),(1,0),(0,1))
TARGETS=((0,1,1),(0,0,0))
KW=dict(budget=10000,cpu=5,wall_ms=10000)
LIMITS=dict(cpu_budget_us=30_000_000,wall_budget_us=60_000_000,max_trials=20)


def catalog(tmp_path):
    p=tmp_path/'catalog.db'
    assert rc.advance(p,2,5,budget=200000)['complete']
    return p


def test_observed_range_policy():
    def d(x,y=None):
        return dict(complete=True,cpu_us=x,elapsed_us=x if y is None else y)
    for i in range(1,201):
        rs=[('ordinary',d(i+j)) for j in range(3)]+[('compact',d(2*i+10+j)) for j in range(3)]
        assert pp.decision(rs)['mode']=='ordinary'
        assert pp.decision(rs)['selection']=='SEPARATED_OBSERVED_RANGES'
        assert pp.decision(rs+[('ordinary',None)])['selection']=='FAILURE_OR_PENDING_STATIC_FALLBACK'
        assert pp.decision([('ordinary',d(i))])['selection']=='OVERLAPPING_OR_INSUFFICIENT_EVIDENCE'
        assert pp.decision([('ordinary',d(i)),('compact',d(i))]*3)['mode']=='compact'
    rs=[('ordinary',d(10,30)),('compact',d(20,10))]*3
    assert pp.decision(rs,objective='cpu_us')['mode']=='ordinary'
    assert pp.decision(rs,objective='elapsed_us')['mode']=='compact'
    assert pp.decision([])['selection']=='UNMEASURED_STATIC_FALLBACK'
    assert pp.decision(rs+[('compact',dict(complete=False))])['selection']=='FAILURE_OR_PENDING_STATIC_FALLBACK'
    with pytest.raises(ValueError): pp.decision(rs,objective='rss')


def test_actual_metered_profiles_and_reopen(tmp_path):
    cat=catalog(tmp_path); path=tmp_path/'profiles.db'
    s=pp.Profiles(path,**LIMITS)
    scope=pp.context(cat,ROWS,TARGETS,7,**KW)[0]
    assert s.choose(scope)['selection']=='UNMEASURED_STATIC_FALLBACK'
    ref=run_arm('shared_scan',ROWS,TARGETS,7,200000)
    assert ref['complete']
    expected=signature(ref,ROWS,TARGETS)
    observations=[]
    for i in range(3):
        for arm in pp.ARMS[i%2:]+pp.ARMS[:i%2]:
            r=s.trial(cat,ROWS,TARGETS,7,mode=arm,**KW)
            assert r['complete'] and r['scope']==scope and r['attempts']==1072
            assert signature(r,ROWS,TARGETS)==expected==r['observation']['signature']
            observations.append(r['observation'])
    s=pp.Profiles(path,**LIMITS)
    choice=s.choose(scope)
    assert all(v['samples']==3 and v['uncertain']==0 for v in choice['profiles'].values())
    assert choice['cpu_accounted_us']==sum(o['cpu_us'] for o in observations)
    assert choice['wall_accounted_us']==sum(o['wall_us'] for o in observations)
    r=s.solve(cat,ROWS,TARGETS,7,**KW)
    assert r['complete'] and r['decision']==choice and r['mode']==choice['mode']
    assert signature(r,ROWS,TARGETS)==expected and r['profile_account']['trials']==7
    changed=pp.context(cat,ROWS[::-1],tuple(t[::-1] for t in TARGETS),7,**KW)[0]
    for key in (changed,pp.context(cat,ROWS,TARGETS,7,**(KW|dict(capacity=0)))[0],
                pp.context(cat,ROWS,TARGETS,7,**(KW|dict(epoch='new-epoch')))[0]):
        assert key!=scope and s.choose(key)['selection']=='UNMEASURED_STATIC_FALLBACK'
    with pytest.raises(ProfileConflict): pp.Profiles(path,**(LIMITS|dict(max_trials=21)))
    with sqlite3.connect(path) as db:
        db.execute("UPDATE profile_trials SET checksum='bad' WHERE id=1")
    with pytest.raises(ProfileConflict): s.choose(scope)


def test_supervisor_exit_keeps_portfolio_reservation(tmp_path):
    cat=catalog(tmp_path); path=tmp_path/'crash.db'
    limits=dict(cpu_budget_us=10_000_000,wall_budget_us=20_000_000,max_trials=4)
    s=pp.Profiles(path,**limits)
    code="""import os,sys
from scientia_x import physical_profiles as pp, metered_fused as mf
mf.advance=lambda *a,**k:os._exit(73)
s=pp.Profiles(sys.argv[2],cpu_budget_us=10000000,wall_budget_us=20000000,max_trials=4)
s.trial(sys.argv[1],((0,0),(1,0),(0,1)),((0,1,1),(0,0,0)),7,
        mode='ordinary',budget=10000,cpu=5,wall_ms=10000)
"""
    child=subprocess.run([sys.executable,'-c',code,str(cat),str(path)],timeout=30)
    assert child.returncode==73
    scope=pp.context(cat,ROWS,TARGETS,7,**KW)[0]
    choice=s.choose(scope)
    assert choice['selection']=='FAILURE_OR_PENDING_STATIC_FALLBACK'
    assert choice['cpu_accounted_us']==5_000_000 and choice['wall_accounted_us']==10_000_000
    r=s.solve(cat,ROWS,TARGETS,7,**KW)
    assert r['complete'] and r['attempts']==1072
    assert r['profile_account']['cpu_accounted_us']==5_000_000+r['measured']['cpu_us']
    assert r['profile_account']['wall_accounted_us']==10_000_000+r['measured']['wall_us']
    z=s.solve(cat,ROWS,TARGETS,7,**KW)
    assert z['status']=='PROFILE_RESERVATION_LIMIT' and not z['fits']


def fake_complete():
    m=dict(cpu_us=100_000,wall_us=200_000,peak_rss_kib=100)
    return dict(status='COMPLETE',complete=True,attempts=100,launches=1,unsettled_or_failed=0,
                cpu_accounted_us=m['cpu_us'],wall_accounted_us=m['wall_us'],measured=m,
                fits=[ [('add',('var',0),('var',1))], [('const',0)] ])


def test_quarantine_and_failures(tmp_path,monkeypatch):
    cat=catalog(tmp_path)
    for label,bad in (
        ('HYPOTHESIS_DISAGREEMENT',dict(fake_complete(),fits=[[],[]])),
        ('INVALID_HYPOTHESES',dict(fake_complete(),fits=[[('const',1)],[]])),
        ('ENVELOPE_OVERRUN',dict(status='ENVELOPE_OVERRUN',complete=False,fits=[])),
    ):
        path=tmp_path/(label+'.db')
        s=pp.Profiles(path,**LIMITS)
        monkeypatch.setattr(mf,'advance',lambda *a,**k:fake_complete())
        first=s.trial(cat,ROWS,TARGETS,7,mode='ordinary',**KW)
        assert first['complete']
        monkeypatch.setattr(mf,'advance',lambda *a,**k:bad)
        r=s.trial(cat,ROWS,TARGETS,7,mode='compact',**KW)
        assert r['status']==label and not r['complete'] and not r['fits']
        assert r['profile_account']['cpu_accounted_us']==5_100_000
        s=pp.Profiles(path,**LIMITS)
        choice=s.choose(first['scope'])
        assert choice['blocked_reason']==label and choice['mode'] is None
        assert s.solve(cat,ROWS,TARGETS,7,**KW)['status']=='PROFILE_BLOCKED'
    s=pp.Profiles(tmp_path/'failed.db',**LIMITS)
    monkeypatch.setattr(mf,'advance',lambda *a,**k:dict(status='WORKER_TERMINATED',complete=False,fits=[]))
    r=s.trial(cat,ROWS,TARGETS,7,mode='ordinary',**KW)
    assert r['profile_account']['cpu_accounted_us']==5_000_000
    assert s.choose(r['scope'])['selection']=='FAILURE_OR_PENDING_STATIC_FALLBACK'
    assert not r['profile_account']['blocked']


def test_concurrent_budget_and_trial_count(tmp_path,monkeypatch):
    cat=catalog(tmp_path)
    s=pp.Profiles(tmp_path/'concurrent.db',cpu_budget_us=5_000_000,
                  wall_budget_us=10_000_000,max_trials=1)
    entered=threading.Event(); release=threading.Event()
    def mock(*a,**k):
        entered.set()
        assert release.wait(10)
        return fake_complete()
    monkeypatch.setattr(mf,'advance',mock)
    def call():
        return s.trial(cat,ROWS,TARGETS,7,mode='ordinary',**KW)
    with ThreadPoolExecutor(max_workers=2) as pool:
        future=pool.submit(call)
        try:
            assert entered.wait(10)
            blocked=call()
            assert blocked['status']=='PROFILE_RESERVATION_LIMIT' and blocked['profile_account']['trials']==1
            assert blocked['profile_account']['cpu_accounted_us']==5_000_000
        finally:
            release.set()
        r=future.result(timeout=15)
    assert r['complete'] and r['profile_account']['cpu_accounted_us']==100_000
    assert call()['status']=='PROFILE_RESERVATION_LIMIT'
    with pytest.raises(ProfileConflict): pp.Profiles(cat,**LIMITS)
