from fractions import Fraction as F
from itertools import product
import pytest
from scientia_x import empirical_cost as ec, deadline_monitor as dm


def rows(train, cal, audit, future=()):
    out=[]
    for x in (*train,*cal,*audit,*future):
        for arm in ec.ARMS:
            data=None if x=='pending' else (dict(complete=False,status='LIMIT') if x is None else dict(complete=True,status='COMPLETE',cpu_us=x))
            out.append((len(out)+1,'scope',arm,1000,1000,data))
    return out


def fixture(audit, future=()):
    rs=rows([1,2],[3]*9,audit,future)
    model=ec.fit(rs,'scope',train_end=4,calibration_end=22,deadlines_us=(5,10))
    frozen=dm.freeze(model,rs,baseline_end=22+2*len(audit),deadline_us=5)
    return rs,model,frozen


def test_baseline_requires_evidence():
    _,_,f=fixture([1]*6)
    assert all(v['status']=='BASELINE_NOT_ESTABLISHED' for v in f['arms'].values())
    _,_,f=fixture([1]*42)
    assert all(v['status']=='IID_BASELINE_SUPPORTED' and F(*v['pvalue'])==F(9,10)**42 for v in f['arms'].values())
    _,_,f=fixture([1]*41)
    assert all(v['status']=='BASELINE_NOT_ESTABLISHED' for v in f['arms'].values())
    _,_,f=fixture([1]*42+['pending'])
    assert all(v['status']=='BASELINE_PENDING' and v['pvalue'] is None for v in f['arms'].values())


def test_endpoint_and_alarm_replay():
    rs,m,f=fixture([1]*42,[None,20,None]+[1]*20)
    r=dm.monitor(m,f,rs)
    assert r['status']=='RISK_ALARM'
    for a in r['arms'].values():
        assert a['failures']==3 and a['noncompletions']==2 and a['late_completions']==1
        assert a['first_alarm_trial'] is not None and F(*a['evalue'])<80
    assert dm.monitor(m,f,rs[:f['baseline_end']+6])['arms']['ordinary']['first_alarm_trial']==r['arms']['ordinary']['first_alarm_trial']
    assert dm.freeze(m,rs[:f['baseline_end']],baseline_end=f['baseline_end'],deadline_us=5)==f
    rs[22]=(*rs[22][:5],dict(complete=True,status='COMPLETE',cpu_us=2))
    with pytest.raises(ValueError,match='baseline prefix changed'): dm.monitor(m,f,rs)
    with pytest.raises(ValueError,match='binding'): dm.monitor(m,dict(f,digest='invalid'),rs)


def test_pending_cap_and_censoring():
    rs,m,f=fixture([1]*42,[1,'pending',None,None,None])
    r=dm.monitor(m,f,rs)
    assert all(v['processed']==1 and v['status']=='PENDING_RECEIPT' for v in r['arms'].values())
    f=dm.freeze(m,rs,baseline_end=f['baseline_end'],deadline_us=5,monitor_cap=1)
    assert all(v['status']=='MONITOR_CAP_REACHED' for v in dm.monitor(m,f,rs)['arms'].values())
    assert dm.endpoint('WORKER_TERMINATED',0,5)=='NONCOMPLETION'
    assert dm.endpoint('LIMIT',None,5)=='NONCOMPLETION'
    assert dm.endpoint('COMPLETE',6,5)=='LATE_COMPLETION'
    with pytest.raises(ValueError): dm.freeze(m,rs,baseline_end=f['baseline_end'],deadline_us=6)


def test_exact_anytime_null_controls():
    # All Bernoulli paths, checking probability of EVER crossing, not just final value.
    for q in (F(1,10),F(1,5),F(1,2)):
        for alpha in (F(1,20),F(1,5)):
            probability=F(0)
            for path in product((False,True),repeat=8):
                labels=[(i+1,'NONCOMPLETION' if x else 'SUCCESS') for i,x in enumerate(path)]
                r=dm.sequential(labels,risk=q,alpha=alpha,cap=8)
                if r['first_alarm_trial'] is not None:
                    probability+=q**sum(path)*(1-q)**(8-sum(path))
            assert probability<=alpha
    # Conditional supermartingale property even when actual next failure risk <= q.
    for q in (F(1,10),F(1,2)):
        for i in (1,2,3):
            p=q+(1-q)*F(i,4)
            for actual in (0,q/2,q):
                assert actual*p/q+(1-actual)*(1-p)/(1-q)<=1
