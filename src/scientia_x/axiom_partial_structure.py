"""ODE-X 010: exact partial binary prediction-structure acquisition.

All rank-bounded conclusions are conditional on rank <= 2 over GF(2).
Missing values are never supplied to a learner. Advisory, no verdict authority.
"""
from functools import lru_cache
from itertools import combinations, permutations
import hashlib
import json

ARMS=("unconstrained","rowspace","prefix","relations")
CAP=1000000
MAX_DIM=6

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def validate(matrix):
    rows=tuple(tuple(r) for r in matrix)
    if not 3<=len(rows)<=MAX_DIM or not 3<=len(rows[0])<=MAX_DIM or any(
        len(r)!=len(rows[0]) or any(v is not None and (type(v) is not int or v not in (0,1)) for v in r)
        for r in rows):
        raise ValueError("invalid incomplete binary matrix")
    return rows

class Exhausted(Exception):
    pass

class Work:
    def __init__(self,cap):
        if type(cap) is not int or not 1<=cap<=CAP:
            raise ValueError("invalid logical budget")
        self.cap=cap
        self.units=0
    def charge(self,n=1):
        if self.units+n>self.cap:
            raise Exhausted
        self.units+=n

def compatible(row,v):
    return all(x is None or x==((v>>j)&1) for j,x in enumerate(row))

def row_domains(rows,work):
    width=len(rows[0])
    out=[]
    for row in rows:
        work.charge((1<<width)*width)
        out.append(frozenset(v for v in range(1<<width) if compatible(row,v)))
    return tuple(out)

def planes(width,work):
    # Every rank <=2 row space lies in a plane since width >=3.
    # Canonical triples eliminate equivalent choices of a basis.
    found=set()
    for a,b in combinations(range(1,1<<width),2):
        work.charge()
        c=a^b
        if b<c:
            # a<b<c, exactly one generating pair per plane.
            found.add((0,a,b,c))
    return tuple(sorted(found))

def rowspace_support(rows,work):
    domains=row_domains(rows,work)
    supports=[set() for _ in rows]
    for plane in planes(len(rows[0]),work):
        local=[]
        for d in domains:
            work.charge(4)
            valid=d.intersection(plane)
            if not valid:
                break
            local.append(valid)
        if len(local)==len(rows):
            for s,v in zip(supports,local):
                s.update(v)
    return supports if all(supports) else None

def prefix_support(rows,work):
    # Independent completion strategy: enumerate row choices, incrementally
    # maintain their generated linear span, memoize feasible suffixes.
    domains=row_domains(rows,work)
    order=sorted(range(len(rows)),key=lambda i:(len(domains[i]),i))
    @lru_cache(None)
    def recurse(i,span):
        work.charge()
        if i==len(rows):
            return ()
        support=[set() for _ in range(len(rows)-i)]
        for v in sorted(domains[order[i]]):
            work.charge()
            if v in span:
                nxt=span
            elif len(span)==4:
                continue
            else:
                nxt=tuple(sorted(set(span)|{v^s for s in span}))
            suffix=recurse(i+1,nxt)
            if suffix is not None:
                support[0].add(v)
                for out,ins in zip(support[1:],suffix):
                    out.update(ins)
        return tuple(frozenset(s) for s in support) if support[0] else None
    s=recurse(0,(0,))
    if s is None:
        return None
    out=[None]*len(rows)
    for i,j in enumerate(order):
        out[j]=s[i]
    return out

def det3(block):
    # Characteristic two: signs in determinant expansion coincide.
    return (block[0][0]*block[1][1]*block[2][2]^
            block[0][0]*block[1][2]*block[2][1]^
            block[0][1]*block[1][0]*block[2][2]^
            block[0][1]*block[1][2]*block[2][0]^
            block[0][2]*block[1][0]*block[2][1]^
            block[0][2]*block[1][1]*block[2][0])

def propagate(rows,work):
    a=[list(r) for r in rows]
    events=[]
    while True:
        changed=False
        for ri in combinations(range(len(a)),3):
            for ci in combinations(range(len(a[0])),3):
                work.charge(9)
                missing=[(i,j) for i in ri for j in ci if a[i][j] is None]
                if len(missing)>1:
                    continue
                block=[[a[i][j] for j in ci] for i in ri]
                if not missing:
                    if det3(block):
                        events.append(dict(rows=list(ri),cols=list(ci),contradiction=True))
                        return tuple(map(tuple,a)),events,False
                    continue
                i,j=missing[0]
                u,v=ri.index(i),ci.index(j)
                block[u][v]=0
                d0=det3(block)
                block[u][v]=1
                d1=det3(block)
                if d0==d1==1:
                    events.append(dict(rows=list(ri),cols=list(ci),contradiction=True))
                    return tuple(map(tuple,a)),events,False
                if d0!=d1:
                    a[i][j]=d0
                    events.append(dict(rows=list(ri),cols=list(ci),cell=[i,j],value=d0))
                    changed=True
        if not changed:
            return tuple(map(tuple,a)),events,True

def consensus(supports,width):
    if supports is None:
        return None
    return [[next(iter(bits)) if len(bits)==1 else None
             for j in range(width)
             for bits in ({(v>>j)&1 for v in s},)] for s in supports]

