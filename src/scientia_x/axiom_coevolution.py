"""Public ODE-X 007: bounded algebraic operator/experiment co-synthesis.

Initial polynomial language; linear-in-output relation lifting admits quotients.
All possible operators in the declared finite envelope remain eligible, even
if the initial polynomial language fits. No scientific promotion authority.
"""
from fractions import Fraction
from itertools import product, combinations
from functools import lru_cache
from .axiom_obstruction import Work, Exhausted, reduce_rows
from .axiom_obstruction_transfer import digest

BOUND=2
DEN=(0,1,2)
CAP=1000000
MAX_X=31
HOLDOUT=(32,33,37)
INITIAL=(0,1)
ARMS=("enumeration_grid","elimination_grid","relation_witness")
BUDGET=5

def numerator(m,x):
    return m[0]+m[1]*x+m[2]*x*x

def predict(m,x):
    if type(x) is not int or not 0<=x<=max(HOLDOUT):
        raise ValueError("outside declared nonnegative integer domain")
    return Fraction(numerator(m,x),1+m[3]*x)

def difference(a,b):
    # Numerator of f_a-f_b. Denominators are strictly positive on domain.
    return (a[0]-b[0], a[1]+a[0]*b[3]-b[1]-b[0]*a[3],
            a[2]+a[1]*b[3]-b[2]-b[1]*a[3],a[2]*b[3]-b[2]*a[3])

def canonical(ms):
    out=[]
    for m in sorted(set(ms),key=lambda m:(m[3]!=0,m)):
        if not any(not any(difference(m,n)) for n in out):
            out.append(m)
    return tuple(sorted(out))

@lru_cache(maxsize=1)
def universe():
    return canonical(tuple((*n,d) for n in product(range(-BOUND,BOUND+1),repeat=3) for d in DEN))

def checked(rows):
    rows=tuple((x,Fraction(y)) for x,y in rows)
    if not 1<=len(rows)<=MAX_X+1 or len({x for x,_ in rows})!=len(rows) or any(
        type(x) is not int or not 0<=x<=MAX_X or abs(y)>10**9 or y.denominator>10**6 for x,y in rows):
        raise ValueError("invalid bounded evidence")
    return rows

def matches(m,rows,work):
    for x,y in rows:
        work.charge("row_checks",4)
        if predict(m,x)!=y:
            return False
    return True

def candidates(rows,method,work):
    if method=="enumeration_grid":
        out=[]
        for m in universe():
            work.charge("candidate_visits")
            if matches(m,rows,work):
                out.append(m)
        return tuple(out)
    # Implicit relation n0+n1*x+n2*x^2-y*d*x=y.
    # Exact elimination leaves free integer variables; no optimizer guesses.
    equations=[(i,(1,x,x*x,-y*x),y) for i,(x,y) in enumerate(rows)]
    mat,pivots=reduce_rows(equations,4,work)
    if mat is None:
        return ()
    free=[j for j in range(4) if j not in pivots]
    ranges=[DEN if j==3 else range(-BOUND,BOUND+1) for j in free]
    allowed=set(universe())
    out=[]
    for vals in product(*ranges):
        work.charge("candidate_visits")
        v=[Fraction(0)]*4
        for j,c in zip(free,vals):
            v[j]=Fraction(c)
        for row,j in zip(mat,pivots):
            work.charge("algebra_ops",2*len(free)+1)
            v[j]=row[-1]-sum(row[k]*v[k] for k in free)
        if all(c.denominator==1 for c in v):
            m=tuple(map(int,v))
            if m in allowed:
                out.append(m)
    return tuple(sorted(out))

def eval_poly(p,x):
    result=0
    for v in reversed(p):
        result=result*x+v
    return result

