from fractions import Fraction
from itertools import product
import pytest
from scientia_x.optimal_annihilator import optimize
from scientia_x.sparse_obstruction import _features


def test_symmetric_grid_optimum():
    points=list(product(range(-1,2),repeat=2))
    r=optimize(points,degree=2,target=(1,1))
    assert r["status"]=="IDENTIFIED"
    assert Fraction(r["variance"])==Fraction(1,4)
    assert list(map(Fraction,r["weights"]))==[Fraction(x*y,4) for x,y in sorted(points)]
    assert Fraction(r["variance"])<=Fraction(r["pivot_variance"])


def test_weighted_certificate_and_order():
    points=list(product(range(-2,3),repeat=2))
    variances=list(range(1,len(points)+1))
    r=optimize(points,degree=3,target=(1,1),variances=variances)
    assert r==optimize(points[::-1],degree=3,target=(1,1),variances=variances[::-1])
    terms=r["nuisance"]+(r["target"],)
    w=list(map(Fraction,r["weights"]))
    dual=list(map(Fraction,r["dual"]))
    v=list(map(Fraction,r["variances"]))
    f=[_features(p,terms) for p in r["points"]]
    assert [sum(a*b for a,b in zip(w,col)) for col in zip(*f)]==[0]*(len(terms)-1)+[1]
    assert all(q*a==sum(b*c for b,c in zip(row,dual)) for q,a,row in zip(v,w,f))
    assert Fraction(r["variance"])<=Fraction(r["pivot_variance"])


def test_redundant_constraints():
    points=list(product((-1,1),repeat=2))
    r=optimize(points,degree=2,target=(1,1))
    assert r["status"]=="IDENTIFIED"
    assert r["variance"]=="1/4"


def test_abstain_and_validate():
    points=[(x,x) for x in range(8)]
    assert optimize(points,degree=2,target=(1,1))["status"]=="UNDERIDENTIFIED"
    with pytest.raises(ValueError):
        optimize(points,degree=2,target=(1,1),variances=[0]*8)
