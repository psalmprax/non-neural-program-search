"""Complete-set parity and resource controls for fused projection groups."""
from fractions import Fraction
from itertools import product
import random

import pytest

from scientia_x import resumable_catalog as rc
from scientia_x.cost_profiles import signature
from scientia_x.fused_residual import solve
from scientia_x.meta_residual_plan import run_arm


@pytest.mark.parametrize('size',[3,7,9])
def test_fused_complete_sets(tmp_path,size):
    cat=tmp_path/'catalog.db'
    assert rc.advance(cat,2,size-2,budget=200000)['complete']
    s=rc.CatalogSession(cat,2,size-2)
    grids=(tuple(product(range(-2,3),repeat=2)),((0,0),(1,0),(0,1)),
           ((Fraction(1,2),0),(0,Fraction(-1,3)),(1,1)))
    for rows in grids:
        targets=tuple(dict.fromkeys(tuple(f(*row) for row in rows) for f in
                       (lambda x,y:x*y,lambda x,y:x+y,lambda x,y:x**6+y**6)))
        ref=run_arm('shared_scan',rows,targets,size,200000)
        assert ref['complete']
        for capacity in (0,8,4096):
            r=solve(s,rows,targets,size,budget=200000,capacity=capacity)
            assert r['complete'] and signature(r,rows,targets)==signature(ref,rows,targets)
            assert r['attempts']==sum(r['counts'].values())
            assert r['peak_index_entries']<=capacity
            if capacity==0:
                assert r['counts']['insertions']==r['counts']['probes']==r['index_builds']==0
            for b in (1,r['attempts']-1):
                limited=solve(s,rows,targets,size,budget=b,capacity=capacity)
                assert not limited['complete'] and not limited['fits']
                assert limited['attempts']<=b


def test_seeded_sparse_and_rational(tmp_path):
    cat=tmp_path/'catalog.db'
    rc.advance(cat,2,5,budget=200000); s=rc.CatalogSession(cat,2,5)
    rng=random.Random(1313)
    for _ in range(40):
        rows=tuple(tuple(rng.choice((-1,0,1,Fraction(1,2))) for _ in range(2)) for _ in range(3))
        targets=tuple(dict.fromkeys(tuple(rng.choice((-1,0,1)) for _ in rows) for _ in range(3)))
        capacity=rng.choice((0,8,32,4096))
        ref=run_arm('shared_scan',rows,targets,7,200000)
        r=solve(s,rows,targets,7,budget=200000,capacity=capacity)
        assert ref['complete'] and r['complete']
        assert signature(r,rows,targets)==signature(ref,rows,targets)
        assert r['peak_index_entries']<=capacity
        assert r['attempts']==sum(r['counts'].values())
        for b in (1,r['attempts']-1):
            t=solve(s,rows,targets,7,budget=b,capacity=capacity)
            assert not t['complete'] and not t['fits'] and t['attempts']<=b


def test_identity_and_limits(tmp_path):
    cat=tmp_path/'catalog.db'
    rc.advance(cat,1,5,budget=200000); s=rc.CatalogSession(cat,1,5)
    rows=((0,),(1,),(2,)); targets=((0,1,4),)
    with pytest.raises(rc.CheckpointError):
        solve(s,rows,targets,9,budget=100)
    for bad in (False,-1,4097):
        with pytest.raises(ValueError):
            solve(s,rows,targets,7,budget=100,capacity=bad)
    with pytest.raises(ValueError):
        solve(s,rows,targets,7,budget=0)
