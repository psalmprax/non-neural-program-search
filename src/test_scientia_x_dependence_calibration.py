from fractions import Fraction
import pytest
from scientia_x.dependence_calibration import calibrate_dependence, calibrated_mean


def test_constant_trajectories_and_radius():
    rows=[(0,)*8]*4096
    r=calibrate_dependence(rows,bound=1)
    t=Fraction(r["entry_radius"])
    k=(2*8*8*64).bit_length()
    assert r["pairs"]*t*t>=8*k
    assert Fraction(r["variance_bound"])==t
    assert all(Fraction(x)==t for x in r["lag_bounds"])


def test_perfect_dependence_conservative_ceiling():
    rows=[(-1,)*8,(1,)*8]*128
    r=calibrate_dependence(rows,bound=1)
    assert r["variance_bound"]=="1"
    assert r["lag_bounds"]==("1",)*7
    out=calibrated_mean([1]*8,rows,bound=1)
    assert out["inference"]["variance_upper"]=="1"
    assert out["joint_failure_bound"]=="1/32"


def test_nonstationary_lag_maximum():
    rows=[(-1,-1,0,0,0,0,0,0),(1,1,0,0,0,0,0,0)]*2048
    r=calibrate_dependence(rows,bound=1)
    assert r["lag_bounds"][0]=="1"
    assert Fraction(r["lag_bounds"][1])<1


def test_invalid():
    rows=[(0,)*8]*16
    with pytest.raises(ValueError):
        calibrated_mean([0]*9,rows,bound=1)
    with pytest.raises(ValueError):
        calibrate_dependence(rows[:-1],bound=1)
    with pytest.raises(ValueError):
        calibrated_mean([2]*8,rows,bound=1)
