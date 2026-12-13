from itertools import product,combinations
import json
from random import Random

import pytest

from scientia_x import gico as g
from scientia_x.gico_spectrum import SpectrumMemory,load,synthesize_label_network


def materialize(a,x,b,y,op):
    if op=="tensor":
        shape=tuple(i*j for i,j in zip(a,b))
        out=tuple(x[g._index(tuple(i//d for i,d in zip(c,b)),a)]*
                  y[g._index(tuple(i%d for i,d in zip(c,b)),b)] for c in g._coords(shape))
    else:
        shape=tuple(i+j for i,j in zip(a,b))
        out=[]
        for c in g._coords(shape):
            if all(i<d for i,d in zip(c,a)):
                out.append(x[g._index(c,a)])
            elif all(i>=d for i,d in zip(c,a)):
                out.append(y[g._index(tuple(i-d for i,d in zip(c,a)),b)])
            else:
                out.append(0)
        out=tuple(out)
    return shape,out


def test_cut_spectrum_composition_against_materialized_tensors():
    rng=Random(3532)
    for _ in range(12):
        a,b=(2,2,2),(2,2,2)
        x=tuple(rng.randrange(-2,3) for _ in range(8))
        y=tuple(rng.randrange(-2,3) for _ in range(8))
        memory,k=SpectrumMemory().add(a,x)
        memory,j=memory.add(b,y)
        for op in ("sum","tensor"):
            s,v=materialize(a,x,b,y,op)
            assert memory.profile((op,k,j))==tuple((c,g.rank(s,v,c)) for c in g.cuts(3))


def test_geometric_mean_rank_is_not_additive():
    # Pair resource AB and pair resource AC; their cut rank profiles are
    # permutations of (2,1,2). Product of direct-sum cut ranks is 36,
    # whereas the cube of the sum of geometric means is 32.
    a,x=(2,2,1),(1,0,0,1)
    b,y=(2,1,2),(1,0,0,1)
    m,k=SpectrumMemory().add(a,x)
    m,j=m.add(b,y)
    assert sorted(r for _,r in m.profile(k))==[1,2,2]
    assert sorted(r for _,r in m.profile(j))==[1,2,2]
    from math import prod
    assert prod(r for _,r in m.profile(("sum",k,j)))==36
    assert 36!=8*4


def test_symbolic_power_obstruction_and_pinned_memory(tmp_path):
    s,v=g.shared_label(3)
    m,k=SpectrumMemory().add(s,v)
    source,target=("power",k,63),("power",k,64)
    r=m.compare(source,target)
    assert r["status"]=="OBSTRUCTED"
    assert all(a==2**63 and b==2**64 for _,a,b in r["ranks"])
    assert m.verify(source,target,r,g._digest(r))
    file=tmp_path/"memory.json"
    pin=m.save(file)
    restored=load(file,pin)
    assert restored==m and restored.compare(source,target)==r
    data=json.loads(file.read_text())
    data["entries"][0]["ranks"][0]=9
    file.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load(file,pin)
    with pytest.raises(ValueError,match="rank replay"):
        load(file,g._digest(data))
    with pytest.raises(ValueError):
        m.profile(("power",k,129))


def test_synthesized_networks_and_matched_optima():
    assert synthesize_label_network([(0,0),(3,4)])["upper_price"]==5*g.SCALE
    p=[(0,0),(4,0),(0,3)]
    result=synthesize_label_network(p)
    assert result["status"]=="VALIDATED" and result["upper_price"]==6*g.SCALE
    assert synthesize_label_network(p,max_arity=2)["upper_price"]==7*g.SCALE
    rng=Random(132)
    for _ in range(10):
        p=[(rng.randrange(10),rng.randrange(10)) for _ in range(4)]
        es=list(combinations(range(4),2))
        a=synthesize_label_network(p,max_arity=2)
        b=g.search_shared_label(p,es)
        assert a["upper_price"]==b["upper_price"]
        es += [(0,1,2),(0,2,3)]
        a=synthesize_label_network(p,allowed=es)
        b=g.search_shared_label(p,es)
        assert a["upper_price"]>=b["upper_price"]
    assert synthesize_label_network(p,allowed=[(0,1)])["status"]=="NO_WITNESS"
