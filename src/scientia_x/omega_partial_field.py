"""Field-tensor completion from three observed slices.

A full anchor row/column defines coordinates; a complete generator row
defines multiplication by one element. Its cyclic powers recover an entire
field model without imputing a missing product. Admission is bounded by the
observed residual; uniqueness is only relative to the generated hypotheses.
"""
import random
from scientia_x.omega_field_isotopy import apply, invert
from scientia_x.omega_field_rectification import reconstruct

def _irreducible(p,n):
    def rem(a,b):
        while a and a.bit_length()>=b.bit_length():
            a^=b<<(a.bit_length()-b.bit_length())
        return a
    x=2
    for i in range(1,n+1):
        sq=sum(1<<(2*j) for j in range(n) if x>>j&1)
        x=rem(sq,p)
        if i<=n//2 and n%i==0:
            a,b=p,x^2
            while b:a,b=b,rem(a,b)
            if a!=1:return False
    return x==2

def complete(T,attempts=16,max_edits=1,seed=0):
    n=len(T)
    if n not in (12,24) or any(len(r)!=n or any(v is not None and (not isinstance(v,int) or not 0<=v<1<<n) for v in r) for r in T):raise ValueError("invalid observations")
    if attempts<1 or max_edits<0:raise ValueError("invalid budget")
    rows=[i for i in range(n) if all(v is not None for v in T[i])]
    cols=[j for j in range(n) if all(T[i][j] is not None for i in range(n))]
    candidates=[(a,b,g) for a in rows for b in cols for g in rows if g!=a]
    rng=random.Random(seed);rng.shuffle(candidates)
    pools={};failed=0
    for a,b,g in candidates[:attempts]:
        L=[T[i][b] for i in range(n)]
        R=T[a]
        try:
            invert(L);Ri=invert(R)
            unit=T[a][b]
            powers=[unit]
            for _ in range(n):
                powers.append(apply(T[g],apply(Ri,powers[-1])))
            reverse=invert(powers[:n])
            p=(1<<n)|apply(reverse,powers[n])
            if not _irreducible(p,n):raise ValueError("not a field")
            c={"degree":n,"polynomial":p,"unit":unit,"generator":L[g],
               "left_to_poly":[apply(reverse,x) for x in L],
               "right_to_poly":[apply(reverse,x) for x in R],"poly_to_out":powers[:n]}
            pred=reconstruct(c)
            errors=[(i,j,T[i][j],pred[i][j]) for i in range(n) for j in range(n) if T[i][j] is not None and T[i][j]!=pred[i][j]]
            if pred not in pools:pools[pred]={"certificate":c,"edits":errors,"votes":0,"anchors":[a,b,g]}
            pools[pred]["votes"]+=1
        except ValueError:failed+=1
    count=min(attempts,len(candidates))
    info={"attempts":count,"failed":failed,"complete_rows":len(rows),"complete_cols":len(cols),"missing":sum(v is None for r in T for v in r),"hypotheses":len(pools)}
    if not pools:return {"status":"NO_HYPOTHESIS",**info}
    best=min(len(x["edits"]) for x in pools.values())
    nt=sum(len(x["edits"])==best for x in pools.values())
    if best>max_edits or nt!=1:return {"status":"REJECTED","residual":best,"ties":nt,**info}
    x=next(x for x in pools.values() if len(x["edits"])==best)
    return {"status":"CANDIDATE_COMPLETION",**info,**x}

def commutative_fill(T,a,b):
    """Solve erased whole words from commutativity in normalized coordinates.
    Unique only in this linear constraint system with these fixed anchors.
    Inconsistent or underdetermined systems abstain.
    """
    n=len(T);L=[T[i][b] for i in range(n)];R=T[a]
    if any(v is None for v in L+list(R)):raise ValueError("incomplete anchor")
    Li,Ri=invert(L),invert(R)
    erased=[(i,j) for i in range(n) for j in range(n) if T[i][j] is None]
    ids={ij:k for k,ij in enumerate(erased)}
    def bits(x):
        while x:
            t=x&-x;yield t.bit_length()-1;x^=t
    # Each entry is (unknown-word coefficients, known word).
    left=[]
    for i in range(n):
        row=[]
        for j in range(n):
            mask=val=0
            for k in bits(Li[i]):
                v=T[k][j]
                if v is None:mask^=1<<ids[k,j]
                else:val^=v
            row.append((mask,val))
        left.append(row)
    normal=[]
    for i in range(n):
        row=[]
        for j in range(n):
            mask=val=0
            for k in bits(Ri[j]):
                x,y=left[i][k];mask^=x;val^=y
            row.append((mask,val))
        normal.append(row)
    pivots={}
    for i in range(n):
        for j in range(i):
            x,y=normal[i][j];z,w=normal[j][i];x^=z;y^=w
            while x:
                k=x.bit_length()-1
                if k not in pivots:pivots[k]=(x,y);break
                u,v=pivots[k];x^=u;y^=v
            else:
                if y:raise ValueError("inconsistent commutativity")
    if len(pivots)!=len(erased):raise ValueError("underdetermined erasures")
    values=[]
    for k in range(len(erased)):
        mask,val=pivots[k]
        for j in bits(mask^(1<<k)):val^=values[j]
        values.append(val)
    result=[list(r) for r in T]
    for (i,j),v in zip(erased,values):result[i][j]=v
    return result

def complete_symmetry(T,attempts=8,seed=0):
    """Independent candidate arm; no observed edits allowed."""
    from scientia_x.omega_field_isotopy import discover
    n=len(T)
    if n not in (12,24) or any(len(r)!=n or any(v is not None and (not isinstance(v,int) or not 0<=v<1<<n) for v in r) for r in T):raise ValueError("observations")
    if attempts<1:raise ValueError("attempts")
    anchors=[(a,b) for a in range(n) if all(x is not None for x in T[a]) for b in range(n) if all(T[i][b] is not None for i in range(n))]
    rng=random.Random(seed);rng.shuffle(anchors);pool={}
    for a,b in anchors[:attempts]:
        try:
            U=commutative_fill(T,a,b)
            c=discover(U)
            if not _irreducible(c["polynomial"],n) or reconstruct(c)!=tuple(map(tuple,U)):continue
            key=tuple(map(tuple,U));pool[key]=c
        except ValueError:continue
    if len(pool)!=1:return {"status":"NO_HYPOTHESIS" if not pool else "REJECTED","attempts":min(len(anchors),attempts)}
    return {"status":"CANDIDATE_COMPLETION","edits":[],"certificate":next(iter(pool.values())),"attempts":min(len(anchors),attempts)}
