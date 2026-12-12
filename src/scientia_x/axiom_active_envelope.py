"""Exact active acquisition under representation uncertainty, development 011.

4x4 binary matrices, rank <=3 envelope, disjoint source/query/reserved cells.
No promotion or rank-ceiling certification beyond declared assumptions.
"""
from fractions import Fraction
from itertools import product, permutations
from .axiom_partial_structure import digest

ARMS=("none","fixed","entropy","rank","target","exact","expected")
CAP=100000
N=16

def rank(m):
    rows=[(m>>(4*i))&15 for i in range(4)]
    r=0
    for j in range(4):
        p=next((k for k in range(r,4) if rows[k]&(1<<j)),None)
        if p is None:
            continue
        rows[p],rows[r]=rows[r],rows[p]
        for k in range(r+1,4):
            if rows[k]&(1<<j):
                rows[k]^=rows[r]
        r+=1
    return r

def checked(source,queries,targets):
    src=tuple(tuple(p) for p in source)
    qs=tuple(queries)
    ts=tuple(targets)
    if any(len(p)!=2 or type(p[0]) is not int or type(p[1]) is not int or not 0<=p[0]<N or p[1] not in (0,1) for p in src):
        raise ValueError("invalid source")
    ids=[i for i,_ in src]+list(qs)+list(ts)
    if any(type(i) is not int for i in ids) or sorted(ids)!=list(range(N)) or len(src)<6 or not 1<=len(qs)<=7 or not ts:
        raise ValueError("disjoint complete partition required")
    return src,qs,ts

def candidates(source):
    known=sum(v<<i for i,v in source)
    missing=[i for i in range(N) if i not in dict(source)]
    out=[]
    for bits in product((0,1),repeat=len(missing)):
        m=known|sum(v<<i for i,v in zip(missing,bits))
        r=rank(m)
        if r<=3:
            out.append((m,r))
    return tuple(sorted(out))

def predictions(ms,targets):
    if not ms:
        return [None]*len(targets)
    return [next(iter(v)) if len(v)==1 else None
            for i in targets for v in ({m>>i&1 for m,_ in ms},)]

def classes(ms):
    return sorted({r for _,r in ms})

class Exhausted(Exception):
    pass

class Planner:
    def __init__(self,targets,cap):
        self.targets=targets
        self.cap=cap
        self.work=0
        self.memo={}
    def charge(self):
        if self.work>=self.cap:
            raise Exhausted
        self.work+=1
    def split(self,ms,q):
        self.charge()
        return tuple(tuple((m,r) for m,r in ms if m>>q&1==v) for v in (0,1))
    def score(self,ms):
        # Lexicographic objective: guaranteed reserved coverage, then
        # fewer surviving exact rank classes. Empty branches impossible.
        return (sum(v is not None for v in predictions(ms,self.targets)),-len(classes(ms)))
    def exact(self,ms,qs,budget):
        key=(ms,qs,budget)
        if key in self.memo:
            return self.memo[key]
        self.charge()
        best=(self.score(ms),None)
        if budget and best[0][0]<len(self.targets):
            for q in qs:
                parts=self.split(ms,q)
                if not all(parts):
                    continue
                value=min(self.exact(p,tuple(k for k in qs if k!=q),budget-1)[0] for p in parts)
                if value>best[0]:
                    best=(value,q)
        self.memo[key]=best
        return best
    def expected(self,ms,qs,budget):
        # Uniform weighting of distinct full completions is a declared
        # decision prior, not empirical calibration or rank probabilities.
        key=("expected",ms,qs,budget)
        if key in self.memo:
            return self.memo[key]
        self.charge()
        coverage,negative_classes=self.score(ms)
        best=((Fraction(coverage),Fraction(negative_classes),Fraction(0)),None)
        if budget and coverage<len(self.targets):
            for q in qs:
                parts=self.split(ms,q)
                if not all(parts):
                    continue
                values=[self.expected(p,tuple(k for k in qs if k!=q),budget-1)[0] for p in parts]
                score=tuple(sum(Fraction(len(p),len(ms))*v[i] for p,v in zip(parts,values))
                            for i in range(3))
                score=(score[0],score[1],score[2]-1)
                if score>best[0]:
                    best=(score,q)
        self.memo[key]=best
        return best
    def choose(self,ms,qs,arm,budget):
        if arm=="none" or not budget:
            return None
        if arm=="exact":
            return self.exact(ms,qs,budget)[1]
        if arm=="expected":
            return self.expected(ms,qs,budget)[1]
        scores=[]
        for q in qs:
            parts=self.split(ms,q)
            if not all(parts):
                continue
            if arm=="fixed":
                return q
            if arm=="entropy":
                # Binary entropy is monotone in the smaller branch size.
                value=(min(map(len,parts)),)
            elif arm=="rank":
                value=(-max(len(classes(p)) for p in parts),min(map(len,parts)))
            else:
                value=(*min(self.score(p) for p in parts),min(map(len,parts)))
            scores.append((value,-q))
        return -max(scores)[1] if scores else None