def learn(matrix,arm,cap=CAP):
    rows=validate(matrix)
    if arm not in ARMS:
        raise ValueError("unknown learner")
    work=Work(cap)
    trace=[]
    pred=None
    status="UNRESOLVED_BUDGET"
    try:
        if arm=="unconstrained":
            pred=[list(r) for r in rows]
        else:
            reduced=rows
            valid=True
            if arm=="relations":
                reduced,trace,valid=propagate(rows,work)
            if valid:
                supports=(prefix_support if arm=="prefix" else rowspace_support)(reduced,work)
                pred=consensus(supports,len(rows[0]))
        status=("NO_MODEL" if pred is None else "UNIQUE_BOUNDED" if all(
            v is not None for r in pred for v in r) else "AMBIGUOUS")
    except Exhausted:
        pred=None
    body=dict(arm=arm,cap=cap,work=work.units,status=status,prediction=pred,trace=trace,
              source_sha256=digest(rows),scope="unconstrained" if arm=="unconstrained" else "GF2_rank_at_most_2")
    return dict(body,sha256=digest(body))

def replay_relations(matrix,trace):
    a=[list(r) for r in validate(matrix)]
    for k,e in enumerate(trace):
        ri,ci=e["rows"],e["cols"]
        if len(ri)!=3 or len(ci)!=3 or ri!=sorted(set(ri)) or ci!=sorted(set(ci)) or any(
            type(i) is not int or not 0<=i<len(a) for i in ri) or any(
            type(j) is not int or not 0<=j<len(a[0]) for j in ci):
            raise ValueError("invalid minor indices")
        missing=[(i,j) for i in ri for j in ci if a[i][j] is None]
        if len(missing)>1:
            raise ValueError("minor not applicable")
        def determinant(value):
            # Independent permutation expansion.
            return sum(
                a[ri[0]][ci[p[0]]] * a[ri[1]][ci[p[1]]] * a[ri[2]][ci[p[2]]]
                if not missing else product_minor(a,ri,ci,p,missing[0],value)
                for p in permutations(range(3)))%2
        allowed=[v for v in (0,1) if determinant(v)==0]
        if e.get("contradiction") is True:
            if allowed or k!=len(trace)-1:
                raise ValueError("false or nonterminal contradiction")
            return False
        if len(missing)!=1 or e["cell"]!=list(missing[0]) or allowed!=[e["value"]]:
            raise ValueError("false relation witness")
        i,j=missing[0]
        a[i][j]=e["value"]
    return True

def product_minor(a,ri,ci,p,cell,value):
    v=1
    for i,j in zip(ri,(ci[k] for k in p)):
        v*=value if (i,j)==cell else a[i][j]
    return v

def independent_support(matrix):
    # Enumerate ordered independent generators, deduplicate by their set.
    # No production rowspace, prefix, determinant or propagation calls.
    rows=validate(matrix)
    w=len(rows[0])
    spaces={frozenset((0,a,b,a^b)) for a in range(1,1<<w)
            for b in range(1,1<<w) if a!=b}
    possible=[[set() for _ in r] for r in rows]
    feasible=False
    for space in spaces:
        words=[tuple((v>>j)&1 for j in range(w)) for v in space]
        local=[[word for word in words if all(x is None or x==y for x,y in zip(row,word))]
               for row in rows]
        if all(local):
            feasible=True
            for i,words in enumerate(local):
                for word in words:
                    for j,v in enumerate(word):
                        possible[i][j].add(v)
    return [[next(iter(s)) if len(s)==1 else None for s in r] for r in possible] if feasible else None

def audit(matrix,report,evaluation):
    rows=validate(matrix)
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"] or report["source_sha256"]!=digest(rows):
        raise ValueError("report binding mismatch")
    if report["arm"] not in ARMS or type(report["cap"]) is not int or not 1<=report["cap"]<=CAP or type(report["work"]) is not int or not 0<=report["work"]<=report["cap"]:
        raise ValueError("invalid reported resource contract")
    if report["scope"]!=("unconstrained" if report["arm"]=="unconstrained" else "GF2_rank_at_most_2"):
        raise ValueError("incorrect applicability scope")
    if report["arm"]=="relations":
        valid=replay_relations(rows,report["trace"])
    else:
        if report["trace"]:
            raise ValueError("unexpected relation trace")
        valid=True
    if report["status"]=="UNRESOLVED_BUDGET":
        if report["prediction"] is not None:
            raise ValueError("incomplete prediction promoted")
    else:
        expected=[list(r) for r in rows] if report["arm"]=="unconstrained" else independent_support(rows)
        if not valid and expected is not None:
            raise ValueError("false contradiction")
        status="NO_MODEL" if expected is None else "UNIQUE_BOUNDED" if all(v is not None for r in expected for v in r) else "AMBIGUOUS"
        if report["prediction"]!=expected or report["status"]!=status:
            raise ValueError("exact completion audit disagreement")
    missing={(i,j) for i,r in enumerate(rows) for j,v in enumerate(r) if v is None}
    if len(evaluation)!=len(missing) or {(i,j) for i,j,_ in evaluation}!=missing or any(
        type(v) is not int or v not in (0,1) for _,_,v in evaluation):
        raise ValueError("reserved evaluation must cover exactly missing cells")
    pred=report["prediction"]
    counts=dict(matches=0,mismatches=0,abstentions=0)
    for i,j,v in evaluation:
        p=pred[i][j] if pred is not None else None
        counts["abstentions" if p is None else "matches" if p==v else "mismatches"]+=1
    return counts
