"""Adaptive lookup is a proposal filter: complete search must retain all fits."""
from collections import defaultdict
from fractions import Fraction
from itertools import product
import random

import pytest
from scientia_x.deep_residual import search, normal
from scientia_x.multiplicative_index import MultiplicativeIndex


def test_online_policy_build_reuse_and_budget_fallback():
    partners = [(i, i, (i, i % 2, i % 3)) for i in range(12)]
    full = defaultdict(list)
    for p in partners:
        full[p[2]].append(p)
    remaining = 100

    def charge():
        nonlocal remaining
        if remaining <= 0:
            return False
        remaining -= 1
        return True

    index = MultiplicativeIndex(partners, charge, full_index=full, remaining=lambda: remaining)
    factor, target = (1, 0, 1), (2, 0, 2)
    assert list(index.lookup(factor, target, adaptive=True)) == partners
    assert index.adaptive_scans == 1 and index.insertions == 0
    expected = [p for p in partners if tuple(a*b for a,b in zip(factor,p[2])) == target]
    assert list(index.lookup(factor, target, adaptive=True)) == expected
    assert index.adaptive_indexes == 1 and index.insertions == len(partners)
    assert list(index.lookup(factor, target, adaptive=True)) == expected
    assert index.adaptive_reuses == 1
    assert list(index.lookup((1,1,1),(2,0,2),adaptive=True)) == [partners[2]]
    assert index.adaptive_reuses == 2 and index.insertions == len(partners)
    assert list(index.lookup((1,0,1),(2,1,2),adaptive=True)) == []
    assert index.impossible == 1
    remaining = 4
    for _ in range(2):
        assert list(index.lookup((1,1,0),(2,0,0),adaptive=True)) == partners
    assert index.adaptive_indexes == 1 and remaining == 2


def test_index_count_bound():
    partners = [(i,i,(i,)*5) for i in range(8)]
    index = MultiplicativeIndex(partners,lambda:True,remaining=lambda:10000)
    masks = [p for p in product((0,1),repeat=5) if 0 < sum(p) < 5][:12]
    for factor in masks:
        for _ in range(2):
            candidates = index.lookup(factor,(0,)*5,adaptive=True)
            assert partners[0] in candidates
    assert len(index.indexes) == index.adaptive_indexes == 8
    assert index.insertions == 8*len(partners)


@pytest.mark.parametrize('rows',[((0,),(1,)),((0,),(0,)),
    ((Fraction(1,2),),(0,),(Fraction(-2,3),))])
def test_sparse_sets(rows):
    for target in product((-1,0,1),repeat=len(rows)):
        f = search(rows,target,max_nodes=7,cap=200000,inverse=False)
        a = search(rows,target,max_nodes=7,cap=200000,inverse=True,
                   inverse_multiply=True,adaptive_multiply=True)
        assert f['complete'] and a['complete']
        assert {normal(e,1) for e in f['fits']} == {normal(e,1) for e in a['fits']}
        assert a['attempts'] <= 200000


def test_seeded_two_variable_complete_sets_and_caps():
    rng = random.Random(20261212)
    for _ in range(30):
        rows = tuple(tuple(rng.choice((-1,0,1,Fraction(1,2))) for _ in range(2)) for _ in range(3))
        target = tuple(rng.choice((-1,0,1)) for _ in rows)
        f = search(rows,target,max_nodes=7,cap=200000,inverse=False)
        a = search(rows,target,max_nodes=7,cap=200000,inverse=True,
                   inverse_multiply=True,adaptive_multiply=True)
        assert f['complete'] and a['complete']
        assert {normal(e,2) for e in f['fits']} == {normal(e,2) for e in a['fits']}
        for cap in (1,17,100,500):
            r = search(rows,target,max_nodes=7,cap=cap,inverse=True,
                       inverse_multiply=True,adaptive_multiply=True)
            assert r['attempts'] <= cap
            assert r['complete'] == (r['status'] == 'COMPLETE')
            assert {normal(e,2) for e in r['fits']} <= {normal(e,2) for e in f['fits']}
    with pytest.raises(ValueError):
        search(((0,),(1,)),(0,1),max_nodes=7,cap=100,inverse=True,adaptive_multiply=True)
