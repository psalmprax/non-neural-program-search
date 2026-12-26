from fractions import Fraction
from itertools import product
import pytest
from scientia_x.omega_discovery_roadmap import discover,synthesize,css_candidates

def test_discovery_exact_and_ambiguous():
    points=list(product(range(-1,2),repeat=2));y=[2*x+3*x*z for x,z in points]
    r=discover(points,y,degree=2,max_terms=2)
    assert r['status']=='UNIQUE' and dict(r['candidates'][0])=={(1,0):2,(1,1):3}
    assert discover([(0,0),(0,0)],[1,2])['status']=='INCONSISTENT'
    assert discover([(1,1)],[1],degree=2,max_terms=2,budget=2)['status']=='BUDGET_SPENT'
    with pytest.raises(ValueError):discover([(0.,1)],[1])
    with pytest.raises(ValueError):discover([(0,1)],[1],budget=0)

def test_transfer_and_synthesis():
    p=(((1,1),Fraction(3)),((1,2),Fraction(2)),((1,0),Fraction(1)))
    r=synthesize(p,strategy='search');assert r['ops']<synthesize(p,strategy='expanded')['ops']
    assert synthesize(p,max_states=1)['complete'] is False
    with pytest.raises(ValueError):synthesize([((1,1),'')])
    with pytest.raises(ValueError):synthesize([((1,1),1),((1,1),2)])
    points=[(1,1),(2,1),(1,3)]
    y=[x+3*x*z for x,z in points]
    assert discover(points,y,max_terms=2,budget=2,prior=[[(1,0),(1,1)]])['candidates']
    assert not discover(points,y,max_terms=2,budget=2)['candidates']

def test_css_reproducibility_and_structure():
    a=css_candidates(7,3,3,trials=8,seed=1,strategy='self_orthogonal')
    assert a==css_candidates(7,3,3,trials=8,seed=1,strategy='self_orthogonal')
    assert len(a)==8
    for x,z in a:
        assert x==z and all((v&w).bit_count()%2==0 for v in x for w in z)
    with pytest.raises(ValueError):css_candidates(8,3,3,strategy='self_orthogonal')
