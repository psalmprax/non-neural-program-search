"""ODE-X structural quotient discovery: exact, finite, advisory only.

Discover a shared linear coordinate from repeated observation collisions.
The representation is a bounded ridge-polynomial meta-grammar, not arbitrary
mathematical language invention. No task labels or future values enter fitting.
"""
from collections import Counter
from fractions import Fraction
from itertools import product, combinations
from math import gcd
from .axiom_obstruction import Work, Exhausted, reduce_rows
from .axiom_obstruction_transfer import digest

DIM=3
DEGREE=3
CAP=1000000
ARMS=("dense","direct_ridge","successful","joint_ridge","obstruction")

def validate(rows):
    rows=tuple((tuple(x),y) for x,y in rows)
    if not 1<=len(rows)<=64 or any(
        len(x)!=DIM or any(type(v) is not int or abs(v)>100 for v in x)
        or type(y) is not int or abs(y)>10**12 for x,y in rows
    ) or len({x for x,y in rows})!=len(rows):
        raise ValueError("invalid bounded observations")
    return rows

def canonical(v):
    g=gcd(*v)
    if not g:
        return None
    v=tuple(x//g for x in v)
    return v if next(x for x in v if x)>0 else tuple(-x for x in v)

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])

DIRECTIONS=tuple(sorted({canonical(v) for v in product(range(-2,3),repeat=DIM) if any(v)}))
MONOMIALS=tuple(sorted((p for p in product(range(DEGREE+1),repeat=DIM) if sum(p)<=DEGREE),
                       key=lambda p:(sum(p),p)))

def source_id(rows):
    return digest(sorted(validate(rows)))

def projected_fit(rows,direction,work):
    values={}
    for x,y in rows:
        work.charge("row_checks",DIM)
        t=dot(x,direction)
        if t in values and values[t]!=y:
            return "INCONSISTENT",None
        values[t]=y
    pairs=sorted(values.items())
    # Fewer than four distinct coordinates can always be interpolated,
    # but do not identify a unique polynomial of degree at most three.
    if len(pairs)<DEGREE+1:
        return "AMBIGUOUS",None
    # Exact Newton divided differences; output an ordinary power polynomial.
    nodes=[x for x,_ in pairs[:DEGREE+1]]
    coeff=[Fraction(y) for _,y in pairs[:DEGREE+1]]
    for k in range(1,len(nodes)):
        for i in range(len(nodes)-1,k-1,-1):
            work.charge("algebra_ops",3)
            coeff[i]=(coeff[i]-coeff[i-1])/(nodes[i]-nodes[i-k])
    for t,y in pairs:
        p=coeff[-1]
        for j in range(len(nodes)-2,-1,-1):
            work.charge("algebra_ops",3)
            p=coeff[j]+(t-nodes[j])*p
        if p!=y:
            return "INCONSISTENT",None
    power=[coeff[-1]]
    for j in range(len(nodes)-2,-1,-1):
        work.charge("algebra_ops",3*len(power)+1)
        nxt=[Fraction(0)]*(len(power)+1)
        for k,v in enumerate(power):
            nxt[k]-=nodes[j]*v
            nxt[k+1]+=v
        nxt[0]+=coeff[j]
        power=nxt
    return "CONSISTENT",tuple(power)

def candidates(rows,work,directions=DIRECTIONS):
    found=[]
    for a in directions:
        work.charge("candidate_visits")
        status,c=projected_fit(rows,a,work)
        if status!="INCONSISTENT":
            found.append((a,status,c))
    return found

def dense_fit(rows,work):
    equations=[]
    for i,(x,y) in enumerate(rows):
        work.charge("row_checks",len(MONOMIALS)*DIM)
        vals=tuple(x[0]**p[0]*x[1]**p[1]*x[2]**p[2] for p in MONOMIALS)
        equations.append((i,vals,y))
    m,p=reduce_rows(equations,len(MONOMIALS),work)
    if m is None:
        return "INCONSISTENT",None
    if len(p)!=len(MONOMIALS):
        return "AMBIGUOUS",None
    return "CONSISTENT",tuple(r[-1] for r in m)

