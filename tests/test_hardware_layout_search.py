from scientia_x.hardware_layout_search import search,score
import unittest
import math
import random


def reference_search(interactions, costs, physical_ids, initial, seed, budget):
    """Independent full-objective replay, without any incremental deltas."""
    ids=tuple(physical_ids)
    rng=random.Random(seed)
    mapping=list(initial)
    def full(mapping):
        return sum(costs[mapping[a]][mapping[b]]*w for a,b,w in interactions)
    current=best=initial_cost=full(mapping)
    winner=mapping[:];accepted=0
    for step in range(budget):
        i=rng.randrange(len(mapping));new=rng.choice(ids)
        if new==mapping[i]:continue
        proposed=mapping[:]
        if new in mapping:
            proposed[mapping.index(new)]=mapping[i]
        proposed[i]=new
        value=full(proposed);delta=value-current
        temp=max(1.,(max(1.,best/max(1,len(interactions)))*.30)*(1-step/budget)**2)
        if delta<=0 or rng.random()<math.exp(-delta/temp):
            mapping=proposed;current=value;accepted+=1
            if value<best:best=value;winner=mapping[:]
    return dict(mapping=winner,cost=best,initial_cost=initial_cost,
                budget=budget,seed=seed,accepted=accepted)


class Layout(unittest.TestCase):
    def test_exact_budget(self):
        c=[[abs(i-j) for j in range(8)] for i in range(8)]
        e=[(0,1,3),(1,2,2),(2,3,1)]
        a=search(e,c,range(8),4,19,1000,[0,7,1,6])
        self.assertEqual(a,search(e,c,range(8),4,19,1000,[0,7,1,6]))
        self.assertEqual(a["cost"],score(a["mapping"],e,c))
        self.assertLess(a["cost"],a["initial_cost"])
        with self.assertRaises(ValueError):score([0,0,1,2],e,c)

    def test_directed_costs_match_full_objective_replay(self):
        # Previously caused AssertionError("delta mismatch") on seed 19.
        # Shared directed edges change direction during a pair exchange.
        c=[[0,18,73,98,9,33],[16,0,64,98,58,61],
           [84,49,0,27,13,63],[4,50,56,0,78,98],
           [99,1,90,58,0,35],[93,30,76,14,41,0]]
        edges=[(0,1,1),(1,2,2),(0,2,3)]
        seed=19
        a=search(edges,c,range(6),3,seed,100)
        self.assertEqual(a["cost"],score(a["mapping"],edges,c))
        # Independent complete-objective reference with both swaps and unused
        # sites, repeated weighted interactions and asymmetric or symmetric costs.
        rng=random.Random(3107)
        edges += [(0,1,4)]
        for symmetric in (False,True):
            for seed in range(10):
                c=[[0 if i==j else rng.randrange(1,100)for j in range(6)]for i in range(6)]
                if symmetric:
                    for i in range(6):
                        for j in range(i):c[i][j]=c[j][i]
                initial=rng.sample(range(6),3)
                a=search(edges,c,range(6),3,seed,200,initial)
                self.assertEqual(a,reference_search(edges,c,range(6),initial,seed,200))
