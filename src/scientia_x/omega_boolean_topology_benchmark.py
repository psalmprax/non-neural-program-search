"""Small exact Boolean synthesis and generic graph feature comparisons."""
from collections import Counter
import random
import numpy as np
from scientia_x.omega_nonlinear_discovery import generators,perm_gate,advance,shortest_path,conjecture

def unate(table,n):
    signs=[]
    for j in range(n):
        diffs={table[x|(1<<j)]-table[x] for x in range(1<<n) if not x>>j&1}
        signs.append(not (-1 in diffs and 1 in diffs))
    return all(signs)

def boolean_study(seeds=64):
    rng=random.Random(137);gs=generators(3);count=Counter();before=after=0;ccx0=ccx1=0
    for _ in range(seeds):
        seq=[rng.choice(gs) for j in range(12)];p=tuple(range(8))
        for g in seq:p=advance(p,perm_gate(g,3))
        q=shortest_path(p);got=tuple(range(8))
        for g in q:got=advance(got,perm_gate(g,3))
        if got!=p:raise ValueError("permutation mismatch")
        c=conjecture(3,lambda x:(p[x],0))
        count["gate_wins"]+=len(q)<len(seq);count["unate_outputs"]+=sum(unate([(x>>j)&1 for x in p],3) for j in range(3))
        before+=len(seq);after+=len(q);ccx0+=sum(g[0]=="CCX" for g in seq);ccx1+=sum(g[0]=="CCX" for g in q)
    return {"scope":"synthetic three-wire exact permutation graph","seeds":seeds,"gates_before":before,"gates_after":after,"ccx_before":ccx0,"ccx_after":ccx1,**count}

def topology_study():
    # Basic three graph-family identification with permutation invariant
    # degree and cyclomatic number. Synthetic only, not a patent classifier.
    tested=correct=0
    for n in range(4,20):
        for kind in ("path","cycle","star"):
            A=np.zeros((n,n),dtype=np.int8)
            pairs=[(j,j+1) for j in range(n-1)] if kind!="star" else [(0,j) for j in range(1,n)]
            if kind=="cycle":pairs.append((n-1,0))
            for a,b in pairs:A[a,b]=A[b,a]=1
            r=np.random.default_rng(n);p=r.permutation(n);A=A[p][:,p];D=A.sum(0)
            pred="cycle" if np.all(D==2) else "star" if np.max(D)==n-1 else "path"
            tested+=1;correct+=pred==kind
    return {"scope":"synthetic known connected simple graphs","tested":tested,"correct":correct}
