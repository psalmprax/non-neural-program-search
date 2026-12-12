"""Public experiment 011: costed model-class evidence, not blind science."""
import json
import resource
import subprocess
import sys
import time
from .axiom_active_envelope import ARMS,discover,audit,rank,digest
from .axiom_partial_structure_benchmark import limits,MEMORY_LIMIT,CPU_LIMIT,WALL_LIMIT
from .axiom_adaptive_gap_benchmark import proc_memory

# Prechecked public masks, selected for nontrivial possible reserved coverage.
# The same masks are reused for negative controls; no claim of random sampling.
DESIGNS=(
    ("partial",42879,(1,2,3,5,9,10,14,15),(4,6,7,11,13),(0,8,12)),
    ("two",41943,(0,1,3,4,7,8,9,12),(2,6,10,11,13),(5,14,15)),
    ("three",50069,(2,5,9,10,11,12,13,15),(1,3,4,6,8),(0,7,14)),
)
# Explicitly rank <=2 (rows repeated) and full-rank identity, with the
# same observation design. Outside-envelope evidence may alias valid models.
CASES=DESIGNS+(
    ("low_rank",0x9696,*DESIGNS[0][2:]),
    ("zero",0,*DESIGNS[1][2:]),
    ("outside_rank4",0x8421,*DESIGNS[2][2:]),
)
BUDGETS=(0,3,5)

def fixture(case):
    name,m,obs,qs,ts=case
    return tuple((i,m>>i&1) for i in obs),qs,ts,tuple((i,m>>i&1) for i in ts)

def session(case,arm,budget):
    name,m,_,_,_=case
    source,qs,ts,evaluation=fixture(case)
    calls=[]
    def execute(q):
        if q not in qs or q in calls:
            raise ValueError("reserved or repeated query")
        calls.append(q)
        return m>>q&1
    initial_memory=proc_memory()
    start=time.process_time_ns()
    report=discover(source,qs,ts,execute,arm,budget)
    learner_cpu=time.process_time_ns()-start
    frozen=digest(report)
    counts=audit(source,qs,ts,report,evaluation)
    if calls!=[e["query"] for e in report["trace"]] or frozen!=digest(report):
        raise ValueError("evidence accounting")
    if rank(m)<=3 and counts["mismatches"]:
        raise ValueError("in-envelope mismatch")
    return dict(case=name,true_rank=rank(m),arm=arm,budget=budget,report=report,counts=counts,
                learner_cpu_ns=learner_cpu,total_cpu_ns=time.process_time_ns()-start,
                initial_memory=initial_memory,peak_rss_kib=proc_memory()["hwm_kib"],
                limits=dict(address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                            cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU)[0]),
                reserved_sha256=digest(evaluation))

def isolated(case,arm,budget):
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,"-m","scientia_x.axiom_active_envelope_benchmark","--worker"],
        input=json.dumps([case,arm,budget]),text=True,capture_output=True,check=True,
        timeout=WALL_LIMIT,preexec_fn=limits)
    result=json.loads(p.stdout)
    result["parent_elapsed_ns"]=time.perf_counter_ns()-start
    return result

def benchmark():
    if sys.platform!="linux":
        raise RuntimeError("Linux resource-limited worker required")
    records=[isolated(case,arm,budget) for case in CASES for budget in BUDGETS for arm in ARMS]
    summary={}
    for budget in BUDGETS:
        summary[str(budget)]={}
        for arm in ARMS:
            rr=[r for r in records if r["budget"]==budget and r["arm"]==arm]
            summary[str(budget)][arm]=dict(
                in_envelope={k:sum(r["counts"][k] for r in rr if r["true_rank"]<=3) for k in ("matches","mismatches","abstentions")},
                outside_envelope={k:sum(r["counts"][k] for r in rr if r["true_rank"]>3) for k in ("matches","mismatches","abstentions")},
                spent=sum(r["report"]["spent"] for r in rr),
                cases={r["case"]:dict(counts=r["counts"],classes=r["report"]["classes"],spent=r["report"]["spent"]) for r in rr})
    return dict(protocol="ODE-X-ACTIVE-ENVELOPE-DEVELOPMENT-011",blind=False,
                summary=summary,records=records,
                limits=dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT,wall_seconds=WALL_LIMIT),
                limitations=["public constructed cases and masks selected by feasibility precheck",
                    "fixed rank ceiling, exact binary measurements and unit costs",
                    "no probabilities or independent external family freezing",
                    "exact planner maximizes worst-case coverage then rank-class reduction, not observed-case coverage",
                    "resource limits per worker, no energy or physical intervention cost"])

if __name__=="__main__":
    if sys.argv[1:]==["--worker"]:
        report=session(*json.load(sys.stdin))
    elif not sys.argv[1:]:
        report=benchmark()
    else:
        raise SystemExit("unknown arguments")
    print(json.dumps(report,indent=2,allow_nan=False))
