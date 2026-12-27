"""Experimental shared nonlinear subproduct discovery (no referee imports)."""
from itertools import combinations
from collections import Counter
import random

def factors(outputs,phase,policy='greedy',seed=0,limit=8):
    if policy not in ('greedy','largest','random') or type(limit) is not int or not 0<=limit<=32:raise ValueError('factor policy')
    rng=random.Random(seed);terms=[list(x) for x in outputs]+[list(phase)];chosen=[]
    for _ in range(limit):
        counts=Counter()
        for row in terms:
            for m in row:
                if m.bit_count()<3:continue
                bits=[i for i in range(m.bit_length()) if m>>i&1]
                for size in (2,3,4):
                    for c in combinations(bits,size):
                        v=sum(1<<j for j in c)
                        if all(v&f!=f for f in chosen):counts[v]+=1
        cand=[m for m,n in counts.items() if n>=2 and all(m!=f for f in chosen)]
        if not cand:break
        score=lambda m:(counts[m]-1)*(m.bit_count()-1)
        if policy=='random':m=rng.choice(sorted(cand,key=lambda m:(-score(m),m))[:16])
        elif policy=='largest':m=max(cand,key=lambda m:(m.bit_count(),score(m),-m))
        else:m=max(cand,key=lambda m:(score(m),counts[m],-m))
        chosen.append(m)
        # Exclude terms already represented by a shared product; independent
        # shared factors only. Lowerer will choose one best matching factor.
        terms=[[t for t in row if t&m!=m] for row in terms]
    return chosen
