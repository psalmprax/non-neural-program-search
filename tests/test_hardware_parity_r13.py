from itertools import combinations
import random
import pytest
from scientia_x.hardware_parity_tree import tree_word,linear,groups,route_star

def test_dirty_all_subsets_and_directions():
    edges=[(0,1),(1,2),(1,3),(3,4),(3,5)]
    for k in range(1,6):
        for terms in combinations(range(1,6),k):
            for fan in (False,True):
                word=tree_word(0,terms,edges,fan)
                assert linear(6,word)==linear(6,[(0,t) if fan else (t,0) for t in terms])
    with pytest.raises(ValueError):tree_word(0,[1,1],edges)

def test_dependencies():
    rng=random.Random(123)
    for _ in range(40):
        ops=[tuple(rng.sample(range(6),2)) for _ in range(30)]
        assert linear(6,ops)==linear(6,[e for block in groups(ops) for e in block])
    assert groups([])==[]
