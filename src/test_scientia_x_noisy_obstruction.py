from itertools import product
import numpy as np
import pytest
from scientia_x.noisy_obstruction import assess_noisy


def fixture(seed, interaction):
    rng=np.random.default_rng(seed)
    points=list(product(range(-5,6),repeat=2))
    rng.shuffle(points)
    rows=[]
    for x,y in points:
        sigma=.2+.03*abs(x)
        rows.append((x,y,3+x*x-2*y+interaction*x*y+rng.normal(0,sigma),sigma))
    return rows[:85],rows[85:]


@pytest.mark.parametrize("seed",[17,41,92])
def test_interaction(seed):
    train,held=fixture(seed,2)
    good=assess_noisy(train,held)
    assert good["status"]=="VALIDATED_INTERACTION"
    shifted=assess_noisy(train,[(x,y,z+50,s) for x,y,z,s in held])
    assert shifted["status"]=="UNRESOLVED"
    assert good["model"]==shifted["model"]
    assert good["predictions"]==shifted["predictions"]


def test_additive_and_ambiguity():
    train,held=fixture(17,0)
    assert assess_noisy(train,held)["status"]=="UNRESOLVED"
    diagonal=[(x,x,float(x*x),.2) for x in range(20)]
    report=assess_noisy(diagonal,[(x,x+1,float(x*x),.2) for x in range(20,25)])
    assert report["reason"]=="ill_conditioned"
    assert report["holdout_evaluations"]==0


def test_invalid():
    train,held=fixture(41,2)
    with pytest.raises(ValueError):
        assess_noisy(train,train)
    with pytest.raises(ValueError):
        assess_noisy(train,[(x,y,z,0) for x,y,z,s in held])
