"""Non-neural exact extraction schedule search under a reversible linear-map contract."""
from random import Random

def net(n,edges):
    rows=[1<<i for i in range(n)]
    for a,b in edges:rows[b]^=rows[a]
    return tuple(rows)

def serial_layers(edges):
    result=[];todo=list(edges)
    while todo:
        used=set();remaining=[];layer=[]
        for a,b in todo:
            if a in used or b in used:remaining.append((a,b))
            else:used.update((a,b));layer.append((a,b))
        result.append(layer);todo=remaining
    return result

def discover(n,edges,budget=4096,seed=3110):
    """Fixed proposal budget. Exact equality of all CNOT maps, regardless of state preparation."""
    if type(n)is not int or n<1 or type(budget)is not int or budget<1 or any(type(a)is not int or type(b)is not int or a==b or not(0<=a<n and 0<=b<n)for a,b in edges) or len(set(edges))!=len(edges):raise ValueError("schedule input")
    target=net(n,edges)
    # Original sequential order by check type provides a safe schedule.
    best=[];last=[-1]*n
    for e in edges:
        a,b=e;i=max(last[a],last[b])+1
        while len(best)<=i:best.append([])
        best[i].append(e);last[a]=last[b]=i
    assert net(n,[e for l in best for e in l])==target
    rank=lambda l:(len(l),tuple(tuple(x)for x in l))
    rng=Random(seed);valid=0;seen=set()
    for _ in range(budget):
        order=list(edges);rng.shuffle(order)
        layers=serial_layers(order)
        t=tuple(tuple(sorted(x))for x in layers)
        if t in seen:continue
        seen.add(t)
        if net(n,[e for l in t for e in l])!=target:continue
        valid+=1
        if rank(t)<rank(best):best=[list(x)for x in t]
    return dict(layers=best,depth=len(best),proposals=budget,unique=len(seen),valid=valid)
