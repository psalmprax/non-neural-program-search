"""Finite, non-neural injective device placement. No hardware statistics claims."""
from __future__ import annotations
from dataclasses import dataclass
import math
import random

@dataclass(frozen=True)
class Placement:
    mapping: tuple[int,...]
    cost: int


def score(mapping, interactions, costs):
    if len(set(mapping))!=len(mapping):
        raise ValueError("noninjective placement")
    return sum(int(costs[mapping[a]][mapping[b]])*w for a,b,w in interactions)


def search(interactions, costs, physical_ids, logical_count, seed, budget, initial=None):
    """Fixed proposal budget; pair exchanges or move onto unused physical site.
    Integer objective and independently replayed accepted witness. Costs may be
    directed: each (a, b, w) charges costs[mapping[a]][mapping[b]] * w,
    preserving endpoint order even when a pair is exchanged. No extrapolation.
    """
    interactions=tuple(interactions)
    ids=tuple(sorted(set(physical_ids)))
    if not 1<=logical_count<=len(ids) or budget<1 or type(budget)is not int:
        raise ValueError("invalid bounded search")
    if any(not (0<=a<b<logical_count and type(w)is int and w>0)
           for a,b,w in interactions):
        raise ValueError("invalid interaction")
    rng=random.Random(seed)
    inc=tuple(initial) if initial is not None else tuple(rng.sample(ids,logical_count))
    if len(inc)!=logical_count or not set(inc)<=set(ids):
        raise ValueError("invalid initial mapping")
    value=score(inc,interactions,costs)
    best=Placement(inc,value);accepted=0
    neighbors=[[] for _ in range(logical_count)]
    for edge,(a,b,w) in enumerate(interactions):
        neighbors[a].append(edge);neighbors[b].append(edge)
    p=list(inc);reverse={x:i for i,x in enumerate(p)}
    # Exact edge-score difference, including shared edge under pair exchange.
    for step in range(budget):
        i=rng.randrange(logical_count);new=rng.choice(ids);old=p[i]
        if new==old:continue
        j=reverse.get(new)
        # Re-evaluate only incident interactions; preserve direction and count
        # every input interaction once, including a directed edge between i
        # and j whose endpoints are swapped. Edge IDs preserve multiplicity.
        affected=set(neighbors[i])
        if j is not None:affected.update(neighbors[j])
        def after(k):
            return new if k==i else old if k==j else p[k]
        delta=0
        for edge in affected:
            a,b,w=interactions[edge]
            delta+=w*(int(costs[after(a)][after(b)])-int(costs[p[a]][p[b]]))
        temp=max(1.,(max(1.,best.cost/max(1,len(interactions)))*.30)*(1-step/budget)**2)
        if delta<=0 or rng.random()<math.exp(-delta/temp):
            if j is not None:p[j]=old;reverse[old]=j
            else:del reverse[old]
            p[i]=new;reverse[new]=i;value+=delta;accepted+=1
            if value<best.cost:
                if score(p,interactions,costs)!=value:raise AssertionError("delta mismatch")
                best=Placement(tuple(p),value)
    if score(best.mapping,interactions,costs)!=best.cost:raise AssertionError("score mismatch")
    return dict(mapping=list(best.mapping),cost=best.cost,initial_cost=score(inc,interactions,costs),
                budget=budget,seed=seed,accepted=accepted)
