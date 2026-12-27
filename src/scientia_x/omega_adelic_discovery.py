"""Experimental definition synthesis via bounded ANF feature linear algebra.
No referee import; proposed identities must be checked on the actual domain.
"""
from itertools import combinations
def discover_anf(n,examples,degree=2):
    if not 1<=n<=24 or not 1<=degree<=3:raise ValueError('definition bounds')
    features=[sum(1<<i for i in c) for d in range(degree+1) for c in combinations(range(n),d)]
    if not examples or len(features)>3000:raise ValueError('feature bounds')
    basis={};m=len(features)
    for x,y in examples:
        if type(x) is not int or not 0<=x<1<<n or y not in (0,1):raise ValueError('example')
        row=sum(1<<i for i,f in enumerate(features) if x&f==f);b=int(y)
        while row:
            k=row.bit_length()-1
            if k not in basis:basis[k]=(row,b);break
            r,t=basis[k];row^=r;b^=t
        if not row and b:raise ValueError('inconsistent observation')
    sol=0
    for k,(r,b) in sorted(basis.items()):
        if ((sol&r).bit_count()&1)!=b:sol|=1<<k
    return {'terms':[f for i,f in enumerate(features) if sol>>i&1],'feature_count':m,'rank':len(basis),'unique_in_grammar':len(basis)==m}
def counterexample_refine(n,initial,oracle,degree=2,limit=512):
    """Exploratory oracle-query synthesis; full truth domain <=12 for CEGIS."""
    if n>12:raise ValueError('exhaustive oracle cap')
    obs=[(x,int(oracle(x))) for x in initial]
    for _ in range(limit):
        r=discover_anf(n,obs,degree)
        bad=next((x for x in range(1<<n) if (sum(x&f==f for f in r['terms'])%2)!=oracle(x)),None)
        if bad is None:return {**r,'queries':obs,'status':'PROPOSED'}
        obs.append((bad,int(oracle(bad))))
    raise ValueError('counterexample budget')
