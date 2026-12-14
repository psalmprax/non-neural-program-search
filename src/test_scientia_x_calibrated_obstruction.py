from itertools import product
import numpy as np
import pytest
from scientia_x.calibrated_obstruction import assess_calibrated, _randomization


def blocks(offset, effect):
    return [[(i+offset, y, effect*(i+offset)*y, 0.) for y in (1,2)]
            for i in range(1,9)]


def test_replicated_departure_and_frozen_direction():
    train=blocks(0,1)
    held=blocks(10,1)
    good=assess_calibrated(train,held,clip=100)
    assert good["status"]=="REPLICATED_NULL_DEPARTURE"
    assert good["training_p"]==good["holdout_p"]==2/256
    bad=assess_calibrated(train,blocks(10,-1),clip=100)
    assert bad["status"]=="UNRESOLVED"
    assert good["selected"]==bad["selected"]
    assert good["direction"]==bad["direction"]


def test_exact_orbit_calibration_with_multiple_features():
    # Entire finite sign orbit, including correlated scores across hypotheses.
    scores=np.array([[1.,2.],[2.,-1.],[3.,1.],[1.,4.],
                     [2.,3.],[4.,-2.],[1.,-3.],[3.,2.]])
    pvalues=[_randomization(scores*np.array(s)[:,None])[0]
             for s in product((-1,1),repeat=8)]
    for alpha in (.01,.025,.05,.1):
        assert np.mean(np.array(pvalues)<=alpha)<=alpha


def test_zero_null_and_bad_inputs():
    train=blocks(0,0)
    held=blocks(10,0)
    out=assess_calibrated(train,held,clip=1)
    assert out["training_p"]==1
    assert out["holdout_evaluations"]==0
    with pytest.raises(ValueError):
        assess_calibrated(train,train,clip=1)
    with pytest.raises(ValueError):
        assess_calibrated(train,held,clip=0)
