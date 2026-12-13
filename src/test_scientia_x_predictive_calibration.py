from fractions import Fraction
from itertools import permutations
import pytest
from scientia_x.predictive_calibration import _quantile, predict_intervals
from scientia_x.sparse_obstruction import _basis


def test_exact_rank_coverage():
    scores=list(range(8))
    failures=0
    for target in scores:
        cal=[x for x in scores if x!=target]
        radius,_=_quantile(cal,Fraction(1,4),0)
        failures+=target>radius
    assert Fraction(failures,8)==Fraction(1,4)


def test_replacement_dominates_clean_quantile():
    clean=list(range(20))
    reference,_=_quantile(clean,Fraction(1,4),0)
    for i in range(len(clean)):
        for j in range(i+1,len(clean)):
            changed=clean[:]
            changed[i]=changed[j]=-100
            radius,_=_quantile(changed,Fraction(1,4),2)
            assert radius>=reference


def test_polynomial_predictions_and_shift():
    terms=_basis(2,2)
    coefficients=[3 if t==(1,1) else 0 for t in terms]
    cal=[(1,2,6+i%3) for i in range(32)]
    r=predict_intervals(cal,[(2,3)],dimension=2,degree=2,
                        coefficients=coefficients,shift_budget="1/32")
    assert r["status"]=="CALIBRATED_PREDICTIONS"
    assert r["radius"]=="2"
    assert r["intervals"][0]["prediction"]=="18"
    assert r["intervals"][0]["interval"]==("16","20")
    assert r["failure_bound"]=="3/32"


def test_abstention_and_invalid():
    kwargs=dict(dimension=2,degree=1,coefficients=[0]*3)
    r=predict_intervals([(0,0,1)]*8,[(0,0)],**kwargs)
    assert r["status"]=="UNRESOLVED"
    assert r["intervals"]==[]
    with pytest.raises(ValueError):
        predict_intervals([(0,0,1)]*32,[(0,0)],shift_budget=1,**kwargs)
