from fractions import Fraction
from math import prod
import pytest
from scientia_x.annihilator import construct, assess_annihilator


POINTS=[(0,0),(1,0),(0,1),(2,0),(0,2),(1,1),(3,2),(-2,3)]


def test_certificate():
    c=construct(POINTS,degree=2,target=(1,1))
    assert c["status"]=="IDENTIFIED"
    w=list(map(Fraction,c["weights"]))
    def moment(term):
        return sum(v*prod(x**k for x,k in zip(p,term))
                   for v,p in zip(w,c["points"]))
    assert all(moment(t)==0 for t in c["nuisance"])
    assert moment((1,1))==1
    assert c==construct(POINTS[::-1],degree=2,target=(1,1))


def test_underidentified():
    c=construct([(x,x) for x in range(8)],degree=2,target=(1,1))
    assert c["status"]=="UNDERIDENTIFIED"
    assert "weights" not in c


def test_replication():
    def rows(points,beta):
        return [(x,y,3+x*x-7*y+beta*x*y) for x,y in points]
    held=[(x+10,y+10) for x,y in POINTS]
    train=rows(POINTS,4)
    good=assess_annihilator(train,rows(held,4),degree=2,target=(1,1))
    bad=assess_annihilator(train,rows(held,5),degree=2,target=(1,1))
    assert good["status"]=="REPLICATED_COEFFICIENT"
    assert good["training_coefficient"]==good["holdout_coefficient"]=="4"
    assert bad["status"]=="UNRESOLVED"
    assert good["training"]==bad["training"]
    assert assess_annihilator(rows(POINTS,0),rows(held,0),degree=2,target=(1,1))["holdout_evaluations"]==0


def test_invalid():
    with pytest.raises(ValueError):
        construct(POINTS,degree=2,target=(2,0))
    with pytest.raises(ValueError):
        construct(POINTS+[POINTS[0]],degree=2,target=(1,1))
