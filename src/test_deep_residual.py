"""Regression tests for the bounded deep residual research harness."""
from fractions import Fraction
from itertools import product
import pytest
from scientia_x.deep_residual import search, normal, evaluate
from scientia_x import verify_polynomial_equivalence

X, Y, ONE = ('var',0), ('var',1), ('const',1)
SQUARE = ('mul',X,X)
SUM = ('add',SQUARE,('mul',Y,Y))
FIXTURES = ((7,SUM),(9,('add',SUM,ONE)),(11,('mul',SUM,SQUARE)))
ROWS = tuple(product(range(-3,4),repeat=2))


def ast(e):
    if e[0]=='var': return ('var',('x','y')[e[1]])
    if e[0]=='const': return e
    return (e[0],ast(e[1]),ast(e[2]))


@pytest.mark.parametrize('size,reference',FIXTURES)
def test_deep_matched_controls(size, reference):
    target=tuple(evaluate(reference,r) for r in ROWS)
    results=[search(ROWS,target,max_nodes=size,cap=100000,inverse=mode,first=True)
             for mode in (False,True)]
    for r in results:
        assert r['status']=='FIRST_FIT' and not r['complete']
        assert r['attempts']<=100000
        assert verify_polynomial_equivalence(ast(r['fits'][0]),ast(reference),
                   variables=('x','y')).status=='VERIFIED_EQUIVALENT'
    assert results[1]['attempts']<results[0]['attempts']


@pytest.mark.parametrize('size,count',[(3,2),(5,3),(7,6)])
def test_sparse_collision_preservation(size,count):
    rows=((0,),(1,))
    a,b=[search(rows,(0,1),max_nodes=size,cap=200000,inverse=m) for m in (False,True)]
    assert a['complete'] and b['complete']
    assert len(a['fits'])==len(b['fits'])==count
    assert {normal(e,1) for e in a['fits']}=={normal(e,1) for e in b['fits']}
    assert normal(X,1) in {normal(e,1) for e in b['fits']}
    assert normal(SQUARE,1) in {normal(e,1) for e in b['fits']}


def test_noise_and_limits():
    rows=((Fraction(1,2),),(Fraction(3,2),))
    target=(Fraction(5,8),Fraction(11,8))
    r=search(rows,target,max_nodes=3,cap=1000,inverse=False,tolerance=Fraction(1,4))
    assert r['complete'] and X in r['fits']
    with pytest.raises(ValueError):
        search(rows,target,max_nodes=3,cap=1000,inverse=True,tolerance=Fraction(1,4))
    r=search(rows,target,max_nodes=11,cap=1,inverse=False)
    assert r['status']=='LIMIT' and not r['complete'] and r['attempts']==1
    for m in (False,True):
        r=search(((0,),(1,),(2,),(3,)),(0,1,16,81),max_nodes=3,cap=1000,inverse=m)
        assert r['complete'] and not r['fits']
    with pytest.raises(ValueError):
        search(((Fraction(1,2**100),),),(0,),max_nodes=3,cap=1000,inverse=False)
