"""Development 012: costed kernel evidence without an assumed rank ceiling.

All 4x4 binary matrices are initially admissible. Global probes are trusted
simulated measurements, not independently authenticated scientific evidence.
"""
from fractions import Fraction
from itertools import product
from .axiom_active_envelope import checked,rank,independent_rank
from .axiom_partial_structure import digest

ARMS=("entry_only","fixed","entropy","structural","expected")
CAP=100000
PROBE_COST=4

def response(m,q):
    kind,v=q
    if kind=="entry":
        return m>>v&1
    return int(all(((m>>(4*i)&15)&v).bit_count()%2==0 for i in range(4)))

def cost(q):
    return 1 if q[0]=="entry" else PROBE_COST

def universe(source):
    base=sum(v<<i for i,v in source)
    missing=[i for i in range(16) if i not in dict(source)]
    return tuple(sorted(base|sum(v<<i for v,i in zip(bits,missing))
                        for bits in product((0,1),repeat=len(missing))))

def consensus(ms,targets):
    return [next(iter(v)) if len(v)==1 else None
            for i in targets for v in ({m>>i&1 for m in ms},)]

def catalog(source,entries,targets):
    ms=universe(source)
    # No singleton probe, at least two reserved terms, and no outcome of
    # a single probe can force a reserved bit under initial evidence.
    probes=[]
    for v in range(1,16):
        if v.bit_count()<2 or sum(v>>(i%4)&1 for i in targets)<2:
            continue
        q=("kernel",v)
        parts=tuple(tuple(m for m in ms if response(m,q)==r) for r in (0,1))
        if all(parts) and all(all(x is None for x in consensus(p,targets)) for p in parts):
            probes.append(q)
    return tuple(("entry",i) for i in entries)+tuple(probes)

def span(vectors):
    s={0}
    for v in vectors:
        s|={x^v for x in s}
    return tuple(sorted(s))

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
        return tuple(tuple(m for m in ms if response(m,q)==r) for r in (0,1))
    def coverage(self,ms):
        return sum(x is not None for x in consensus(ms,self.targets))
    def expected(self,ms,qs,budget):
        key=(ms,qs,budget)
        if key in self.memo:
            return self.memo[key]
        self.charge()
        coverage=self.coverage(ms)
        best=((Fraction(coverage),Fraction(0)),None)
        if budget and coverage<len(self.targets):
            for q in qs:
                c=cost(q)
                if c>budget:
                    continue
                ps=self.split(ms,q)
                if not all(ps):
                    continue
                children=[self.expected(p,tuple(k for k in qs if k!=q),budget-c)[0] for p in ps]
                score=tuple(sum(Fraction(len(p),len(ms))*v[i] for p,v in zip(ps,children)) for i in (0,1))
                score=(score[0],score[1]-c)
                if score>best[0]:
                    best=(score,q)
        self.memo[key]=best
        return best
    def choose(self,ms,qs,budget,arm,known_kernel):
        if arm=="expected":
            return self.expected(ms,qs,budget)[1]
        best=None
        action=None
        for q in qs:
            c=cost(q)
            if c>budget or arm=="entry_only" and q[0]!="entry":
                continue
            ps=self.split(ms,q)
            if not all(ps):
                continue
            if arm in ("entry_only","fixed"):
                return q
            balance=Fraction(min(map(len,ps)),c)
            # Structural heuristic prioritizes expected independent kernel
            # witnesses per cost, then expected immediate coverage, balance.
            coverage=sum(Fraction(len(p),len(ms))*self.coverage(p) for p in ps)
            gain=Fraction(len(ps[1]),len(ms)*c) if q[0]=="kernel" and q[1] not in known_kernel else Fraction(0)
            score=(gain,coverage/c,balance) if arm=="structural" else (balance,)
            if best is None or score>best:
                best,action=score,q
        return action

