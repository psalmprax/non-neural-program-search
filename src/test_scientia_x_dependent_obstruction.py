from fractions import Fraction
from itertools import product
import pytest
from scientia_x.dependent_obstruction import mean_interval, assess_dependent


def test_dependence_limits():
    values=[10]*16
    independent=mean_interval(values,variance_bound=4,lag_bounds=[0]*15)
    dependent=mean_interval(values,variance_bound=4,lag_bounds=[4]*15)
    assert independent["variance_upper"]=="1/4"
    assert dependent["variance_upper"]=="4"
    assert independent["radius"]=="4"
    assert dependent["radius"]=="16"
    assert dependent["interval"]==("-6","26")


def test_lag_envelope_and_rounding():
    r=mean_interval([0]*8,variance_bound=1,lag_bounds=["1/2"]+[0]*6)
    assert Fraction(r["variance_upper"])==Fraction(15,64)
    assert Fraction(r["radius"])**2>=64*Fraction(r["variance_upper"])
    with pytest.raises(ValueError):
        mean_interval([0]*8,variance_bound=1,lag_bounds=[0]*6)


def blocks(offset,beta):
    return [[(x,y,x*x-7*y+beta*x*y)
             for x,y in product((offset+2*i,offset+2*i+1),(1,3))]
            for i in range(16)]


def test_frozen_intervals():
    train=blocks(-64,10)
    kwargs=dict(degree=2,target=(1,1),variance_bound=4,
                training_lags=[0]*15,holdout_lags=[0]*15)
    good=assess_dependent(train,blocks(0,10),**kwargs)
    assert good["status"]=="COMPATIBLE_NONZERO_MEANS"
    assert good["joint_failure_bound"]=="1/32"
    bad=assess_dependent(train,blocks(0,-10),**kwargs)
    assert bad["status"]=="UNRESOLVED"
    assert good["training"]==bad["training"]
    kwargs["training_lags"]=[4]*15
    conservative=assess_dependent(train,blocks(0,10),**kwargs)
    assert conservative["holdout_evaluations"]==0
    assert conservative["reason"]=="training_interval_includes_zero"
