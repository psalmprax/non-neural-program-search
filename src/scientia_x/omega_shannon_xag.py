"""Shared multi-output Boolean network search using Shannon differences.
Candidate truth-table verification and nonlinear-span lower bound are
independent in APEDP. The AND count is not a reversible circuit cost.
"""
import numpy as np
from functools import lru_cache

def synthesize(tables,n,order):
    if tuple(sorted(order))!=tuple(range(n)) or n>12:raise ValueError('variable order')
    count=1<<n;nodes=[('CONST',0),('CONST',1)]+[('INPUT',i) for i in range(n)];unique={}
    def gate(op,a,b):
        if a==b:return 0 if op=='XOR' else a
        if a>b:a,b=b,a
        if op=='XOR' and a==0:return b
        if op=='AND' and a==0:return 0
        if op=='AND' and a==1:return b
        key=(op,a,b)
        if key not in unique:unique[key]=len(nodes);nodes.append(key)
        return unique[key]
    # At depth k the next variable is highest in the local truth index.
    idx=np.arange(count,dtype=np.uint32);perm=np.zeros(count,dtype=np.uint32)
    for i,v in enumerate(reversed(order)):perm|=((idx>>i)&1)<<v
    @lru_cache(maxsize=None)
    def f(t,k):
        if t==0:return 0
        if t==(1<<(1<<k))-1:return 1
        half=1<<(k-1);mask=(1<<half)-1;lo=t&mask;hi=t>>half
        a=f(lo,k-1)
        if lo==hi:return a
        delta=f(lo^hi,k-1);v=2+order[n-k]
        return gate('XOR',a,gate('AND',v,delta))
    outs=[]
    for t in tables:
        b=np.unpackbits(np.frombuffer(t.to_bytes((count+7)//8,'little'),dtype=np.uint8),bitorder='little')[:count]
        u=int.from_bytes(np.packbits(b[perm],bitorder='little').tobytes(),'little')
        outs.append(f(u,n))
    return {'n':n,'order':list(order),'nodes':nodes,'outputs':outs,'and_count':sum(x[0]=='AND' for x in nodes)}