def witness(a,b,used,work):
    # A nonzero polynomial of degree <=3 has <=3 distinct roots.
    # Construct a distinguishing input rather than selecting a catalog ID.
    p=difference(a,b)
    if not any(p):
        raise ValueError("equivalent operators")
    tested=[]
    for x in range(MAX_X+1):
        if x in used:
            continue
        work.charge("algebra_ops",len(p)*2)
        tested.append(x)
        if eval_poly(p,x):
            return x,dict(pair=[list(a),list(b)],difference=list(p),tested=tested)
        if len(tested)>3:
            raise RuntimeError("nonzero degree-three polynomial had four roots")
    return None,None

def choose(ms,used,method,work):
    if method=="relation_witness":
        # Generate one witness for every non-equivalent surviving pair and
        # rank the union by worst-case residual model count.
        proofs={}
        for a,b in combinations(ms,2):
            work.charge("candidate_visits")
            x,proof=witness(a,b,used,work)
            if x is not None:
                proofs.setdefault(x,proof)
        xs=sorted(proofs)
    else:
        xs=[x for x in range(MAX_X+1) if x not in used]
        proofs={}
    scores=[]
    for x in xs:
        bins={}
        for m in ms:
            work.charge("row_checks",4)
            y=predict(m,x)
            bins[y]=bins.get(y,0)+1
        if len(bins)>1:
            scores.append((max(bins.values()),x))
    if not scores:
        return None,None
    x=min(scores)[1]
    return x,proofs.get(x)

def run(initial,execute,method,budget=BUDGET,cap=CAP):
    if method not in ARMS or type(budget) is not int or not 0<=budget<=20 or type(cap) is not int or not 1<=cap<=CAP:
        raise ValueError("invalid policy or budget")
    rows=list(checked(initial))
    if tuple(x for x,_ in rows)!=INITIAL:
        raise ValueError("initial evidence contract")
    work=Work(cap)
    trace=[]
    language=[]
    ms=()
    status="UNRESOLVED_BUDGET"
    complete=False
    try:
        # Test the original language, but do not assume it is exhaustive.
        polynomial=tuple(m for m in universe() if m[3]==0 and matches(m,rows,work))
        language.append(dict(operator="polynomial",status="CONSISTENT" if polynomial else "REFUTED",
                             count=len(polynomial)))
        ms=candidates(rows,method,work)
        complete=True
        language.append(dict(operator="linear_in_output_relation",status="EXPANDED",
                             trigger="REFUTATION" if not polynomial else "OPEN_WORLD_CHECK",
                             count=len(ms)))
        for _ in range(budget):
            if len(ms)<=1:
                break
            x,proof=choose(ms,{x for x,_ in rows},method,work)
            if x is None:
                break
            y=Fraction(execute(x))
            # Charge the actual measurement before any subsequent solver work.
            rows=list(checked(rows+[(x,y)]))
            trace.append(dict(x=x,y=str(y),before=len(ms),after=None,witness=proof))
            complete=False
            ms=candidates(rows,method,work)
            complete=True
            trace[-1]["after"]=len(ms)
        status="UNIQUE_BOUNDED" if len(ms)==1 else "NO_MODEL" if not ms else "AMBIGUOUS"
    except Exhausted:
        status="UNRESOLVED_COMPUTATION"
    body=dict(method=method,status=status,complete=complete,budget=budget,cap=cap,
              language=language,trace=trace,spent=len(trace),
              survivors=[list(m) for m in ms] if complete else None,
              model=list(ms[0]) if status=="UNIQUE_BOUNDED" else None,
              work=vars(work),domain="nonnegative_integer_0_to_37")
    return dict(body,sha256=digest(body))

def independent_universe():
    # Separate canonicalization via rational values at four distinct points.
    # With positive denominators, equality at four points implies identity.
    by_signature={}
    for d in DEN:
        for a,b,c in product(range(-BOUND,BOUND+1),repeat=3):
            m=(a,b,c,d)
            sig=tuple(Fraction(a+b*x+c*x*x,1+d*x) for x in (0,1,2,3))
            by_signature.setdefault(sig,m)
    return tuple(sorted(by_signature.values()))

