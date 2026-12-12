"""Direct-product oracle and full compatible-set regression controls."""
from collections import defaultdict
from fractions import Fraction
from itertools import product
import pytest
from scientia_x.deep_residual import search, normal
from scientia_x.multiplicative_index import MultiplicativeIndex, ProbeLimit


@pytest.mark.parametrize('reuse',[False,True])
@pytest.mark.parametrize('alphabet',[(-1,0,1),(Fraction(-1,2),0,Fraction(2,3))])
def test_exhaustive_masked_partner_oracle(alphabet,reuse):
    cols=list(product(alphabet,repeat=3))
    partners=[(i,i,v) for i,v in enumerate(cols)]+[('duplicate','duplicate',cols[0])]
    full=defaultdict(list)
    for p in partners:
        full[p[2]].append(p)
    index=MultiplicativeIndex(partners,lambda:True,full_index=full if reuse else None)
    targets=set(cols)|{tuple(a*b for a,b in zip(x,y)) for x in cols for y in cols}
    for factor in cols:
        for target in targets:
            expected=[b for b in partners if tuple(a*c for a,c in zip(factor,b[2]))==target]
            assert list(index.lookup(factor,target))==expected
    assert index.probes==len(cols)*len(targets)
    assert index.insertions==(6 if reuse else 7)*len(partners)


def test_partial_index_is_not_cached():
    remaining=2
    def charge():
        nonlocal remaining
        if not remaining: return False
        remaining-=1
        return True
    b=[(i,i,(i,0)) for i in range(3)]
    index=MultiplicativeIndex(b,charge)
    with pytest.raises(ProbeLimit):
        index.lookup((1,0),(1,0))
    assert not index.indexes
    assert index.probes==1 and index.insertions==1
    remaining=4
    assert list(index.lookup((1,0),(1,0)))==[b[1]]
    assert remaining==0


@pytest.mark.parametrize('rows',[((0,),(1,)),((0,),(0,)),
    ((Fraction(1,2),),(0,),(Fraction(-2,3),))])
def test_complete_sparse_compatible_set(rows):
    for target in product((-1,0,1),repeat=len(rows)):
        a=search(rows,target,max_nodes=7,cap=200000,inverse=False)
        b=search(rows,target,max_nodes=7,cap=200000,inverse=True,inverse_multiply=True)
        assert a['complete'] and b['complete']
        assert {normal(e,1) for e in a['fits']}=={normal(e,1) for e in b['fits']}
        assert b['multiply_probes']>0
        assert b['attempts']<=200000


def test_cap_and_mode_validation():
    rows=((0,),(1,))
    for cap in (1,20,50,100):
        r=search(rows,(0,1),max_nodes=7,cap=cap,inverse=True,inverse_multiply=True)
        assert r['attempts']<=cap
        assert r['complete']==(r['status']=='COMPLETE')
    with pytest.raises(ValueError):
        search(rows,(0,1),max_nodes=7,cap=100,inverse=False,inverse_multiply=True)
    with pytest.raises(ValueError):
        search(rows,(0,1),max_nodes=7,cap=100,inverse=True,inverse_multiply=True,tolerance=1)
