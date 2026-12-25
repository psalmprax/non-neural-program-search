"""Find a minimum-degree vector Boolean representation on a legal domain."""
import itertools
import numpy as np

def solve(tb,width,*,max_columns=8192):
    """Exact restricted-domain GF(2) interpolation; bounded exhaustive basis.
    The output on illegal inputs is not specified.
    """
    if not tb or not 1<=width<=20 or (1<<width)>max_columns:
        raise ValueError("basis-search budget exceeded")
    if any(not 0<=x<1<<width or y<0 for x,y in tb.items()):raise ValueError("invalid table")
    # column basis over legal domain, vector output masks reduced independently
    keys=list(tb);rows=list(tb.values());P={};basis=[];rank_by=[]
    xm=np.array(keys,dtype=np.uint64)
    def packed(m):return int.from_bytes(np.packbits((xm&m)==m,bitorder='little').tobytes(),'little')
    for d in range(width+1):
        for inds in itertools.combinations(range(width),d):
            m=sum(1<<j for j in inds);v=packed(m);rep=1<<len(basis)
            while v:
                h=v.bit_length()-1
                if h not in P:P[h]=(v,rep);basis.append(m);break
                u,r=P[h];v^=u;rep^=r
        rank_by.append(len(P))
        if len(P)==len(keys):break
    oc=max(rows).bit_length();coeff=[0]*len(basis)
    for k in range(oc):
        v=sum(((x>>k)&1)<<i for i,x in enumerate(rows));r=0
        while v:
            h=v.bit_length()-1
            if h not in P:raise ValueError('inconsistent')
            a,b=P[h];v^=a;r^=b
        while r:
            bit=r&-r;coeff[bit.bit_length()-1]|=1<<k;r^=bit
    terms=[(m,c) for m,c in zip(basis,coeff) if c]
    return terms,rank_by
