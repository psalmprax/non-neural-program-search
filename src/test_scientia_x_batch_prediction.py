from fractions import Fraction
import pytest
from scientia_x.batch_prediction import predict_batch


def test_exact_batch_rank_coverage():
    batches=[[(0,0,i),(1,1,-i)] for i in range(8)]
    failures=0
    for target in range(8):
        r=predict_batch([b for i,b in enumerate(batches) if i!=target],
                        [(0,0),(1,1)],dimension=2,degree=1,
                        coefficients=[0]*3,alpha_power=2)
        assert r["status"]=="CALIBRATED_BATCH"
        failures+=target>Fraction(r["radius"])
    assert Fraction(failures,8)==Fraction(1,4)


def test_contamination_and_shift():
    batches=[[(0,0,i),(1,1,-i)] for i in range(32)]
    kwargs=dict(dimension=2,degree=1,coefficients=[0]*3,alpha_power=3)
    clean=predict_batch(batches,[(0,0),(1,1)],**kwargs)
    changed=[[(0,0,0),(1,1,0)]]*2+batches[2:]
    r=predict_batch(changed,[(0,0),(1,1)],contamination=2,shift_budget="1/32",**kwargs)
    assert Fraction(r["radius"])>=Fraction(clean["radius"])
    assert r["failure_bound"]=="5/32"
    assert r["coverage_scope"]=="simultaneous_one_random_batch"


def test_invalid_and_insufficient():
    kwargs=dict(dimension=2,degree=1,coefficients=[0]*3)
    r=predict_batch([[(0,0,1)]]*8,[(0,0)],**kwargs)
    assert r["status"]=="UNRESOLVED"
    with pytest.raises(ValueError):
        predict_batch([[(0,0,1)]]*32,[(0,0),(1,1)],**kwargs)
