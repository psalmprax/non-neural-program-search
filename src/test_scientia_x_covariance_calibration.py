from fractions import Fraction
from itertools import product
import pytest
from scientia_x.covariance_calibration import calibrate, optimize_calibrated


def test_exact_pair_estimate_and_radius():
    rows=[(1,2,0,-1),(-1,0,0,1)]*8
    r=calibrate(rows,bound=2)
    v=[[Fraction(x) for x in row] for row in r["covariance"]]
    ridge=Fraction(r["ridge"])
    diff=(2,2,0,-2)
    assert all(v[i][j]==Fraction(diff[i]*diff[j],2)+(ridge if i==j else 0)
               for i in range(4) for j in range(4))
    t=Fraction(r["entry_radius"])
    k=(2*4*4*64).bit_length()
    assert r["pairs"]*t*t>=8*k*2**4
    assert Fraction(r["radius"])==4*t+ridge
    assert r["confidence_failure_bound"]=="1/64"


def test_more_pairs_and_stronger_confidence():
    rows=[(1,0,1,0),(-1,0,-1,0)]*8
    a=calibrate(rows,bound=1)
    b=calibrate(rows*16,bound=1)
    c=calibrate(rows,bound=1,alpha_power=12)
    assert Fraction(b["radius"])<Fraction(a["radius"])
    assert Fraction(c["radius"])>=Fraction(a["radius"])


def test_calibrated_operator():
    points=list(product((-1,1),repeat=2))
    rows=[(1,0,1,0),(-1,0,-1,0)]*8
    out=optimize_calibrated(points,rows,degree=2,target=(1,1),bound=1)
    assert out["status"]=="CERTIFIED_OPTIMAL"
    assert out["operator"]["weights"]==("1/4","-1/4","-1/4","1/4")
    assert Fraction(out["operator"]["worst_variance"])>=Fraction(out["operator"]["nominal_variance"])


def test_invalid():
    rows=[(1,0,1,0),(-1,0,-1,0)]*8
    for bad in (rows[:-1],rows+[(2,0,0,0)]*2):
        with pytest.raises(ValueError):
            calibrate(bad,bound=1)
