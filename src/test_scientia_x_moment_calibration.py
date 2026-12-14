from fractions import Fraction
from itertools import product
from math import comb
import pytest
from scientia_x.moment_calibration import calibrate_moments, optimize_moments


def test_constant_replicates_and_confidence():
    r=calibrate_moments([(3,-4,8,1)]*512,fourth_bound=1)
    assert r["status"]=="CALIBRATED"
    assert Fraction(r["confidence_failure_bound"])<=Fraction(1,64)
    assert Fraction(r["entry_radius"])**2*r["pairs_per_group"]>=32
    assert Fraction(r["radius"])==4*Fraction(r["entry_radius"])+Fraction(r["ridge"])
    assert all(Fraction(v)==(Fraction(r["ridge"]) if i==j else 0)
               for i,row in enumerate(r["covariance"]) for j,v in enumerate(row))


def test_group_contamination_and_asymmetric_values():
    rows=[(0,0,0,0),(1,2,-1,3)]*512
    a=calibrate_moments(rows,fourth_bound=100,contamination=2)
    assert a["status"]=="CALIBRATED"
    size=a["pairs_per_group"]
    corrupted=[(10000,0,0,0)]*(2*size)+rows[2*size:]
    b=calibrate_moments(corrupted,fourth_bound=100,contamination=2)
    assert a["covariance"]==b["covariance"]
    assert a["radius"]==b["radius"]
    g=a["groups"]
    tail=sum(Fraction(comb(g,j)*7**(g-j),8**g)
             for j in range((g+1)//2-2,g+1))
    assert 16*tail==Fraction(a["confidence_failure_bound"])


def test_optimizer_and_abstention():
    points=list(product((-1,1),repeat=2))
    r=optimize_moments(points,[(0,0,0,0)]*512,degree=2,target=(1,1),fourth_bound=1)
    assert r["status"]=="CERTIFIED_OPTIMAL"
    assert r["operator"]["weights"]==("1/4","-1/4","-1/4","1/4")
    assert calibrate_moments([(0,0,0,0)]*16,fourth_bound=1,contamination=8)["status"]=="UNRESOLVED"
    with pytest.raises(ValueError):
        calibrate_moments([(0,0,0,0)]*512,fourth_bound=0)