def discover(source,queries,targets,execute,arm,budget=3,cap=CAP):
    source,queries,targets=checked(source,queries,targets)
    if arm not in ARMS or type(budget) is not int or not 0<=budget<=len(queries) or type(cap) is not int or not 1<=cap<=CAP:
        raise ValueError("invalid policy or budget")
    ms=candidates(source)
    initial_classes=classes(ms)
    initial_prediction=predictions(ms,targets)
    planner=Planner(targets,cap)
    trace=[]
    status="COMPLETE_BOUNDED"
    try:
        for _ in range(budget):
            if not ms or all(v is not None for v in predictions(ms,targets)):
                break
            qs=tuple(q for q in queries if q not in {e["query"] for e in trace})
            q=planner.choose(ms,qs,arm,budget-len(trace))
            if q is None:
                break
            v=execute(q)
            if type(v) is not int or v not in (0,1):
                raise ValueError("invalid measurement")
            before=len(ms)
            ms=tuple((m,r) for m,r in ms if m>>q&1==v)
            trace.append(dict(query=q,value=v,before=before,after=len(ms),classes=classes(ms)))
        if not ms:
            status="NO_MODEL"
    except Exhausted:
        status="UNRESOLVED_PLANNER"
    body=dict(arm=arm,budget=budget,cap=cap,work=planner.work,status=status,
              source_sha256=digest([source,queries,targets]),scope="GF2_rank_at_most_3",
              initial_classes=initial_classes,initial_prediction=initial_prediction,
              trace=trace,spent=len(trace),classes=classes(ms),
              survivors=len(ms),prediction=predictions(ms,targets) if status=="COMPLETE_BOUNDED" else None)
    return dict(body,sha256=digest(body))

def independent_rank(m):
    # Rank by the size of the span of the four rows, without elimination.
    span={0}
    for i in range(4):
        v=m>>(4*i)&15
        span|={x^v for x in span}
    return len(span).bit_length()-1

def independent_candidates(source):
    known=dict(source)
    return tuple((m,r) for m in range(1<<N)
                 if all(m>>i&1==v for i,v in known.items())
                 for r in (independent_rank(m),) if r<=3)

def audit(source,queries,targets,report,evaluation):
    source,queries,targets=checked(source,queries,targets)
    if report["source_sha256"]!=digest([source,queries,targets]) or report["sha256"]!=digest({k:v for k,v in report.items() if k!="sha256"}):
        raise ValueError("binding mismatch")
    if report["arm"] not in ARMS or report["scope"]!="GF2_rank_at_most_3" or type(report["budget"]) is not int or not 0<=report["budget"]<=len(queries) or type(report["cap"]) is not int or not 1<=report["cap"]<=CAP or type(report["work"]) is not int or not 0<=report["work"]<=report["cap"]:
        raise ValueError("invalid contract")
    ms=independent_candidates(source)
    def consensus():
        return [int(all(m>>i&1 for m,_ in ms)) if ms and len({m>>i&1 for m,_ in ms})==1 else None for i in targets]
    if report["initial_classes"]!=classes(ms) or report["initial_prediction"]!=consensus():
        raise ValueError("initial evidence mismatch")
    used=set()
    for e in report["trace"]:
        q,v=e["query"],e["value"]
        if q not in queries or q in used or type(v) is not int or v not in (0,1) or e["before"]!=len(ms):
            raise ValueError("invalid experiment")
        used.add(q)
        ms=tuple((m,r) for m,r in ms if m>>q&1==v)
        if e["after"]!=len(ms) or e["classes"]!=classes(ms):
            raise ValueError("archive replay")
    if report["spent"]!=len(used) or len(used)>report["budget"] or report["survivors"]!=len(ms) or report["classes"]!=classes(ms):
        raise ValueError("accounting mismatch")
    status=report["status"]
    if status=="COMPLETE_BOUNDED":
        if not ms or report["prediction"]!=consensus():
            raise ValueError("unsupported prediction")
    elif status not in ("NO_MODEL","UNRESOLVED_PLANNER") or report["prediction"] is not None or (status=="NO_MODEL" and ms):
        raise ValueError("invalid abstention")
    if tuple(i for i,_ in evaluation)!=targets or any(type(v) is not int or v not in (0,1) for _,v in evaluation):
        raise ValueError("reserved evidence contract")
    counts=dict(matches=0,mismatches=0,abstentions=0)
    pred=report["prediction"] or [None]*len(targets)
    for p,(_,v) in zip(pred,evaluation):
        counts["abstentions" if p is None else "matches" if p==v else "mismatches"]+=1
    return counts
