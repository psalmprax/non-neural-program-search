import itertools
from math import isqrt
import random
import shutil

import pytest

from scientia_x import gico as g
from scientia_x.gico_lean import verify_dual


def test_exact_hull_and_price():
    p=[(0,0),(4,0),(0,3)]
    assert g.price(p,1)==(6*g.SCALE,)*2
    assert g.price(p+[(1,1),(0,0),(2,0)],3)==(18*g.SCALE,)*2
    assert g.price([(0,0),(3,4),(1,1)],0)==(0,0)
    assert g.price([(0,0),(3,4)],2)==(10*g.SCALE,)*2
    assert g.price([(1,1)]*4,64)==(0,0)
    lo,hi=g.price([(0,0),(1,1)],1)
    assert lo**2<=2*g.SCALE**2<=hi**2 and hi-lo==1


def test_hull_invariance_seeded():
    rng=random.Random(938)
    for _ in range(100):
        p=[(rng.randrange(-9,10),rng.randrange(-9,10)) for _ in range(8)]
        d=(rng.randrange(-100,100),rng.randrange(-100,100))
        assert g.price(p,5)==g.price([(x+d[0],y+d[1]) for x,y in reversed(p)],5)
        assert g.price(p,2)==g.price(g.hull(p),2)


def test_rank_obstruction_and_witness():
    a=(2,2,2)
    x=(1,0,0,0,0,0,0,0)
    b,y=g.shared_label(3)
    cert=g.obstruction(a,x,b,y)
    assert cert["status"]=="OBSTRUCTED"
    pin=g._digest(cert)
    assert g.verify_obstruction(a,x,b,y,cert,pin)
    cert["ranks"][0][1]=2
    assert not g.verify_obstruction(a,x,b,y,cert,g._digest(cert))
    maps=[((1,1),(0,0))]*3
    c,z=g.restrict(b,y,maps)
    assert c==a and z==(2,0,0,0,0,0,0,0)
    assert g.obstruction(b,y,c,z)["status"]=="NOT_RULED_OUT"


def test_exact_rank_known_kronecker_and_local_random():
    rng=random.Random(892)
    for _ in range(40):
        x=tuple(rng.randrange(-3,4) for _ in range(8))
        maps=[tuple(tuple(rng.randrange(-2,3) for _ in range(2))
                    for _ in range(2)) for _ in range(3)]
        b,y=g.restrict((2,2,2),x,maps)
        assert g.obstruction((2,2,2),x,b,y)["status"]=="NOT_RULED_OUT"
    assert g.rank((3,3),(1,0,1,0,1,1,1,1,2),(0,))==2
    assert g.rank((2,2),(0,0,0,0),(0,))==0


def test_cut_rank_is_not_sufficiency():
    s,v=g.shared_label(3)
    w=(0,1,1,0,1,0,0,0)
    assert g.obstruction(s,v,s,w)["status"]=="NOT_RULED_OUT"
    assert g.obstruction(s,w,s,v)["status"]=="NOT_RULED_OUT"


def test_dual_and_constructive_network():
    p=[(0,0),(4,0),(0,3)]
    s,v=g.shared_label(3)
    es=[(0,1),(0,2),(1,2),(0,1,2)]
    cert=g.lower_bound(p,es,s,v)
    assert g.verify_bound(p,es,s,v,cert,g._digest(cert))
    assert cert["bound"]>0
    for b in itertools.product(range(2),repeat=len(es)):
        witness=g.equality_witness(3,es,b)==v
        obstructed=bool(g.network_obstruction(s,v,es,b))
        if witness:
            assert not obstructed
            assert sum(x*g.price([p[i] for i in e],1)[0] for e,x in zip(es,b))>=cert["bound"]
        # For this particular equality-map task connectivity is sufficient.
        assert witness!=obstructed
    a=g.search_shared_label(p,es)
    b=g.search_shared_label(p,es,prune=False)
    assert a["upper_price"]==b["upper_price"]==6*g.SCALE
    assert a["witness_checks"]<b["witness_checks"]
    with pytest.raises(ValueError):
        g.lower_bound(p,es,s,v,[10**12]*len(cert["cuts"]))


def test_dual_pin_and_target_binding():
    p=[(0,0),(4,0),(0,3)]
    s,v=g.shared_label(3)
    es=[(0,1),(0,2),(1,2)]
    c=g.lower_bound(p,es,s,v)
    pin=g._digest(c)
    assert not g.verify_bound(p,es,s,v,c,"0"*64)
    assert not g.verify_bound(p,es,s,(0,)*8,c,pin)
    c["bound"]+=1
    assert not g.verify_bound(p,es,s,v,c,g._digest(c))


@pytest.mark.skipif(shutil.which("lean") is None,reason="Lean required")
def test_lean_arithmetic_dual():
    p=[(0,0),(4,0),(0,3)]
    s,v=g.shared_label(3)
    es=[(0,1),(0,2),(1,2),(0,1,2)]
    c=g.lower_bound(p,es,s,v)
    assert verify_dual(p,es,s,v,c,g._digest(c))["status"]=="VERIFIED"
    c["bound"]+=1
    assert verify_dual(p,es,s,v,c,g._digest(c))["status"]=="INVALID_INPUT"


def test_invalid_and_zero_inputs():
    for points in ([],[(1.2,0)],[(10**7,0)],[(0,0,0)]):
        with pytest.raises(ValueError):
            g.price(points,1)
    with pytest.raises(ValueError):
        g.rank((8,)*6,[],(0,))
    with pytest.raises(ValueError):
        g.restrict((2,2),(1,2,3,4),[((1,),),((1,0),(0,1))])
    s,v=g.shared_label(3)
    assert all(d==0 for _,d in g.demands(s,(0,)*8))
    assert g.search_shared_label([(0,0),(1,0),(2,0)],[(0,1)])["status"]=="NO_WITNESS"
