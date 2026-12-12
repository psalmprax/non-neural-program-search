"""Public intervention-discovery development experiment 006."""
import json
import statistics
import time
from .axiom_graph_discovery import ARMS,HOLDOUT,QUERIES,BUDGET,discover,audit,simulate,cost,digest

PROTOCOL="ODE-X-GRAPH-DEVELOPMENT-006"
CASES=(
    ("chain",(0,12,10)),
    ("reverse-chain",(12,10,0)),
    ("fork",(0,12,12)),
    ("xor",(0,15,6)),
    ("and-gate",(0,0,8)),
    ("or-gate",(15,0,14)),
    ("inverted",(15,3,5)),
    ("independent",(0,15,0)),
    ("holdout-shift",(0,12,10)),
    ("feedback-outside",None),
)

def oracle(name,model):
    if model is not None:
        return lambda q:simulate(model,q)
    if name!="feedback-outside":
        raise ValueError("unknown fixture")
    # Bidirectional feedback with a selected fixed point. Not a member of
    # the declared acyclic class; intervention settings are always honored.
    def execute(q):
        forced=dict(q)
        x=forced.get(0,forced.get(1,0))
        y=forced.get(1,forced.get(0,0))
        return x,y,forced.get(2,0)
    return execute

def session(arm,name,model,budget=BUDGET):
    execute=oracle(name,model)
    passive=execute(())
    # Planner receives a callback that refuses reserved queries, not the
    # model or its held-out responses. Simulator is public development code.
    calls=[]
    def train_execute(q):
        if q not in QUERIES:
            raise ValueError("reserved experiment")
        calls.append(q)
        return execute(q)
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    report=discover(passive,train_execute,arm,budget)
    discovery_cpu=time.process_time_ns()-cpu
    if tuple(calls)!=tuple(tuple(tuple(p) for p in t["event"]["query"]) for t in report["trace"]):
        raise ValueError("unaccounted experiment")
    # Holdout evidence is obtained only after the discovery result is frozen.
    evaluation=[]
    for i,q in enumerate(HOLDOUT):
        w=list(execute(q))
        if name=="holdout-shift" and i==0:
            j=next(j for j in range(3) if j not in dict(q))
            w[j]^=1
        evaluation.append((q,tuple(w)))
    outcome=audit(report,passive,evaluation)
    correct_model=(report["model"]==list(model)) if model is not None and report["model"] is not None else None
    return dict(report,case=name,passive=list(passive),evaluation=evaluation,
                verification=outcome,correct_model=correct_model,
                discovery_cpu_ns=discovery_cpu,total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,
                evidence_sha256=digest([passive,report["trace"],evaluation]),
                evaluation_cost_units=sum(cost(q) for q in HOLDOUT))

def benchmark(rounds=3,budget=BUDGET):
    if type(rounds) is not int or not 1<=rounds<=6:
        raise ValueError("invalid rounds")
    records=[]
    for i in range(rounds):
        order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
        for arm in order:
            for name,m in CASES:
                records.append(dict(session(arm,name,m,budget),round=i))
    summary={}
    for arm in ARMS:
        rr=[r for r in records if r["arm"]==arm]
        summary[arm]=dict(
            matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rr),
            mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rr),
            abstentions=sum(r["verification"]=="ABSTAIN" for r in rr),
            unique=sum(r["status"]=="UNIQUE_BOUNDED" for r in rr),
            no_model=sum(r["status"]=="NO_MODEL" for r in rr),
            wrong_unique_in_class=sum(r["correct_model"] is False for r in rr),
            graph_unique=sum(r["graph_count"]==1 for r in rr),
            median_spent=statistics.median(r["spent"] for r in rr),
            total_spent=sum(r["spent"] for r in rr),
            median_plan_work=statistics.median(r["plan_work"] for r in rr),
            median_total_cpu_ns=statistics.median(r["total_cpu_ns"] for r in rr),
            median_discovery_cpu_ns=statistics.median(r["discovery_cpu_ns"] for r in rr),
            outcomes={name:dict(status=next(r["status"] for r in rr if r["case"]==name),
                               verification=next(r["verification"] for r in rr if r["case"]==name),
                               spent=next(r["spent"] for r in rr if r["case"]==name))
                      for name,_ in CASES})
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,budget=budget,
                catalog_sha256=digest([QUERIES,HOLDOUT]),fixture_sha256=digest(CASES),
                summary=summary,records=records,
                limitations=["public deterministic binary three-channel acyclic grammar",
                             "all interventions and full channel measurements assumed available",
                             "synthetic cost units not measured experimental expense",
                             "uniform prior in entropy control, no calibrated noise model",
                             "exact policy minimizes worst-case catalog resolution cost, not expected cost",
                             "audit repeats model enumeration; no independent external referee",
                             "no hidden variables, stochastic mechanisms, continuous data, or graph size scaling",
                             "finite agreement does not imply scientific truth"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
