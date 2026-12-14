from fractions import Fraction
from itertools import product
import pytest
from scientia_x.continuous_tradeoff import optimize_tradeoff
from scientia_x.sparse_obstruction import _features


def test_symmetric_certificate():
    points=list(product(range(-1,2),repeat=2))
    v=[[int(i==j) for j in range(9)] for i in range(9)]
    r=optimize_tradeoff(points,degree=2,target=(1,1),covariance=v,penalty="1/2")
    assert r["status"]=="CERTIFIED_OPTIMAL"
    assert r["variance"]=="1/4"
    assert r["l1_gain"]=="1"
    assert r["objective"]=="5/8"
    w=list(map(Fraction,r["weights"]))
    dual=list(map(Fraction,r["dual"]))
    sub=list(map(Fraction,r["subgradient"]))
    f=[_features(x,r["nuisance"]+(r["target"],)) for x in r["points"]]
    assert [sum(a*b for a,b in zip(w,col)) for col in zip(*f)]==[0]*5+[1]
    assert all(x+s/2==sum(a*b for a,b in zip(row,dual))
               for x,s,row in zip(w,sub,f))
    assert all(abs(s)<=1 and (not x or s==(1 if x>0 else -1)) for x,s in zip(w,sub))


def test_underidentified_and_invalid():
    points=[(x,x) for x in range(8)]
    v=[[int(i==j) for j in range(8)] for i in range(8)]
    assert optimize_tradeoff(points,degree=2,target=(1,1),covariance=v,penalty=1)["status"]=="UNDERIDENTIFIED"
    with pytest.raises(ValueError):
        optimize_tradeoff(points,degree=2,target=(1,1),covariance=v,penalty=0)
