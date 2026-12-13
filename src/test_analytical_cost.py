"""Independent grammar counts, structural costs, and portfolio exclusions."""
from fractions import Fraction
from itertools import product
import random
import pytest
from scientia_x.analytical_cost import LAYER_COUNTS, geometry, structural_bounds, solve_bounded
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import ARMS, run_arm


def independent_counts(n):
    # Sparse coefficient dictionaries represented by sorted tuples. No use
    # of engine normal/combine, target values, or observational deduplication.
    zero=(0,)*n
    leaves={(),((zero,-1),),((zero,1),)}
    leaves.update((((tuple(int(i==j) for j in range(n))),1),) for i in range(n))
    layers={1:leaves}; seen=set(leaves)
    def op(a,b,k):
        d={} if k=='*' else dict(a)
        if k=='*':
            for i,c in a:
                for j,e in b:
                    p=tuple(x+y for x,y in zip(i,j)); d[p]=d.get(p,0)+c*e
        else:
            for p,c in b: d[p]=d.get(p,0)+(c if k=='+' else -c)
        return tuple(sorted((p,c) for p,c in d.items() if c))
    for size in (3,5,7,9):
        # All ordered partitions, deliberately different traversal from engine.
        layer={op(a,b,k) for l in range(1,size,2) for a in layers[l]
               for b in layers[size-1-l] for k in ('+','-','*')}-seen
        layers[size]=layer; seen.update(layer)
    return tuple(map(len,layers.values()))


def test_grammar_counts_independently():
    for n in (1,2):
        assert independent_counts(n)==LAYER_COUNTS[n]
        for size in (3,5,7,9,11):
            lo,parts,q=geometry(n,size)
            assert all(a>0 and b>0 for a,b in parts) and q==sum(4*a*b for a,b in parts)
            rows=tuple(product((-1,0,1),repeat=n))
            r=run_arm('shared_scan',rows,((0,)*len(rows),),size,200000)
            assert r['complete'] and r['attempts']==lo+q


@pytest.mark.parametrize('n',[1,2])
def test_bounds_and_exact_portfolio(n):
    rng=random.Random(909+n)
    for size in (3,5,7,9):
        for t in (1,3):
            rows=tuple(tuple(rng.choice((-1,0,1,Fraction(1,2))) for _ in range(n)) for _ in range(3))
            targets=tuple(dict.fromkeys(tuple(rng.choice((-1,0,1)) for _ in rows) for _ in range(t)))
            bounds=structural_bounds(n,size,len(targets))
            refs={a:run_arm(a,rows,targets,size,200000) for a in ARMS}
            assert all(r['complete'] for r in refs.values())
            assert all(bounds[a][0]<=r['attempts']<=bounds[a][1] for a,r in refs.items())
            assert refs['shared_scan']['attempts']==bounds['shared_scan'][0]
            result=solve_bounded(rows,targets,size,action_cap=200000,budget=2_000_000)
            assert result['status']=='CERTIFIED_PORTFOLIO_MINIMUM'
            assert result['best_attempts']==min(r['attempts'] for r in refs.values())
            assert signature(result,rows,targets)==signature(refs['shared_scan'],rows,targets)
            assert result['attempts']==sum(1+r['attempts'] for r in result['trace'])
            assert all(r['cap']==200000 for r in result['trace'] if r['arm']=='separate_adaptive')
            for budget in (1,100,1000):
                b=solve_bounded(rows,targets,size,action_cap=200000,budget=budget)
                assert b['attempts']<=budget
                if b['complete']:
                    assert signature(b,rows,targets)==signature(refs['shared_scan'],rows,targets)
                else:
                    assert not b['fits']
                if b['status']=='CERTIFIED_PORTFOLIO_MINIMUM':
                    assert b['best_attempts']==result['best_attempts']


def test_explicit_cap_and_uncertainty():
    rows=tuple(product(range(-2,3),repeat=2)); targets=(tuple(x*x*y*y for x,y in rows),)
    for cap in (1,800,1000,2000,4000):
        refs=[run_arm(a,rows,targets,7,cap) for a in ARMS]
        r=solve_bounded(rows,targets,7,action_cap=cap,budget=50000)
        completed=[x['attempts'] for x in refs if x['complete']]
        if completed:
            assert r['status']=='CERTIFIED_PORTFOLIO_MINIMUM' and r['best_attempts']==min(completed)
        else:
            assert r['status']=='NO_COMPLETE_ACTION' and not r['fits']
    partial=solve_bounded(rows,targets,7,action_cap=200000,budget=1000)
    assert partial['complete'] and partial['status']=='BEST_OBSERVED' and partial['unresolved']
    with pytest.raises(ValueError): solve_bounded(rows,targets,7,action_cap=True,budget=1000)


def test_exact_forward_reservation_and_certificate():
    rows=tuple(product(range(-2,3),repeat=2))
    targets=tuple(tuple(x*x+k*y for x,y in rows) for k in range(-7,9))
    scan=structural_bounds(2,7,len(targets))['shared_scan'][0]
    result=solve_bounded(rows,targets,7,action_cap=200000,budget=scan+1)
    assert result['complete'] and result['best_arm']=='shared_scan'
    assert result['attempts']==scan+1 and result['status']=='BEST_OBSERVED'
    assert result['unresolved']=={'shared_global':structural_bounds(2,7,len(targets))['shared_global'][0]}
    full=solve_bounded(rows,targets,7,action_cap=200000,budget=2000000)
    assert full['status']=='CERTIFIED_PORTFOLIO_MINIMUM'
    assert full['best_arm']=='shared_scan'
    assert full['trace'][0]['cap']==scan-1 and not full['trace'][0]['complete']
    assert full['excluded']['shared_global']=='BOUND_DOMINATED_AFTER_SEARCH'
