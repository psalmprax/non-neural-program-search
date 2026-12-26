import json
from random import Random

import numpy as np
import pytest

pytestmark = pytest.mark.fork_worker

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
from scientia_x._operator import Meter, _decode, _decode_bracket, valid
from scientia_x.blocked_prediction import evaluate, predict_frozen, replay as replay_blocked
from scientia_x import gico


def test_bracket_decoder_exact_and_bounded():
    rng=Random(8827)
    for d in range(2,8):
        for _ in range(5):
            coeff=(rng.randrange(-5,6),rng.randrange(1,8),
                   *(rng.randrange(0,8) for _ in range(d-2)),rng.randrange(1,8))
            assert valid(coeff)
            for x in (0,1,2,17,100,2000):
                y=sum(c*x**i for i,c in enumerate(coeff))
                for label in (y-1,y,y+1):
                    a=_decode(coeff,label,Meter(DiscoveryBudget()))
                    b=_decode_bracket(coeff,label,Meter(DiscoveryBudget()))
                    assert a==b
    # Negative linear coefficient can still be strictly increasing on Nat.
    coeff=(2,-2,0,3)
    assert valid(coeff)
    for x in range(100):
        y=sum(c*x**i for i,c in enumerate(coeff))
        assert _decode_bracket(coeff,y,Meter(DiscoveryBudget()))==x


def test_bracket_replay_and_legacy_compatibility():
    coeff=(5,2,3,1)
    def table(name,xs,shift=0):
        return DiscoveryProblem(name,("x",),tuple({"x":x} for x in xs),
             tuple(sum(c*(3*x+1200)**i for i,c in enumerate(coeff))+shift for x in xs))
    train=table("train",range(16))
    evidence=Evidence(table("test",range(30,40)))
    outputs=[]
    for mode in ("legacy","bracket"):
        r=discover(train,DiscoveryBudget(),evidence,strategy="operator",
                   options={"operators":[coeff],"decoder":mode})
        assert r.status=="VALIDATED" and replay(train,evidence,r.certificate,r.digest)
        outputs.append(r)
    assert outputs[0].candidate["program"]==outputs[1].candidate["program"]
    assert dict(outputs[1].trace)["operator_work"]<dict(outputs[0].trace)["operator_work"]
    r=discover(train,DiscoveryBudget(),Evidence(table("shift",range(30,40),1)),
               strategy="operator",options={"operators":[coeff],"decoder":"bracket"})
    assert r.status=="VALIDATION_FAILED"


def test_blocked_prediction_freezes_before_labels():
    rows=tuple((float(x),float(4-abs(x-25)/10),.01) for x in range(51))
    ix=set(range(8,15))|set(range(35,42))
    train=tuple(r for i,r in enumerate(rows) if i not in ix)
    test=tuple(r for i,r in enumerate(rows) if i in ix)
    a=evaluate(train,test)
    b=evaluate(train,tuple((x,y+.2,s) for x,y,s in test))
    assert a["frozen_digest"]==b["frozen_digest"]
    assert a["predictions"]==b["predictions"]
    assert a["evaluation_digest"]!=b["evaluation_digest"]
    assert replay_blocked(train,test,a,a["digest"])
    assert not replay_blocked(train,test,a,b["digest"])
    with pytest.raises(ValueError,match="extrapolation"):
        predict_frozen(a["frozen"],[-1])


def test_higher_dimensional_width_bound_and_caps():
    assert gico.width_bounds([(0,0,0),(3,4,0)],2)==(10*gico.SCALE,)*2
    assert gico.width_bounds([(0,),(5,),(2,)],3)==(15*gico.SCALE,)*2
    a=gico.width_bounds([(0,0,0),(1,0,0),(0,1,0),(0,0,1)],1)
    assert a[0]**2<=2*gico.SCALE**2 and a[1]==3*gico.SCALE
    with pytest.raises(ValueError):
        gico.equality_witness(40,[(0,1)],[1])
