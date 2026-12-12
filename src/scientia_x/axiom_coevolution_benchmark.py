"""Public ODE-X coevolution experiment 007."""
from fractions import Fraction
import json
import statistics
import time
from .axiom_coevolution import (ARMS,BUDGET,INITIAL,HOLDOUT,MAX_X,run,audit,
                                universe,independent_universe,digest)

PROTOCOL="ODE-X-COEVOLUTION-DEVELOPMENT-007"
CASES=(
    ("quadratic",(1,-2,2,0)),
    ("linear",(-1,2,0,0)),
    ("zero",(0,0,0,0)),
    ("rational-refutation",(1,0,1,2)),
    ("rational-alias",(0,2,2,1)),
    ("rational-nonlinear",(2,-1,2,1)),
    ("rational-negative",(-2,1,-1,2)),
    ("rational-constant-numerator",(1,0,0,1)),
    ("outside-cubic",None),
    ("regime-change",(2,-1,2,1)),
)

def oracle(name,m):
    if m is None:
        return lambda x:Fraction(x**3)
    a,b,c,d=m
    return lambda x:Fraction(a+b*x+c*x*x,1+d*x)

def session(arm,name,m,budget=BUDGET):
    f=oracle(name,m)
    initial=tuple((x,f(x)) for x in INITIAL)
    calls=[]
    def execute(x):
        if type(x) is not int or not 0<=x<=MAX_X or x in INITIAL or x in calls:
            raise ValueError("invalid experiment")
        calls.append(x)
        return f(x)
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    report=run(initial,execute,arm,budget)
    discovery_cpu=time.process_time_ns()-cpu
    if calls!=[e["x"] for e in report["trace"]]:
        raise ValueError("unaccounted experiment")
    # Reserved evidence is obtained only after the discovery result is frozen.
    evaluation=tuple((x,f(x)+(1 if name=="regime-change" and x==HOLDOUT[0] else 0))
                     for x in HOLDOUT)
    outcome=audit(report,initial,evaluation)
    correct=None
    if report["model"] is not None and m is not None:
        a,b,c,d=report["model"]
        correct=all(Fraction(a+b*x+c*x*x,1+d*x)==f(x) for x in range(4))
    return dict(report,case=name,verification=outcome,correct_operator=correct,
                initial=[[x,str(y)] for x,y in initial],evaluation=[[x,str(y)] for x,y in evaluation],
                discovery_cpu_ns=discovery_cpu,total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,
                evaluation_cost_units=len(HOLDOUT))

def benchmark(rounds=3,budget=BUDGET):
    if type(rounds) is not int or not 1<=rounds<=9:
        raise ValueError("invalid rounds")
    # One shared, input-independent grammar compilation, not a timed
    # advantage from one arm warming another's cache.
    start=time.process_time_ns()
    universe.cache_clear()
    grammar=universe()
    compilation_cpu=time.process_time_ns()-start
    if grammar!=independent_universe():
        raise ValueError("grammar mismatch")
    records=[]
    for i in range(rounds):
        order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
        for arm in order:
            for name,m in CASES:
                records.append(dict(session(arm,name,m,budget),round=i))
    summary={}
    for arm in ARMS:
        rr=[r for r in records if r["method"]==arm]
        summary[arm]=dict(
            matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rr),
            mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rr),
            abstentions=sum(r["verification"]=="ABSTAIN" for r in rr),
            wrong_unique_in_class=sum(r["correct_operator"] is False for r in rr),
            no_model=sum(r["status"]=="NO_MODEL" for r in rr),
            total_spent=sum(r["spent"] for r in rr),
            median_work=statistics.median(r["work"]["units"] for r in rr),
            median_discovery_cpu_ns=statistics.median(r["discovery_cpu_ns"] for r in rr),
            median_total_cpu_ns=statistics.median(r["total_cpu_ns"] for r in rr),
            outcomes={name:dict(status=next(r["status"] for r in rr if r["case"]==name),
                               verification=next(r["verification"] for r in rr if r["case"]==name),
                               spent=next(r["spent"] for r in rr if r["case"]==name))
                      for name,_ in CASES})
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,budget=budget,
                grammar_size=len(grammar),shared_grammar_compilation_cpu_ns=compilation_cpu,
                fixture_sha256=digest(CASES),summary=summary,records=records,
                limitations=["public univariate rational functions with fixed coefficient bounds",
                             "operator envelope and output-linear relation grammar supplied",
                             "nonnegative integer domain only, no poles within it",
                             "generated witness inputs within same finite domain as grid controls",
                             "unit synthetic intervention cost, no physical instrument",
                             "shared grammar compilation reported separately, independent audit included",
                             "no general-purpose CAS or symbolic synthesis competition",
                             "no external blind validation, energy or isolated RSS"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
