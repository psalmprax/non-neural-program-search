"""Public ODE-X experiment: independent bounded audit and frozen-suffix replay."""
import hashlib
import itertools
import json
import statistics
import time
from .axiom_obstruction import discover, METHODS, BOUND, MAX_ORDER

PROTOCOL="ODE-X-DEVELOPMENT-001"

def fixtures():
    def generate(seed, c, n=20):
        data=list(seed)
        while len(data)<n:
            data.append(c[0]+sum(c[i]*data[-i] for i in range(1,len(c))))
        return tuple(data)
    for name,seed,c in (
        ("affine-growth",(1,),(1,2)),
        ("alternation",(3,),(1,-1)),
        ("fibonacci",(0,1),(0,1,1)),
        ("affine-order2",(2,3),(1,1,-1)),
        ("order3",(1,2,4),(1,1,0,1)),
        ("mixed-sign",(2,1,3),(-1,1,-1,1)),
    ):
        data=generate(seed,c)
        yield name,data[:14],data[14:]
    yield "constant",(1,)*14,(1,)*6
    yield "insufficient",(0,1),(1,2)
    yield "outside-grammar",tuple(i**4 for i in range(14)),tuple(i**4 for i in range(14,20))
    data=generate((0,1),(0,1,1))
    yield "future-regime-change",data[:14],tuple(v+1 for v in data[14:])

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),
                                     allow_nan=False).encode()).hexdigest()

def seal(trace, training):
    previous=digest(dict(protocol=PROTOCOL,training=training))
    result=[]
    for event in trace:
        h=digest(dict(previous=previous,event=event))
        result.append(dict(previous=previous,event=event,sha256=h))
        previous=h
    return result,previous

def audit_trace(trace, training, head):
    expected=digest(dict(protocol=PROTOCOL,training=training))
    seen={}
    last_order=0
    for entry in trace:
        event=entry["event"]
        if entry["previous"]!=expected or entry["sha256"]!=digest(dict(previous=expected,event=event)):
            raise ValueError("trace digest mismatch")
        k,t,c=event["order"],event["index"],event["candidate"]
        if not (last_order<=k<=MAX_ORDER and k>=1 and k<=t<len(training)
                and len(c)==k+1 and all(type(v) is int and abs(v)<=BOUND for v in c)):
            raise ValueError("invalid witness")
        last_order=k
        active=seen.setdefault(k,set())
        if t in active or event["active_count"]!=len(active)+1:
            raise ValueError("duplicate or miscounted witness")
        # Independent check: proposed candidate satisfied earlier constraints,
        # but not the newly acquired observation.
        def prediction(i):
            return c[0]+sum(c[j]*training[i-j] for j in range(1,k+1))
        if (any(prediction(i)!=training[i] for i in active)
                or prediction(t)!=event["predicted"]
                or event["observed"]!=training[t]
                or prediction(t)==training[t]):
            raise ValueError("invalid counterexample")
        active.add(t)
        expected=entry["sha256"]
    if expected!=head:
        raise ValueError("trace head mismatch")

def independent_oracle(training):
    # No calls to the solver, reduction, feasibility or mismatch functions.
    if len(training)<3:
        return "INSUFFICIENT",None,None
    for k in range(1,min(MAX_ORDER,len(training)-1)+1):
        matches=[]
        for c in itertools.product(range(-BOUND,BOUND+1),repeat=k+1):
            if all(training[t]==c[0]+sum(c[j]*training[t-j] for j in range(1,k+1))
                   for t in range(k,len(training))):
                matches.append(c)
                if len(matches)==2:
                    return "MULTIPLE",k,None
        if matches:
            return "CONSISTENT",k,list(matches[0])
    return "NO_CANDIDATE",min(MAX_ORDER,len(training)-1),None

def audit_result(report, training, evaluation):
    if report["status"]=="UNRESOLVED_BUDGET":
        if report["candidate"] is not None or report["complete"]:
            raise ValueError("budget-exhausted candidate promoted")
        return "ABSTAIN"
    if report["complete"] != (report["status"]!="INSUFFICIENT"):
        raise ValueError("inconsistent search completion claim")
    expected=independent_oracle(training)
    if (report["status"],report["order"],report["candidate"])!=expected:
        raise ValueError("independent bounded audit disagreement")
    if report["status"]!="CONSISTENT":
        return "ABSTAIN"
    # Free-running forecast: future observed values are never used as inputs.
    c=report["candidate"]
    history=list(training)
    for observed in evaluation:
        predicted=c[0]+sum(c[j]*history[-j] for j in range(1,len(c)))
        history.append(predicted)
        if observed!=predicted:
            return "EVALUATION_MISMATCH"
    return "EVALUATION_MATCH"

def benchmark(rounds=3,budget=100000):
    if type(rounds) is not int or not 1<=rounds<=12:
        raise ValueError("invalid rounds")
    tasks=tuple(fixtures())
    records=[]
    for i in range(rounds):
        order=METHODS[i%len(METHODS):]+METHODS[:i%len(METHODS)]
        for method in order:
            for name,train,test in tasks:
                start,cpu=time.perf_counter_ns(),time.process_time_ns()
                report=discover(train,method,budget)
                fit_ns=time.perf_counter_ns()-start
                verify_start=time.perf_counter_ns()
                trace,head=seal(report.pop("obstructions"),train)
                audit_trace(trace,train,head)
                outcome=audit_result(report,train,test)
                verify_ns=time.perf_counter_ns()-verify_start
                records.append(dict(report,task=name,round=i,verification=outcome,
                                    evidence_sha256=digest([train,test]),
                                    trace=trace,trace_head=head,
                                    discovery_ns=fit_ns,verification_ns=verify_ns,
                                    total_wall_ns=time.perf_counter_ns()-start,
                                    total_cpu_ns=time.process_time_ns()-cpu))
    summary={}
    for method in METHODS:
        subset=[r for r in records if r["method"]==method]
        summary[method]=dict(
            matches=sum(r["verification"]=="EVALUATION_MATCH" for r in subset),
            mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in subset),
            abstentions=sum(r["verification"]=="ABSTAIN" for r in subset),
            median_round_work=statistics.median(sum(r["work"]["units"] for r in subset if r["round"]==i)
                                                for i in range(rounds)),
            median_round_cpu_ns=statistics.median(sum(r["total_cpu_ns"] for r in subset if r["round"]==i)
                                                  for i in range(rounds)))
    return dict(protocol=PROTOCOL,blind=False,budget_per_task=budget,rounds=rounds,
                fixture_sha256=digest(tasks),summary=summary,records=records,
                limits=["public single-domain sequences","bounded affine lag grammar",
                        "work units are algorithmic counters, not equal-cost CPU operations",
                        "trace hash chain has no external trust anchor",
                        "no cross-task inheritance or autonomous grammar invention",
                        "finite suffix agreement is not a theorem or scientific promotion"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
