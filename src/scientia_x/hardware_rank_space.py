"""Non-overlapping finite research ranks and deterministic exploration streams."""
from math import gcd
N_AGENTS=10_000_000_000_000

def _int(x):
    return type(x) is int

def interval(total,agent,agents=N_AGENTS):
    if not (_int(total) and _int(agent) and _int(agents) and 0<agents<=total and 0<=agent<agents):
        raise ValueError("nonempty interval domain")
    q,r=divmod(total,agents)
    lo=agent*q+min(agent,r)
    return lo,lo+q+(agent<r)

def owner(total,rank,agents=N_AGENTS):
    if not (_int(rank) and _int(total) and _int(agents) and 0<agents<=total and 0<=rank<total):
        raise ValueError("rank domain")
    q,r=divmod(total,agents);cut=(q+1)*r
    return rank//(q+1) if rank<cut else r+(rank-cut)//q

def permute(index,size,multiplier,offset):
    """Affine permutation, which does not duplicate ranks within a finite stratum."""
    if not all(map(_int,(index,size,multiplier,offset))) or not (size>0 and 0<=index<size and gcd(multiplier,size)==1):
        raise ValueError("permutation domain")
    return (multiplier*index+offset)%size

def adaptive_allocation(budget,pilot,results):
    """Fixed total census incl. pilot; exploration floor and deterministic allocation."""
    if not _int(budget) or not _int(pilot) or pilot<1 or not results or budget<pilot*len(results):
        raise ValueError("budget")
    if any(not _int(x) or not 0<=x<=pilot for x in results):
        raise ValueError("pilot outcome")
    n=len(results);remaining=budget-n*pilot
    floor=remaining//(4*n);left=remaining-floor*n
    weights=[x+1 for x in results];den=sum(weights)
    target=[pilot+floor+left*w//den for w in weights]
    for j in sorted(range(n),key=lambda j:(-(left*weights[j]%den),j))[:budget-sum(target)]:
        target[j]+=1
    assert sum(target)==budget
    return target
