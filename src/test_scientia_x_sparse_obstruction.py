from fractions import Fraction
from itertools import product
from math import prod
import pytest
from scientia_x.sparse_obstruction import assess_sparse


def test_irregular_recovery():
    f = lambda x,y: 2*x*y+x*x-3*y+4
    points = [(0,0),(1,0),(0,1),(2,0),(0,2),(1,1),(3,2),(-2,3)]
    train = [(x,y,f(x,y)) for x,y in points]
    held = [(x,y,f(x,y)) for x,y in [(4,1),(5,2),(-3,4),(2,5)]]
    good = assess_sparse(train,held,degree=2)
    assert good["status"] == "VALIDATED_INTERACTION"
    assert good["exact_error"] == "0"
    bad = assess_sparse(train,[(x,y,z+1) for x,y,z in held],degree=2)
    assert bad["status"] == "UNRESOLVED"
    assert good["fit"] == bad["fit"]
    assert good["predictions"] == bad["predictions"]


def test_nullspace_certificate():
    train = [(x,x,x*x) for x in range(8)]
    held = [(x,x+1,x*x) for x in range(8,12)]
    result = assess_sparse(train,held,degree=2)
    assert result["fit"]["status"] == "UNDERIDENTIFIED"
    assert result["holdout_evaluations"] == 0
    witness = list(map(Fraction,result["fit"]["nullspace"]))
    assert any(witness)
    for x,y,_ in train:
        assert sum(c*prod(v**k for v,k in zip((x,y),i))
                   for c,i in zip(witness,result["basis"])) == 0


def test_additive_inconsistent_and_invalid():
    points = list(product(range(3),repeat=2))
    train = [(x,y,x*x+y) for x,y in points]
    held = [(x,y,x*x+y) for x,y in product(range(3,5),repeat=2)]
    assert assess_sparse(train,held,degree=2)["status"] == "UNRESOLVED"
    corrupt = [(*r[:-1],r[-1]+int(j==8)) for j,r in enumerate(train)]
    assert assess_sparse(corrupt,held,degree=2)["fit"]["status"] == "INCONSISTENT"
    with pytest.raises(ValueError):
        assess_sparse(train,held,degree=True)
    with pytest.raises(ValueError):
        assess_sparse(train,train,degree=2)