def discover(source,entries,targets,execute,arm,budget,cap=CAP):
    source,entries,targets=checked(source,entries,targets)
    if arm not in ARMS or type(budget) is not int or not 0<=budget<=20 or type(cap) is not int or not 1<=cap<=CAP:
        raise ValueError("invalid experiment contract")
    qs=catalog(source,entries,targets)
    ms=universe(source)
    initial=len(ms)
    positive=[]
    trace=[]
    spent=0
    planner=Planner(targets,cap)
    status="COMPLETE_BOUNDED"
    try:
        while ms and spent<budget and planner.coverage(ms)<len(targets):
            available=tuple(q for q in qs if q not in {tuple(e["query"]) for e in trace})
            q=planner.choose(ms,available,budget-spent,arm,span(positive))
            if q is None:
                break
            v=execute(q)
            if type(v) is not int or v not in (0,1):
                raise ValueError("invalid measurement")
            before=len(ms)
            ms=tuple(m for m in ms if response(m,q)==v)
            if q[0]=="kernel" and v:
                positive.append(q[1])
            spent+=cost(q)
            trace.append(dict(query=list(q),value=v,cost=cost(q),before=before,after=len(ms)))
        if not ms:
            status="NO_MODEL"
    except Exhausted:
        status="UNRESOLVED_PLANNER"
    certificate=span(positive)
    body=dict(arm=arm,budget=budget,cap=cap,work=planner.work,status=status,
        scope="all_binary_4x4_trusted_exact_measurements",source_sha256=digest([source,entries,targets]),
        catalog=[list(q) for q in qs],initial=initial,trace=trace,spent=spent,survivors=len(ms),
        kernel_span=list(certificate),certified_upper_rank=4-(len(certificate).bit_length()-1),
        possible_ranks=sorted({rank(m) for m in ms}),
        prediction=consensus(ms,targets) if status=="COMPLETE_BOUNDED" else None)
    return dict(body,sha256=digest(body))

def independent_response(m,q):
    kind,v=q
    if kind=="entry":
        return int(bool(m&(1<<v)))
    return int(not any(sum(int(bool(m&(1<<(4*i+j)))) for j in range(4) if v&(1<<j))%2 for i in range(4)))

def independent_catalog(ms,entries,targets):
    result=[("entry",i) for i in entries]
    for v in range(1,16):
        if sum(bool(v&(1<<j)) for j in range(4))<2 or sum(bool(v&(1<<(i%4))) for i in targets)<2:
            continue
        q=("kernel",v)
        subsets=[[m for m in ms if independent_response(m,q)==r] for r in (0,1)]
        if all(subsets) and all(all(len({m>>i&1 for m in p})==2 for i in targets) for p in subsets):
            result.append(q)
    return result

def audit(source,entries,targets,report,evaluation):
    source,entries,targets=checked(source,entries,targets)
    if report["sha256"]!=digest({k:v for k,v in report.items() if k!="sha256"}) or report["source_sha256"]!=digest([source,entries,targets]):
        raise ValueError("report binding")
    if report["arm"] not in ARMS or report["scope"]!="all_binary_4x4_trusted_exact_measurements" or type(report["budget"]) is not int or not 0<=report["budget"]<=20 or type(report["cap"]) is not int or not 1<=report["cap"]<=CAP or type(report["work"]) is not int or not 0<=report["work"]<=report["cap"]:
        raise ValueError("invalid resource or scope contract")
    ms=[m for m in range(65536) if all(m>>i&1==v for i,v in source)]
    qs=independent_catalog(ms,entries,targets)
    if report["catalog"]!=[list(q) for q in qs] or report["initial"]!=len(ms):
        raise ValueError("catalog or initial archive mismatch")
    used=set()
    positives=[]
    spent=0
    for e in report["trace"]:
        q=tuple(e["query"])
        v=e["value"]
        if q not in qs or q in used or type(v) is not int or v not in (0,1) or e["before"]!=len(ms) or not ms or report["arm"]=="entry_only" and q[0]!="entry":
            raise ValueError("invalid experiment")
        used.add(q)
        c=1 if q[0]=="entry" else 4
        if e["cost"]!=c:
            raise ValueError("cost mismatch")
        spent+=c
        ms=[m for m in ms if independent_response(m,q)==v]
        if e["after"]!=len(ms):
            raise ValueError("archive mismatch")
        if q[0]=="kernel" and v:
            positives.append(q[1])
    # Independent exhaustive combinations of positive vectors.
    ks={0}
    for bits in product((0,1),repeat=len(positives)):
        a=0
        for b,v in zip(bits,positives):
            if b:
                a^=v
        ks.add(a)
    upper=4-(len(ks).bit_length()-1)
    if spent!=report["spent"] or spent>report["budget"] or len(ms)!=report["survivors"] or sorted(ks)!=report["kernel_span"] or upper!=report["certified_upper_rank"] or sorted({independent_rank(m) for m in ms})!=report["possible_ranks"]:
        raise ValueError("structural certificate or accounting mismatch")
    if any(independent_rank(m)>upper for m in ms):
        raise ValueError("rank certificate contradiction")
    pred=[next(iter(s)) if len(s)==1 else None for i in targets for s in ({m>>i&1 for m in ms},)]
    if report["status"]=="COMPLETE_BOUNDED":
        if not ms or pred!=report["prediction"]:
            raise ValueError("unsupported prediction")
    elif report["status"] not in ("NO_MODEL","UNRESOLVED_PLANNER") or report["prediction"] is not None or (report["status"]=="NO_MODEL" and ms):
        raise ValueError("invalid abstention")
    if tuple(i for i,_ in evaluation)!=targets or any(type(v) is not int or v not in (0,1) for _,v in evaluation):
        raise ValueError("reserved contract")
    counts=dict(matches=0,mismatches=0,abstentions=0)
    for p,(_,v) in zip(report["prediction"] or [None]*len(targets),evaluation):
        counts["abstentions" if p is None else "matches" if p==v else "mismatches"]+=1
    return counts


