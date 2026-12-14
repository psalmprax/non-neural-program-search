from itertools import product
import pytest
from scientia_x.contrast_obstruction import assess_contrasts


def blocks(offset, effect):
    return [[(x,y,x**3-7*y**2+effect*x*y)
             for x,y in product((offset+2*i,offset+2*i+1),(1,3))]
            for i in range(8)]


def test_arbitrary_additive_nuisance_cancels():
    out=assess_contrasts(blocks(0,0),blocks(20,0),clip=10)
    assert out["training_p"]==1
    assert out["holdout_evaluations"]==0


def test_interaction_and_shift():
    train=blocks(0,4)
    good=assess_contrasts(train,blocks(20,4),clip=10)
    assert good["status"]=="REPLICATED_ADDITIVITY_OBSTRUCTION"
    assert good["training_p"]==good["holdout_p"]==2/256
    bad=assess_contrasts(train,blocks(20,-4),clip=10)
    assert bad["status"]=="UNRESOLVED"
    assert good["selected"]==bad["selected"]
    assert good["direction"]==bad["direction"]


def test_invalid_rectangles():
    train=blocks(0,4)
    held=blocks(20,4)
    with pytest.raises(ValueError):
        assess_contrasts(train,train,clip=10)
    held[0][0]=(99,1,1)
    with pytest.raises(ValueError):
        assess_contrasts(train,held,clip=10)
