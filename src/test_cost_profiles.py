from fractions import Fraction
from itertools import product
import pytest
from scientia_x import cost_profiles as cp

ROWS=tuple(product(range(-2,3),repeat=2))
TARGETS=(tuple(x*y for x,y in ROWS),tuple(x*x*y*y for x,y in ROWS))
ACTIONS=tuple((a,20000) for a in cp.ARMS)


def test_persistent_incremental_calibration(tmp_path):
    path=tmp_path/'costs.db'
    with cp.Profiles(path) as s:
        cold=cp.solve_profiled(s,ROWS,TARGETS,7,ACTIONS,budget=20001)
        assert cold['complete'] and cold['selection']=='UNMEASURED_BASELINE'
        partial=cp.calibrate(s,ROWS,TARGETS,7,ACTIONS,budget=20001)
        assert partial['cache_hits']==1 and partial['coverage']==2
        assert partial['attempts']<=20001
    with cp.Profiles(path) as s:
        full=cp.calibrate(s,ROWS,TARGETS,7,ACTIONS,budget=100005)
        assert full['cache_hits']==2 and full['coverage']==5
        records=s.read(full['task'])
        best=min(v[0] for v in records.values() if v[1])
        repeat=cp.calibrate(s,ROWS,TARGETS,7,ACTIONS,budget=100005)
        assert repeat['attempts']==0 and repeat['cache_hits']==5
        warm=cp.solve_profiled(s,ROWS,TARGETS,7,ACTIONS,budget=20001)
        assert warm['complete'] and warm['attempts']==1+best
        assert warm['selection']=='EXACT_OBSERVED_ACTION_MINIMUM'
        assert cp.signature(cold,ROWS,TARGETS)==cp.signature(warm,ROWS,TARGETS)
        unseen=cp.solve_profiled(s,ROWS,TARGETS[::-1],7,ACTIONS,budget=20001)
        assert unseen['selection']=='UNMEASURED_BASELINE'
        assert unseen['complete']


def test_budget_and_cap_sensitive_exact_keys(tmp_path):
    with cp.Profiles(tmp_path/'costs.db') as s:
        arms=(('separate_adaptive',1),('separate_adaptive',20000))
        r=cp.calibrate(s,ROWS,TARGETS,7,arms,budget=2)
        assert r['coverage']==1 and r['attempts']==2 and not r['launches'][0][3]
        limited=cp.solve_profiled(s,ROWS,TARGETS,7,arms,budget=2)
        assert not limited['complete'] and limited['attempts']==0 and not limited['fits']
        done=cp.solve_profiled(s,ROWS,TARGETS,7,arms,budget=20001)
        assert done['selection']=='UNMEASURED_EXPLORATION' and done['complete']
        r=cp.calibrate(s,ROWS,TARGETS,7,arms,budget=20001)
        assert r['cache_hits']==2 and r['attempts']==0
        with pytest.raises(ValueError): cp.calibrate(s,ROWS,TARGETS,7,arms,budget=True)


def test_provenance_and_conflicts(tmp_path,monkeypatch):
    path=tmp_path/'costs.db'
    with cp.Profiles(path) as s:
        r=cp.calibrate(s,ROWS,TARGETS,7,ACTIONS[:1],budget=20001)
        key=r['task']; a,cap=ACTIONS[0]
        result=cp.run_arm(a,ROWS,TARGETS,7,cap)
        bad=dict(result,attempts=result['attempts']+1)
        with pytest.raises(cp.ProfileConflict): s.observe(key,a,cap,bad,ROWS,TARGETS,7)
        with pytest.raises(cp.ProfileConflict): s.observe(key,'shared_scan',cap,dict(result,fits=((),())),ROWS,TARGETS,7)
        with pytest.raises(cp.ProfileConflict): s.observe(key,a,cap,result,ROWS,TARGETS,9)
        s.db.execute('UPDATE costs SET spent=spent+1'); s.db.commit()
        with pytest.raises(cp.ProfileConflict): s.read(key)
    monkeypatch.setattr(cp,'engine_id',lambda:'different-version')
    with cp.Profiles(path) as s:
        assert s.read(key)=={}


def test_exact_workload_identity():
    key=cp.workload(ROWS,TARGETS,7)[2]
    assert key==cp.workload(list(ROWS),list(TARGETS),7)[2]
    assert key!=cp.workload(ROWS,TARGETS,9)[2]
    assert key!=cp.workload(ROWS,TARGETS[::-1],7)[2]
    assert key!=cp.workload(tuple(tuple(Fraction(x) for x in r) for r in ROWS),TARGETS,7)[2]
    with pytest.raises(ValueError): cp.workload(ROWS,(TARGETS[0],TARGETS[0]),7)
