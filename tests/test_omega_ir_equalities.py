import pytest
from scientia_x.omega_ir_equalities import neighbors, saturate


def test_saturation():
    p = [(1,1,1),(2,1,1),(1,2,1),(2,2,1)]
    assert saturate(p)["cost"][0]==1
    assert saturate(p,1)["status"]=="LIMIT"
    with pytest.raises(ValueError):
        saturate(p,False)


def test_every_edge_matches_direct_evaluation():
    def apply(terms,a,b):
        r=0
        for x,y,z in terms:
            if (a&x).bit_count() & (b&y).bit_count() & 1:
                r^=z
        return r
    for old,new in neighbors(((1,1,1),(1,2,2),(2,1,2),(2,2,1),(1,2,1))):
        for a in range(4):
            for b in range(4):
                assert apply(old,a,b)==apply(new,a,b)
