"""Reproduce the constructed RME I adaptive Horner comparison.

Run from repository root with PYTHONPATH=src python scripts/bench_rme_representation.py.
Not an externally frozen or independent scientific benchmark.
"""
from itertools import product
from random import Random
import json
from scientia_x.reasoning_graph import node
from scientia_x.representation_search import optimize


def run():
    rng=Random(17043)
    basis=[e for e in product(range(3),repeat=3) if sum(e)<=4]
    rows=[]
    for i in range(60):
        p=[[list(e),str(rng.choice([-2,-1,1,2]))] for e in sorted(rng.sample(basis,8))]
        r=optimize(node('claim',dict(dimension=3,left=p,right=p)))
        rows.append(dict(case=i,polynomial=p,**r))
    ok=[r for r in rows if r['status']=='EXACT_PROOF']
    return dict(cases=len(rows),verified=len(ok),unresolved=len(rows)-len(ok),
                improved_expanded=sum(r['costs']['selected']<r['costs']['expanded'] for r in ok),
                improved_fixed=sum(r['costs']['selected']<r['costs']['best_fixed'] for r in ok),
                evaluation_cost={k:sum(r['costs'][k] for r in ok) for k in ('expanded','best_fixed','selected')},
                search_work={k:sum(r.get(k,0) for r in rows) for k in ('work','fixed_search_work','adaptive_search_work','verification_work')})


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
