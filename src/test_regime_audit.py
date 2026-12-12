from fractions import Fraction as F
from itertools import product
import json
import pytest
from scientia_x import regime_audit as ra


def records(plan, control, treated):
    out=[]
    for a,b,bit in zip(control,treated,plan['order']):
        for v in ((b,a) if bit else (a,b)):
            data=None if v=='pending' else (dict(complete=False,status='LIMIT') if v is None else dict(complete=True,status='COMPLETE',cpu_us=1,wall_us=v))
            out.append((len(out)+1,plan['scope'],plan['arm'],1000,1000,data))
    return out


def test_exact_randomization_null():
    for magnitudes in product((0,1,3),repeat=4):
        ps=[ra.randomization(tuple(a*b for a,b in zip(magnitudes,signs))) for signs in product((-1,1),repeat=4)]
        for alpha in (F(1,16),F(1,4),F(1,2)):
            assert F(sum(p<=alpha for p in ps),len(ps))<=alpha
    assert ra.randomization((1,)*12)==F(1,4096)
    assert ra.randomization((0,)*12)==1


def test_frozen_complete_and_censored():
    plan=ra.freeze('s',arm='compact',pairs=8,cap_us=100,seed=42,intervention='load')
    rs=records(plan,[10]*8,[30]*7+[None])
    r=ra.audit(json.loads(json.dumps(plan)),rs)
    assert r['status']=='INTERVENTION_DEGRADATION_SUPPORTED_IF_DESIGN_HOLDS'
    assert r['pvalue']==(1,256) and r['noncompletions']==1 and r['mean_difference_us']==(115,4)
    assert not r['promote'] and r['recalibration']=='FRESH_SCOPE_AND_INDEPENDENT_VALIDATION_REQUIRED'
    assert ra.audit(plan,records(plan,[10]*8,[10]*8))['pvalue']==(1,1)
    assert ra.audit(plan,records(plan,[30]*8,[10]*8))['pvalue']==(1,1)
    assert ra.audit(plan,rs[:-1])['status']=='INCOMPLETE_EVIDENCE'
    assert ra.audit(plan,records(plan,[10]*8,[30]*7+['pending']))['pvalue'] is None


def test_reject_mismatch():
    p=ra.freeze('s',arm='ordinary',pairs=2,cap_us=100,seed=42,intervention='load')
    rs=records(p,[1,2],[3,4])
    with pytest.raises(ValueError): ra.audit(dict(p,cap_us=20),rs)
    with pytest.raises(ValueError): ra.audit(p,rs+rs[-1:])
    with pytest.raises(ValueError): ra.audit(p,[(*rs[0][:1],'other',*rs[0][2:]),*rs[1:]])
    with pytest.raises(ValueError): ra.freeze('s',arm='ordinary',pairs=17,cap_us=100,seed=42,intervention='load')


def test_recalibration_requires_new_validated_scope():
    from scientia_x import empirical_cost as ec,deadline_monitor as dm
    p=ra.freeze('old',arm='compact',pairs=8,cap_us=100,seed=42,intervention='load')
    old=records(p,[10]*8,[30]*8)
    def candidate(scope,audit_count):
        rs=[]
        for i in range(2+9+audit_count+1):
            for arm in ec.ARMS:
                rs.append((len(rs)+1,scope,arm,1000,1000,dict(complete=True,status='COMPLETE',cpu_us=5,wall_us=10)))
        m=ec.fit(rs,scope,train_end=4,calibration_end=22,deadlines_us=(10,))
        f=dm.freeze(m,rs,baseline_end=22+2*audit_count,deadline_us=10)
        return m,f,rs
    assert ra.review_recalibration(p,old,*candidate('new',6))['status']=='CANDIDATE_EVIDENCE_INSUFFICIENT'
    r=ra.review_recalibration(p,old,*candidate('new',42))
    assert r['status']=='CANDIDATE_EVIDENCE_READY_FOR_REVIEW' and not r['promote']
    with pytest.raises(ValueError): ra.review_recalibration(p,old,*candidate('old',42))
    m,f,rs=candidate('new',42)
    with pytest.raises(ValueError): ra.review_recalibration(p,old,m,dict(f,digest='invalid'),rs)
    assert ra.review_recalibration(p,records(p,[10]*8,[10]*8),m,f,rs)['status']=='REGIME_EVIDENCE_NOT_ESTABLISHED'
