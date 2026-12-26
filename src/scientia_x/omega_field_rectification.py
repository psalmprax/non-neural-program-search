"""Bounded theory-constrained repair of a binary field tensor.

Alternate coordinate anchors generate hypotheses; the original observation is
never altered in place. A candidate is admitted by residual bound and unique
best among the examined candidates, not claimed globally unique. Independent
certificate checking is deliberately outside this module.
"""
from scientia_x.omega_field_isotopy import discover, apply
import random

def _mul(a,b,p):
    z=0;n=p.bit_length()-1
    while b:
        if b&1:z^=a
        b>>=1;a<<=1
        if a>>n:a^=p
    return z

def reconstruct(c):
    p=c["polynomial"];o=c["poly_to_out"]
    return tuple(tuple(apply(o,_mul(a,b,p)) for b in c["right_to_poly"]) for a in c["left_to_poly"])

def hypotheses(T,attempts=8,seed=0):
    n=len(T)
    if n not in (12,24) or any(len(r)!=n or any(not 0<=z<1<<n for z in r) for r in T):raise ValueError("tensor")
    if not 1<=attempts<=64:raise ValueError("attempts")
    rng=random.Random(seed);seen={};failed=0
    for i in range(attempts):
        a=list(range(n));b=list(range(n))
        if i:rng.shuffle(a);rng.shuffle(b)
        U=[[T[x][y] for y in b] for x in a]
        try:
            c=discover(U)
            c["left_to_poly"]=[c["left_to_poly"][a.index(j)] for j in range(n)]
            c["right_to_poly"]=[c["right_to_poly"][b.index(j)] for j in range(n)]
            pred=reconstruct(c)
            delta=[(x,y,T[x][y],pred[x][y]) for x in range(n) for y in range(n) if T[x][y]!=pred[x][y]]
        except (ValueError,IndexError,StopIteration):
            failed+=1;continue
        if pred not in seen:seen[pred]={"certificate":c,"edits":delta,"anchor":(a[0],b[0]),"votes":0}
        seen[pred]["votes"]+=1
    return list(seen.values()),failed

def repair(T,attempts=8,max_edits=1,seed=0):
    if max_edits<0:raise ValueError("max_edits")
    pool,failed=hypotheses(T,attempts,seed)
    if not pool:return {"status":"NO_HYPOTHESIS","attempts":attempts,"failed":failed}
    pool.sort(key=lambda c:(len(c["edits"]),-c["votes"]))
    best=pool[0];cost=len(best["edits"])
    tied=sum(len(c["edits"])==cost for c in pool)
    if cost>max_edits or tied!=1:return {"status":"REJECTED","attempts":attempts,"failed":failed,"best_residual":cost,"ties":tied}
    return {"status":"CANDIDATE_REPAIR","attempts":attempts,"failed":failed,"distinct_hypotheses":len(pool),**best}
