"""Public ODE-X 002: cross-task feature inheritance from exact obstructions.

A finite typed feature grammar, not unrestricted representation invention.
No target labels, evaluation values or target-derived features enter acquisition.
"""
from fractions import Fraction
from itertools import combinations_with_replacement
from collections import Counter
import hashlib
import json
from .axiom_obstruction import reduce_rows, Work, Exhausted

DIM=4
FEATURES=tuple(combinations_with_replacement(range(DIM),2))
BASE=tuple((i,) for i in range(DIM))
FULL=((),)+BASE+FEATURES
ARMS=("direct","incremental","static","successful","obstruction")
CAP=1000000

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def validate(rows):
    rows=tuple((tuple(x),y) for x,y in rows)
    if not 1<=len(rows)<=64 or any(len(x)!=DIM or any(type(v) is not int or abs(v)>1000 for v in x)
                                   or type(y) is not int or abs(y)>10**12 for x,y in rows):
        raise ValueError("invalid bounded observations")
    if len({x for x,y in rows})!=len(rows):
        raise ValueError("duplicate observation inputs")
    return rows

def source_id(rows):
    # Reordering the same observations does not create another supporting source.
    return digest(sorted(validate(rows)))

def feature(x,key):
    if not key:
        return 1
    if len(key)==1:
        return x[key[0]]
    return x[key[0]]*x[key[1]]

def design(rows,keys,work):
    out=[]
    for i,(x,y) in enumerate(rows):
        work.charge("row_checks",len(keys))
        out.append((i,tuple(feature(x,k) for k in keys),y))
    return out

def incremental(equations,width,work):
    """Exact streaming echelon solver; processes each observation once."""
    basis={}
    for _,xs,y in equations:
        row=[Fraction(v) for v in xs+(y,)]
        for col,b in sorted(basis.items()):
            work.charge("algebra_ops")
            f=row[col]
            if f:
                work.charge("algebra_ops",2*(width+1))
                row=[v-f*w for v,w in zip(row,b)]
        work.charge("algebra_ops",width+1)
        pivot=next((i for i in range(width) if row[i]),None)
        if pivot is None:
            if row[-1]:
                return None,()
            continue
        f=row[pivot]
        work.charge("algebra_ops",width+1)
        basis[pivot]=[v/f for v in row]
    pivots=tuple(sorted(basis))
    if len(pivots)!=width:
        return list(basis.values()),pivots
    result=[Fraction(0)]*width
    for p in reversed(pivots):
        work.charge("algebra_ops",2*(width-p))
        result[p]=basis[p][-1]-sum(basis[p][j]*result[j] for j in range(p+1,width))
    return [[*([0]*width),v] for v in result],pivots

def fit(rows,keys,work,stream=False):
    equations=design(rows,keys,work)
    matrix,pivots=(incremental if stream else reduce_rows)(equations,len(keys),work)
    if matrix is None:
        return "INCONSISTENT",None
    if len(pivots)!=len(keys):
        return "AMBIGUOUS",None
    return "CONSISTENT",tuple(row[-1] for row in matrix)

def obstruction(rows,work):
    """Eliminate only affine columns in one augmented matrix.

    The remaining rows encode exact affine-annihilating combinations of
    observations. A nonlinear feature is proposed only if its residual column
    spans the nonzero target residual. No coefficient or expression is supplied.
    """
    raw=design(rows,FULL,work)
    matrix=[[Fraction(v) for v in xs+(y,)] for _,xs,y in raw]
    n=len(FULL)+1
    affine=1+DIM
    pos=0
    for col in range(affine):
        pivot=None
        for i in range(pos,len(matrix)):
            work.charge("algebra_ops")
            if matrix[i][col]:
                pivot=i
                break
        if pivot is None:
            return dict(status="AFFINE_RANK_DEFICIENT",features=[])
        matrix[pos],matrix[pivot]=matrix[pivot],matrix[pos]
        f=matrix[pos][col]
        work.charge("algebra_ops",n)
        matrix[pos]=[v/f for v in matrix[pos]]
        for i in range(pos+1,len(matrix)):
            work.charge("algebra_ops")
            f=matrix[i][col]
            if f:
                work.charge("algebra_ops",2*n)
                matrix[i]=[a-f*b for a,b in zip(matrix[i],matrix[pos])]
        pos+=1
    residual=matrix[pos:]
    work.charge("algebra_ops",len(residual))
    witness=next((i for i,r in enumerate(residual) if r[-1]),None)
    if witness is None:
        return dict(status="NO_AFFINE_OBSTRUCTION",features=[])
    matches=[]
    for j,key in enumerate(FEATURES,start=affine):
        work.charge("candidate_visits")
        v=residual[witness][j]
        if not v:
            continue
        factor=residual[witness][-1]/v
        work.charge("algebra_ops",len(residual)+1)
        if all(r[j]*factor==r[-1] for r in residual):
            matches.append(list(key))
    return dict(status="UNIQUE_REPAIR" if len(matches)==1 else "UNRESOLVED_REPAIR",
                features=matches,residual=[str(r[-1]) for r in residual])

