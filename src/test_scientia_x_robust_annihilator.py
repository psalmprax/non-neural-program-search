from fractions import Fraction
from itertools import product
import pytest
from scientia_x.robust_annihilator import minimize_l1, minimize_spectral
from scientia_x.sparse_obstruction import _features


def test_global_l1():
    points=list(product(range(-1,2),repeat=2))
    r=minimize_l1(points,degree=2,target=(1,1))
    assert r["status"]=="CERTIFIED_OPTIMAL"
    assert r["l1_gain"]=="1"
    w=list(map(Fraction,r["weights"]))
    dual=list(map(Fraction,r["dual"]))
    f=[_features(p,r["nuisance"]+(r["target"],)) for p in r["points"]]
    assert [sum(a*b for a,b in zip(w,col)) for col in zip(*f)]==[0]*5+[1]
    assert all(abs(sum(a*b for a,b in zip(row,dual)))<=1 for row in f)
    assert sum(map(abs,w))==dual[-1]


def test_spectral_rational_covariance():
    points=list(product((-1,1),repeat=2))
    v=[["3/2" if i==j else "1/2" for j in range(4)] for i in range(4)]
    r=minimize_spectral(points,degree=2,target=(1,1),covariance=v,radius="1/2")
    assert r["status"]=="CERTIFIED_OPTIMAL"
    assert r["nominal_variance"]=="1/4"
    assert r["worst_variance"]=="3/8"


def test_minimax_improves_nominal():
    points=list(product(range(-1,2),repeat=2))
    v=[[i+1 if i==j else 0 for j in range(9)] for i in range(9)]
    r=minimize_spectral(points,degree=2,target=(1,1),covariance=v,radius=5)
    assert Fraction(r["worst_variance"])<Fraction(r["nominal_operator_worst_variance"])
    zero=minimize_spectral(points,degree=2,target=(1,1),covariance=v,radius=0)
    assert zero["worst_variance"]==zero["nominal_operator_worst_variance"]


def test_abstention_and_invalid():
    points=[(x,x) for x in range(8)]
    assert minimize_l1(points,degree=2,target=(1,1))["status"]=="UNDERIDENTIFIED"
    v=[[int(i==j) for j in range(8)] for i in range(8)]
    with pytest.raises(ValueError):
        minimize_spectral(points,degree=2,target=(1,1),covariance=v,radius=-1)
