from types import SimpleNamespace
from scientia_x.proposers import _training_mse
from scientia_x.artcog_proposer_scoring import score_programs

def test_overflow_is_rejected_both_routes():
    p=SimpleNamespace(train_x=({},{}),train_y=(0.,0.))
    expr=("const",1e154)
    assert _training_mse(p,expr) is None
    assert score_programs(p,[expr],force_live=True)==(None,)
    assert score_programs(p,[expr])==(None,)

def test_finite_score_parity():
    p=SimpleNamespace(train_x=({},{}),train_y=(0.,2.))
    expr=("const",1.)
    assert score_programs(p,[expr],force_live=True)==(1.,)