def audit(report,initial,evaluation):
    body={k:v for k,v in report.items() if k!="sha256"}
    if digest(body)!=report["sha256"]:
        raise ValueError("report hash mismatch")
    rows=list(checked(initial))
    def consistent(m):
        a,b,c,d=m
        return all(y*(1+d*x)==a+b*x+c*x*x for x,y in rows)
    ms=tuple(m for m in independent_universe() if consistent(m))
    poly_count=sum(m[3]==0 for m in ms)
    expected_language=[dict(operator="polynomial",status="CONSISTENT" if poly_count else "REFUTED",count=poly_count),
                       dict(operator="linear_in_output_relation",status="EXPANDED",
                            trigger="REFUTATION" if not poly_count else "OPEN_WORLD_CHECK",count=len(ms))]
    if report["language"]!=expected_language[:len(report["language"])] or (report["complete"] and report["language"]!=expected_language):
        raise ValueError("language expansion evidence mismatch")
    if report["spent"]!=len(report["trace"]) or report["spent"]>report["budget"]:
        raise ValueError("intervention accounting")
    for e in report["trace"]:
        x=e["x"]
        if e["before"]!=len(ms):
            raise ValueError("archive count")
        p=e["witness"]
        if report["method"]=="relation_witness":
            if p is None:
                raise ValueError("missing algebraic witness")
            a,b=(tuple(m) for m in p["pair"])
            if a not in ms or b not in ms or a==b:
                raise ValueError("invalid witness pair")
            # Verify coefficient identity by evaluating at four points.
            def cross_at(t):
                return ((a[0]+a[1]*t+a[2]*t*t)*(1+b[3]*t)-
                        (b[0]+b[1]*t+b[2]*t*t)*(1+a[3]*t))
            if len(p["difference"])!=4 or any(sum(v*t**i for i,v in enumerate(p["difference"]))!=cross_at(t) for t in range(4)):
                raise ValueError("incorrect cross-product certificate")
            tested=p["tested"]
            if not tested or tested[-1]!=x or len(tested)>4 or len(set(tested))!=len(tested) or any(
                type(t) is not int or not 0<=t<=MAX_X or t in dict(rows) for t in tested) or any(cross_at(t) for t in tested[:-1]) or not cross_at(x):
                raise ValueError("invalid discriminating experiment")
        elif p is not None:
            raise ValueError("unexpected certificate")
        rows=list(checked(rows+[(x,Fraction(e["y"]))]))
        ms=tuple(m for m in ms if consistent(m))
        if e["after"] is not None and e["after"]!=len(ms):
            raise ValueError("archive replay")
    if report["status"] not in ("UNIQUE_BOUNDED","NO_MODEL","AMBIGUOUS","UNRESOLVED_COMPUTATION") or not 0<=report["work"]["units"]<=report["cap"]:
        raise ValueError("invalid result status or work")
    if report["status"]=="AMBIGUOUS" and (not report["complete"] or len(ms)<2):
        raise ValueError("invalid ambiguity claim")
    if report["complete"] and report["survivors"]!=[list(m) for m in ms]:
        raise ValueError("surviving operators mismatch")
    if not report["complete"] and report["survivors"] is not None:
        raise ValueError("incomplete archive advertised")
    if report["status"]=="UNIQUE_BOUNDED":
        if not report["complete"] or len(ms)!=1 or report["model"]!=list(ms[0]):
            raise ValueError("invalid unique model")
    elif report["model"] is not None or (report["status"]=="NO_MODEL" and (ms or not report["complete"])):
        raise ValueError("invalid abstention")
    evaluation=tuple((x,Fraction(y)) for x,y in evaluation)
    if tuple(x for x,_ in evaluation)!=HOLDOUT:
        raise ValueError("reserved evaluation contract")
    if report["status"]!="UNIQUE_BOUNDED":
        return "ABSTAIN"
    a,b,c,d=ms[0]
    return "EVALUATION_MATCH" if all(y*(1+d*x)==a+b*x+c*x*x for x,y in evaluation) else "EVALUATION_MISMATCH"