def fault_sensitivity(source,entries,targets,report):
    """Same paid transcript, tolerate at most one incorrect kernel response.

    Entry observations are assumed exact. This is post-acquisition sensitivity,
    not an optimal fault-aware measurement policy.
    """
    source,entries,targets=checked(source,entries,targets)
    if report["sha256"]!=digest({k:v for k,v in report.items() if k!="sha256"}) or report["source_sha256"]!=digest([source,entries,targets]):
        raise ValueError("unbound transcript")
    ms=tuple(m for m in universe(source) if all(
        response(m,tuple(e["query"]))==e["value"] for e in report["trace"] if e["query"][0]=="entry")
        and sum(response(m,tuple(e["query"]))!=e["value"] for e in report["trace"] if e["query"][0]=="kernel")<=1)
    complete=report["status"]!="UNRESOLVED_PLANNER"
    body=dict(scope="at_most_one_kernel_flip_exact_entries",source_report_sha256=report["sha256"],
              survivors=len(ms),status=("UNRESOLVED_PLANNER" if not complete else "COMPLETE_BOUNDED" if ms else "NO_MODEL"),
              upper_rank=max(map(rank,ms)) if ms and complete else None,
              common_kernel=[v for v in range(16) if all(response(m,("kernel",v)) for m in ms)] if ms and complete else None,
              prediction=consensus(ms,targets) if ms and complete else None)
    return dict(body,sha256=digest(body))

def audit_fault_sensitivity(source,entries,targets,report,sensitivity,evaluation):
    # Validate the original transcript and use independent full-space replay.
    audit(source,entries,targets,report,evaluation)
    if sensitivity["sha256"]!=digest({k:v for k,v in sensitivity.items() if k!="sha256"}) or sensitivity["source_report_sha256"]!=report["sha256"] or sensitivity["scope"]!="at_most_one_kernel_flip_exact_entries":
        raise ValueError("fault report binding")
    ms=[]
    for m in range(65536):
        if any(m>>i&1!=v for i,v in source):
            continue
        bad=[e for e in report["trace"] if independent_response(m,tuple(e["query"]))!=e["value"]]
        if len(bad)<=1 and all(e["query"][0]=="kernel" for e in bad):
            ms.append(m)
    complete=report["status"]!="UNRESOLVED_PLANNER"
    expected_status="UNRESOLVED_PLANNER" if not complete else "COMPLETE_BOUNDED" if ms else "NO_MODEL"
    pred=[next(iter(s)) if len(s)==1 else None for i in targets for s in ({m>>i&1 for m in ms},)] if ms and complete else None
    upper=max(map(independent_rank,ms)) if ms and complete else None
    kernel=[v for v in range(16) if all(independent_response(m,("kernel",v)) for m in ms)] if ms and complete else None
    if (sensitivity["survivors"],sensitivity["status"],sensitivity["prediction"],sensitivity["upper_rank"],sensitivity["common_kernel"])!=(len(ms),expected_status,pred,upper,kernel):
        raise ValueError("fault sensitivity disagreement")
    counts=dict(matches=0,mismatches=0,abstentions=0)
    for p,(_,v) in zip(pred or [None]*len(targets),evaluation):
        counts["abstentions" if p is None else "matches" if p==v else "mismatches"]+=1
    return counts
