from itertools import product
from fractions import Fraction
import pytest
from scientia_x.covariance_annihilator import optimize_covariance


def test_correlated_optimum():
    points=list(product((-1,1),repeat=2))
    covariance=[[2 if i==j else 1 for j in range(4)] for i in range(4)]
    r=optimize_covariance(points,degree=2,target=(1,1),covariance=covariance,support_budget=4)
    assert r["optimum"]["variance"]=="1/4"
    assert r["minimum_support_within_budget"]==4
    assert r["subsets_checked"]==15


def test_diagonal_equivalence_and_frontier():
    points=list(product(range(-1,2),repeat=2))
    covariance=[[int(i==j) for j in range(9)] for i in range(9)]
    r=optimize_covariance(points,degree=2,target=(1,1),covariance=covariance,support_budget=4)
    assert r["optimum"]["variance"]=="1/4"
    assert r["minimum_support_within_budget"]==4
    assert all(Fraction(c["variance"])>=Fraction(r["optimum"]["variance"]) for c in r["frontier"])


def test_invalid_covariance():
    points=list(product((-1,1),repeat=2))
    for covariance in ([[1]*4 for _ in range(4)], [[-int(i==j) for j in range(4)] for i in range(4)]):
        with pytest.raises(ValueError,match="positive definite"):
            optimize_covariance(points,degree=2,target=(1,1),covariance=covariance)
