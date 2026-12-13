from itertools import combinations
from random import Random

from scientia_x import gico as g
from scientia_x.gico_search import optimize_label_network, search_restriction
from scientia_x.gico_spectrum import synthesize_label_network

I=((1,0),(0,1))
SWAP=((0,1),(1,0))
PROJECT=((1,0),(0,0))
SHEAR=((1,1),(0,1))


def test_partition_solver_matches_exhaustion():
    rng=Random(882)
    for _ in range(20):
        p=[(rng.randrange(10),rng.randrange(10)) for _ in range(4)]
        es=list(combinations(range(4),2))+[(0,1,2),(0,2,3)]
        dp=optimize_label_network(p,allowed=es)
        exact=g.search_shared_label(p,es)
        greedy=synthesize_label_network(p,allowed=es)
        assert dp["upper_price"]==exact["upper_price"]<=greedy["upper_price"]
        assert dp["states"]<=15  # Bell(4)
    assert optimize_label_network([(0,0),(3,4)])["upper_price"]==5*g.SCALE
    assert optimize_label_network([(0,0),(1,0),(2,0)],allowed=[(0,1)])["status"]=="NO_WITNESS"


def test_restriction_search_preserves_solutions():
    rng=Random(441)
    maps=[(PROJECT,I,SWAP,SHEAR)]*3
    for _ in range(12):
        v=tuple(rng.randrange(-4,5) for _ in range(8))
        s=(2,2,2)
        b,y=g.restrict(s,v,(SHEAR,SWAP,SHEAR))
        a=search_restriction(s,v,b,y,maps,prune=False)
        z=search_restriction(s,v,b,y,maps)
        assert a["status"]==z["status"]=="VALIDATED"
        assert g.restrict(s,v,z["maps"])==(b,y)
        assert z["contractions"]<=a["contractions"]


def test_obstruction_is_not_sufficiency_or_budget_exhaustion():
    s,v=g.shared_label(3)
    x=(1,0,0,0,0,0,0,0)
    maps=[(I,SWAP,PROJECT)]*3
    assert search_restriction(s,x,s,v,maps)["status"]=="OBSTRUCTED"
    assert search_restriction(s,x,s,v,maps,prune=False)["status"]=="NO_WITNESS_IN_GRAMMAR"
    assert g.obstruction(s,v,s,tuple(3*x for x in v))["status"]=="NOT_RULED_OUT"
    assert search_restriction(s,v,s,tuple(3*x for x in v),maps)["status"]=="NO_WITNESS_IN_GRAMMAR"
    assert search_restriction(s,v,s,tuple(3*x for x in v),maps,max_work=1)["status"]=="UNRESOLVED_BUDGET"
