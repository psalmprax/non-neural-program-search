import json
from fractions import Fraction as F
import pytest
from scientia_x import diagnostic_probe as d


def data(scope, pairs):
    rs=[]; ps=[]
    for i,(x,y) in enumerate(pairs,1):
        r=dict(complete=True,status='COMPLETE',cpu_us=100,wall_us=200 if y else 100)
        if y is None: r=dict(complete=False,status='LIMIT')
        rs.append((i,scope,'compact',5000,10000,r))
        ps.append(dict(trial_id=i,cpu_us=100,wall_us=200 if x else 100,checksum=360220017))
    return rs,ps


def test_probe_and_boundary():
    p=d.probe(); assert p['checksum']==360220017 and p['cpu_us']>0 and p['wall_us']>0
    assert d.feature(dict(cpu_us=100,wall_us=149))==0
    assert d.feature(dict(cpu_us=100,wall_us=150))==1
    assert d.label(dict(complete=False,status='LIMIT'))==1
    with pytest.raises(ValueError): d.label(None)


def test_prediction_and_negative_control():
    train,ps=data('train',[(0,0)]*8+[(1,1)]*8)
    m=json.loads(json.dumps(d.fit('train',train,ps)))
    rs,qs=data('test',[(0,0),(1,1),(1,None),(0,0)])
    e=d.evaluate(m,rs,qs,scope='test')
    assert F(*e['brier_probe'])==F(1,100) and F(*e['brier_baseline'])==F(1,4)
    assert e['noncompletions']==1 and not e['promote']
    rs,qs=data('negative',[(0,1),(1,0)]*2)
    e=d.evaluate(m,rs,qs,scope='negative')
    assert F(*e['brier_probe'])>F(*e['brier_baseline'])
    train,ps=data('train',[(0,0),(0,1)])
    m=d.fit('train',train,ps); assert m['conditional'][1]==m['baseline']


def test_invalid_evidence():
    rs,ps=data('train',[(0,0),(1,1)])
    m=d.fit('train',rs,ps)
    with pytest.raises(ValueError): d.evaluate(m,rs,ps,scope='train')
    with pytest.raises(ValueError): d.evaluate(dict(m,n=0),rs,ps,scope='test')
    ps[0]['checksum']=1
    with pytest.raises(ValueError): d.fit('train',rs,ps)
    ps[0]['checksum']=360220017; ps[0]['trial_id']=2
    with pytest.raises(ValueError): d.fit('train',rs,ps)
