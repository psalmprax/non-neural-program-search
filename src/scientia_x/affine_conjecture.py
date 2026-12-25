"""Finite-domain conjecture search: affine vector leaves on legal inputs.

Coefficients are packed output-bit masks. The solver is exact GF(2); domain
restrictions are explicit, not claims about the illegal inputs.
"""
from functools import lru_cache
import random

def affine_fit(pairs, variables):
    """Return (constant, [(input bit, output mask), ...]) or None.

    Gaussian elimination on augmented rows. A dependent row with nonzero
    RHS refutes the proposed affine class; free coefficients are zero.
    """
    variables=tuple(variables); n=len(variables)
    piv={}
    for x,y in pairs:
        row=1 | sum(((x>>q)&1)<<(i+1) for i,q in enumerate(variables))
        while row:
            p=(row&-row).bit_length()-1
            if p not in piv:
                piv[p]=(row,y);break
            a,b=piv[p];row^=a;y^=b
        if not row and y:return None
    vals=[0]*(n+1)
    for p,(row,y) in sorted(piv.items(),reverse=True):
        row^=1<<p
        while row:
            l=row&-row;y^=vals[l.bit_length()-1];row^=l
        vals[p]=y
    return vals[0],tuple((q,v) for q,v in zip(variables,vals[1:]) if v)

def affine_value(leaf,x):
    c,terms=leaf
    for bit,mask in terms:
        if x>>bit&1:c^=mask
    return c

def tree_value(tree,x):
    while tree[0]=='split':
        _,q,a,b=tree;tree=b if x>>q&1 else a
    return affine_value(tree[1],x)

def tree_resources(tree):
    if tree[0]=='affine':
        c,t=tree[1]
        return 0,0,c.bit_count()+sum(m.bit_count() for _,m in t)
    d1,b1,p1=tree_resources(tree[2]);d2,b2,p2=tree_resources(tree[3])
    return max(d1,d2)+1,b1+b2+1,p1+p2

def discover(table,width,*,trials=12,seed=23):
    """Explore split policies; admit a leaf only on exact affine fit.

    Objective mirrors static phase compiler (Q^2*T), with peak depth and
    phase count as tie-breaks. No claim of global optimality.
    """
    if not table or width<1 or width>20 or any(not 0<=x<1<<width or y<0 for x,y in table.items()):
        raise ValueError('invalid bounded truth table')
    pairs=tuple(sorted(table.items()));rng=random.Random(seed)
    reports=[];best=None
    for trial in range(trials):
        priority=list(range(width));rng.shuffle(priority)
        lookahead=trial%4 not in (2,)
        @lru_cache(maxsize=16384)
        def fit(rows,rem):return affine_fit(rows,rem)
        def rec(rows,rem):
            leaf=fit(rows,rem)
            if leaf is not None:return ('affine',leaf)
            opts=[]
            for q in rem:
                lo=tuple(r for r in rows if not r[0]>>q&1);hi=tuple(r for r in rows if r[0]>>q&1)
                if not lo or not hi:continue
                rest=tuple(p for p in rem if p!=q)
                n=len(rows)
                if lookahead:
                    a,b=fit(lo,rest),fit(hi,rest)
                    unresolved=(len(lo) if a is None else 0)+(len(hi) if b is None else 0)
                    # prefer affine leaves, then balance unresolved subproblems
                    key=(unresolved, max(len(lo) if a is None else 0,len(hi) if b is None else 0),abs(len(lo)-len(hi)),priority.index(q))
                else:key=(abs(len(lo)-len(hi)),priority.index(q))
                opts.append((key,q,lo,hi,rest))
            if not opts:raise ArithmeticError('inconsistent leaf')
            _,q,a,b,rest=min(opts,key=lambda x:x[0])
            return ('split',q,rec(a,rest),rec(b,rest))
        tree=rec(pairs,tuple(range(width)))
        assert all(tree_value(tree,x)==y for x,y in pairs)
        d,b,p=tree_resources(tree);q=width+max(0,d-1);t=max(0,b-1)
        key=(q*q*t,q,t,p)
        reports.append(dict(trial=trial,depth=d,branches=b,qubits=q,toffoli=t,phase_ops=p,objective=q*q*t))
        if best is None or key<best[0]:best=key,tree
    return best[1],reports
