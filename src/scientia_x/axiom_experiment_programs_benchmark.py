"""Public ODE-X 008, complete bounded corruption scenarios and cost accounting."""
import json
import statistics
import time
from .axiom_experiment_programs import (
    ARMS,H,Q,CAP,Planner,precheck,parity,execute,audit,verify_program,digest,
)

PROTOCOL="ODE-X-EXPERIMENT-PROGRAMS-DEVELOPMENT-008"

def cases(errors):
    # Every possible position of a single lie, including none. If a
    # program stops earlier, later positions duplicate a clean trajectory.
    return tuple((h,flip) for h in H for flip in (range(-1,len(Q)) if errors else (-1,)))

def session(arm,errors,budget=None):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    design=precheck(errors)
    if budget is None:
        budget=design["min_fixed_cost"]
    program=None
    certificate=None
    planner=None
    compilation_work=0
    if arm=="compiled_exact":
        compiler=Planner(errors)
        program=compiler.compile()
        certificate=verify_program(program,errors)
        compilation_work=compiler.work
    elif arm=="cached_exact":
        planner=Planner(errors)
        planner.optimal(255,0,0)
        compilation_work=planner.work
    acquisition_cpu=time.process_time_ns()-cpu
    records=[]
    for h,flip in cases(errors):
        calls=[]
        def measure(q):
            r=parity(h,q)^int(len(calls)==flip)
            calls.append(q)
            return r
        before=time.process_time_ns()
        report=execute(arm,errors,measure,budget,program,shared_planner=planner,
                       fixed_design=design["fixed_design"])
        solve_cpu=time.process_time_ns()-before
        if calls!=[e["query"] for e in report["trace"]]:
            raise ValueError("unaccounted observation")
        result=audit(report,h)
        if h not in report["survivors"]:
            raise ValueError("in-envelope truth eliminated")
        records.append(dict(report,hidden=h,flip_index=flip,verification=result,
                            solve_cpu_ns=solve_cpu))
    return dict(arm=arm,errors=errors,budget=budget,design=design,
                program=program,certificate=certificate,compilation_work=compilation_work,
                acquisition_cpu_ns=acquisition_cpu,total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,records=records)

def benchmark(rounds=3):
    if type(rounds) is not int or not 1<=rounds<=6:
        raise ValueError("invalid rounds")
    # Difficulty is verified before comparison, not selected on outcomes.
    checks={str(e):precheck(e) for e in (0,1)}
    if not all(c["one_query_impossible"] for c in checks.values()) or checks["1"]["cheap_singletons_sufficient"] or checks["1"]["min_fixed_queries"]<6:
        raise ValueError("degenerate laboratory")
    sessions=[]
    for errors in (0,1):
        for i in range(rounds):
            order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
            for arm in order:
                sessions.append(dict(session(arm,errors),round=i))
    summary={}
    for errors in (0,1):
        per={}
        for arm in ARMS:
            ss=[s for s in sessions if s["arm"]==arm and s["errors"]==errors]
            rr=[r for s in ss for r in s["records"]]
            per[arm]=dict(matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rr),
                          abstentions=sum(r["verification"]=="ABSTAIN" for r in rr),
                          mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rr),
                          median_total_cost=statistics.median(sum(r["spent"] for r in s["records"]) for s in ss),
                          max_cost=max(r["spent"] for r in rr),
                          max_queries=max(len(r["trace"]) for r in rr),
                          median_total_cpu_ns=statistics.median(s["total_cpu_ns"] for s in ss),
                          median_acquisition_cpu_ns=statistics.median(s["acquisition_cpu_ns"] for s in ss),
                          median_total_planner_work=statistics.median(s["compilation_work"]+sum(r["planner_work"] for r in s["records"]) for s in ss))
        summary[str(errors)]=per
    # Reserved mismatch and budget control, outside the primary cost comparison.
    compiler=Planner(1)
    program=compiler.compile()
    report=execute("compiled_exact",1,lambda q:parity(3,q),9,program)
    shifted=audit(report,2)
    low=execute("compiled_exact",1,lambda q:parity(3,q),1,program)
    controls=dict(reserved_shift=shifted,low_budget=audit(low,3),low_budget_status=low["status"])
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,prechecks=checks,
                fixture_sha256=digest([cases(0),cases(1)]),summary=summary,
                controls=controls,sessions=sessions,
                limitations=["public parity channel and supplied three-bit hypothesis grammar",
                             "bounded adversarial flips, no stochastic likelihood or latent channels",
                             "exhaustive scenarios include duplicate trajectories",
                             "cost is parity Hamming weight, not measured physical expense",
                             "compiled and cached exact policies share the conventional dynamic program",
                             "acquisition includes compilation and certificate; no energy or isolated RSS",
                             "independent checker is implementation-level, not external scientific review"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