def acquire(sources,method):
    src=tuple(validate(r) for r in sources)
    if method not in ("successful","joint_ridge","obstruction") or not 1<=len(src)<=16 or len({source_id(r) for r in src})!=len(src):
        raise ValueError("invalid source library")
    work=Work(CAP)
    events=[]
    votes=Counter()
    common=set(DIRECTIONS)
    selected=None
    status="UNRESOLVED"
    try:
        for rows in src:
            if method=="obstruction":
                witnesses={}
                for i,j in combinations(range(len(rows)),2):
                    x,y=rows[i]
                    z,w=rows[j]
                    work.charge("row_checks",DIM)
                    if y==w:
                        d=canonical(tuple(a-b for a,b in zip(x,z)))
                        if d is not None:
                            witnesses.setdefault(d,[i,j])
                votes.update(witnesses.keys())
                evidence=dict(collisions=[dict(direction=list(k),indices=v) for k,v in sorted(witnesses.items())])
            else:
                found=candidates(rows,work)
                feasible={a for a,_,_ in found}
                common &= feasible
                unique=len(found)==1 and found[0][1]=="CONSISTENT"
                if unique:
                    votes[found[0][0]]+=1
                evidence=dict(feasible=[list(a) for a in sorted(feasible)],unique_success=unique)
            events.append(dict(source_sha256=source_id(rows),ordered_sha256=digest(rows),evidence=evidence))
        if method=="obstruction":
            repeated=sorted(d for d,n in votes.items() if n>=2)
            pair=next(((a,b) for a,b in combinations(repeated,2) if any(cross(a,b))),None)
            if pair:
                a=canonical(cross(*pair))
                if a in DIRECTIONS and all(dot(a,d)==0 for d in repeated):
                    selected=a
        elif method=="joint_ridge":
            if len(common)==1:
                selected=next(iter(common))
        else:
            supported=[a for a,n in votes.items() if n>=2]
            if len(supported)==1:
                selected=supported[0]
        if selected is not None:
            # Collision evidence is only a proposal. Every source must admit
            # a uniquely determined projected cubic with exact training fit.
            if all(projected_fit(rows,selected,work)[0]=="CONSISTENT" for rows in src):
                status="SOURCE_CONSISTENT"
            else:
                selected=None
    except Exhausted:
        selected=None
        status="UNRESOLVED_BUDGET"
    body=dict(version=1,method=method,status=status,events=events,
              votes=[[list(k),v] for k,v in sorted(votes.items())],
              selected=list(selected) if selected is not None else None,work=vars(work))
    return dict(body,sha256=digest(body))

def replay(memory,sources):
    if acquire(sources,memory["method"])!=memory:
        raise ValueError("quotient memory replay mismatch")
    return tuple(memory["selected"]) if memory["selected"] is not None else None

def solve(rows,arm,selected=None):
    rows=validate(rows)
    if arm not in ARMS or selected is not None and selected not in DIRECTIONS:
        raise ValueError("invalid arm or coordinate")
    work=Work(CAP)
    status="UNRESOLVED_BUDGET"
    coeff=None
    direction=None
    basis="dense"
    fallback=False
    try:
        if arm=="direct_ridge":
            found=candidates(rows,work)
            if len(found)==1 and found[0][1]=="CONSISTENT":
                direction,status,coeff=found[0]
                basis="ridge"
            else:
                fallback=True
                status,coeff=dense_fit(rows,work)
        elif arm!="dense" and selected is not None:
            status,coeff=projected_fit(rows,selected,work)
            if status=="CONSISTENT":
                direction=selected
                basis="ridge"
            else:
                fallback=True
                status,coeff=dense_fit(rows,work)
        else:
            fallback=arm!="dense"
            status,coeff=dense_fit(rows,work)
    except Exhausted:
        status,coeff="UNRESOLVED_BUDGET",None
    return dict(status=status,basis=basis,direction=list(direction) if direction else None,
                coefficients=[str(v) for v in coeff] if coeff is not None else None,
                scope="declared_basis_only",fallback=fallback,work=vars(work))

def verify(report,training,evaluation):
    # Independent evaluator; does not call projected_fit, dot, or dense_fit.
    if report["status"]!="CONSISTENT":
        if report["coefficients"] is not None:
            raise ValueError("invalid abstention")
        return "ABSTAIN"
    coeff=tuple(Fraction(v) for v in report["coefficients"])
    basis=report["basis"]
    if basis=="ridge":
        a=tuple(report["direction"])
        if a not in DIRECTIONS or len(coeff)!=DEGREE+1:
            raise ValueError("invalid ridge expression")
        def predict(x):
            t=sum(a[j]*x[j] for j in range(DIM))
            return sum(c*t**i for i,c in enumerate(coeff))
    elif basis=="dense" and len(coeff)==len(MONOMIALS) and report["direction"] is None:
        def predict(x):
            return sum(c*x[0]**p[0]*x[1]**p[1]*x[2]**p[2] for p,c in zip(MONOMIALS,coeff))
    else:
        raise ValueError("invalid dense expression")
    if any(predict(x)!=y for x,y in training):
        return "TRAINING_MISMATCH"
    return "EVALUATION_MATCH" if all(predict(x)==y for x,y in evaluation) else "EVALUATION_MISMATCH"
