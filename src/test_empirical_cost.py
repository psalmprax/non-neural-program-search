from fractions import Fraction as F
from itertools import product
import pytest
from scientia_x.empirical_cost import fit, evaluate, _quantile


def trial(i, arm, cost, scope='s', status='LIMIT'):
    data = dict(complete=True,status='COMPLETE',cpu_us=cost) if cost is not None else dict(complete=False,status=status)
    return i,scope,arm,1000,1000,data


def data(train, cal, test=()):
    rs=[]
    for x in (*train,*cal,*test):
        for arm in ('ordinary','compact'):
            rs.append(trial(len(rs)+1,arm,x))
    return rs


def test_exact_rank_exchangeability_controls():
    # Every permutation of the held-out position within a finite multiset.
    # Check rank theorem directly, including ties and infinite noncompletion.
    checks=0
    for scores in product((1,2,None), repeat=5):
        for alpha in (F(1,5),F(2,5),F(3,5)):
            errors=0
            for i,score in enumerate(scores):
                _,u=_quantile(scores[:i]+scores[i+1:],alpha)
                errors+=u is not None and (score is None or score>u)
            assert F(errors,len(scores))<=alpha
            checks+=1
    assert checks==729


def test_chronological_freeze_and_failure_endpoints():
    train=[10,20,None,30]; cal=[10]*8+[None]; test=[5,None,40]
    rs=data(train,cal,test)
    m=fit(rs,'s',train_end=8,calibration_end=26,deadlines_us=(10,20,50))
    for a in m['arms'].values():
        assert a['probabilities']==((1,3),(1,2),(2,3))
        assert a['rank']==9 and a['upper_cpu_us'] is None
        assert a['train_noncompletion']==a['calibration_noncompletion']==1
    e=evaluate(m,rs)
    for a in e['arms'].values():
        assert a['evaluation_count']==3 and a['completed']==2
        assert a['coverage'] is None and a['covered'] is None
        assert a['successes_by_deadline']==(1,1,2)
        assert a['brier_by_deadline'][0]==(2,9)
    assert m==fit(rs[:26],'s',train_end=8,calibration_end=26,deadlines_us=(10,20,50))
    rs[0]=trial(1,'ordinary',11)
    with pytest.raises(ValueError,match='prefix changed'): evaluate(m,rs)


def test_finite_coverage_and_no_small_sample_promotion():
    rs=data([1,2],[3]*9,[3,4,None])
    m=fit(rs,'s',train_end=4,calibration_end=22,deadlines_us=(2,3))
    assert all(a['upper_cpu_us']==3 for a in m['arms'].values())
    assert all(a['coverage']==(1,3) for a in evaluate(m,rs)['arms'].values())
    small=fit(rs[:8],'s',train_end=4,calibration_end=8,deadlines_us=(3,))
    assert all(a['upper_cpu_us'] is None and a['rank']==3 for a in small['arms'].values())
    with pytest.raises(ValueError): fit(rs,'s',train_end=3,calibration_end=22,deadlines_us=(3,2))
    with pytest.raises(ValueError): fit(rs,'s',train_end=4,calibration_end=22,deadlines_us=(3,3))
    with pytest.raises(ValueError): evaluate(dict(m,digest='invalid'),rs)
    with pytest.raises(ValueError): evaluate(m,rs+[rs[-1]])


def test_scope_and_pending_are_not_dropped():
    rs=data([1,2],[3]*9,[3,None])
    rs[4]=(5,'s','ordinary',1000,1000,None)
    rs.append(trial(len(rs)+1,'ordinary',2,scope='other'))
    m=fit(rs,'s',train_end=4,calibration_end=22,deadlines_us=(3,))
    assert m['arms']['ordinary']['upper_cpu_us'] is None
    assert m['arms']['compact']['upper_cpu_us']==3
    assert evaluate(m,rs)['arms']['ordinary']['evaluation_count']==2
    rs[4]=trial(5,'ordinary',2)
    with pytest.raises(ValueError,match='prefix changed'): evaluate(m,rs)