def acquire(sources,method):
    if method not in ("successful","obstruction"):
        raise ValueError("unknown acquisition method")
    sources=tuple(validate(r) for r in sources)
    if not 1<=len(sources)<=16 or len({source_id(r) for r in sources})!=len(sources):
        raise ValueError("invalid or duplicate sources")
    work=Work(CAP)
    events=[]
    votes=Counter()
    previous=digest({"version":1,"method":method})
    for source in sources:
        if method=="obstruction":
            evidence=obstruction(source,work)
            features=evidence["features"] if evidence["status"]=="UNIQUE_REPAIR" else []
        else:
            status,c=fit(source,FULL,work)
            features=[list(k) for k,v in zip(FULL,c or ()) if len(k)==2 and v]
            evidence=dict(status=status,features=features)
        for k in features:
            votes[tuple(k)]+=1
        event=dict(source_sha256=source_id(source),ordered_input_sha256=digest(source),evidence=evidence)
        h=digest([previous,event])
        events.append(dict(previous=previous,event=event,sha256=h))
        previous=h
    # Fixed training-only criterion: two distinct sources; at most two features.
    selected=sorted((k for k,v in votes.items() if v>=2),key=lambda k:(-votes[k],k))[:2]
    return dict(version=1,method=method,events=events,head=previous,
                selected=[list(k) for k in selected],work=vars(work))

def replay(memory,sources):
    # Recompute the entire deterministic acquisition, not merely its hash chain.
    if acquire(sources,memory["method"])!=memory:
        raise ValueError("memory replay mismatch")
    return tuple(tuple(k) for k in memory["selected"])

def solve(rows,arm,selected=()):
    rows=validate(rows)
    if arm not in ARMS or any(k not in FEATURES for k in selected) or len(set(selected))!=len(selected):
        raise ValueError("invalid arm or feature set")
    work=Work(CAP)
    keys=FULL
    status="UNRESOLVED_BUDGET"
    c=None
    fallback=False
    try:
        if arm in ("static","successful","obstruction"):
            # Static sparse grammar uses the same fixed cardinality as learned
            # grammar, without seeing sources. Full fallback preserves coverage.
            keys=((),)+BASE+(FEATURES[:2] if arm=="static" else tuple(selected))
            status,c=fit(rows,keys,work)
            if status!="CONSISTENT":
                fallback=True
                keys=FULL
                status,c=fit(rows,keys,work)
        else:
            status,c=fit(rows,keys,work,stream=arm=="incremental")
    except Exhausted:
        status,c="UNRESOLVED_BUDGET",None
    return dict(status=status,keys=[list(k) for k in keys],
                coefficients=[str(v) for v in c] if c is not None else None,
                scope="declared_basis_only",fallback=fallback,work=vars(work))

def verify(report,training,evaluation):
    # Independent evaluator: no calls to design, feature, fit, or acquisition.
    if report["status"]!="CONSISTENT":
        if report["coefficients"] is not None:
            raise ValueError("invalid abstention")
        return "ABSTAIN"
    keys=[tuple(k) for k in report["keys"]]
    if len(keys)!=len(set(keys)) or any(k not in FULL for k in keys) or len(keys)!=len(report["coefficients"]):
        raise ValueError("invalid expression")
    c=[Fraction(v) for v in report["coefficients"]]
    def predict(x):
        result=Fraction(0)
        for k,v in zip(keys,c):
            for j in k:
                v*=x[j]
            result+=v
        return result
    if any(predict(x)!=y for x,y in training):
        return "TRAINING_MISMATCH"
    return "EVALUATION_MATCH" if all(predict(x)==y for x,y in evaluation) else "EVALUATION_MISMATCH"
