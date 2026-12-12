"""Public ODE-X 013 comparison, exhaustive per-fixture fault positions."""
import json
import resource
import subprocess
import sys
import time
from .axiom_robust_evidence import ARMS,SLOTS,acquire,audit,prepare,distance_bounds
from .axiom_kernel_evidence import response,digest
from .axiom_kernel_evidence_benchmark import CASES,fixture
from .axiom_partial_structure_benchmark import limits,MEMORY_LIMIT,CPU_LIMIT,WALL_LIMIT
from .axiom_adaptive_gap_benchmark import proc_memory

# Exclude the earlier single corrupted-probe fixture duplicate: every
# possible fault position is now enumerated for each of the five matrices.
FAMILIES=CASES[:-1]

def session(case,arm,slots):
    name,m,*_=case
    source,entries,targets,evaluation=fixture(case)
    before=proc_memory()
    started=time.process_time_ns()
    records=[]
    for f in range(-1,slots):
        # The entry adapter is called for all five entries and charged once
        # per trajectory. The probe adapter receives only a vector mask.
        entry_values=tuple(response(m,("entry",i)) for i in entries)
        calls=[]
        def measure(q):
            v=response(m,("kernel",q))^int(len(calls)==f)
            calls.append(q)
            return v
        report=acquire(source,entries,targets,entry_values,measure,arm,slots)
        frozen=digest(report)
        counts=audit(source,entries,targets,entry_values,report,evaluation)
        if calls!=[e["query"] for e in report["trace"]] or frozen!=digest(report) or counts["mismatches"]:
            raise ValueError("evidence accounting or fault-envelope violation")
        records.append(dict(fault_position=f,applied=0<=f<len(calls),report=report,counts=counts))
    ms,qs=prepare(source,entries,targets,entry_values)
    distances=distance_bounds(ms,qs,targets,m)
    return dict(case=name,arm=arm,slots=slots,records=records,distances=distances,
                total_cpu_ns=time.process_time_ns()-started,initial_memory=before,
                peak_rss_kib=proc_memory()["hwm_kib"],
                limits=dict(address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                            cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU)[0]),
                reserved_sha256=digest(evaluation))

def isolated(case,arm,slots):
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,"-m","scientia_x.axiom_robust_evidence_benchmark","--worker"],
        input=json.dumps([case,arm,slots]),text=True,capture_output=True,check=True,
        timeout=WALL_LIMIT,preexec_fn=limits)
    result=json.loads(p.stdout)
    result["parent_elapsed_ns"]=time.perf_counter_ns()-start
    return result

def benchmark():
    if sys.platform!="linux":
        raise RuntimeError("Linux required")
    sessions=[isolated(case,arm,slots) for case in FAMILIES for slots in SLOTS for arm in ARMS]
    summary={}
    for slots in SLOTS:
        summary[str(slots)]={}
        for arm in ARMS:
            ss=[s for s in sessions if s["slots"]==slots and s["arm"]==arm]
            rr=[r for s in ss for r in s["records"]]
            summary[str(slots)][arm]=dict(
                clean_matches=sum(s["records"][0]["counts"]["matches"] for s in ss),
                guaranteed_matches=sum(sum(all(r["report"]["prediction"] is not None and
                     r["report"]["prediction"][j] is not None for r in s["records"])
                     for j in range(3)) for s in ss),
                scenario_matches=sum(r["counts"]["matches"] for r in rr),
                scenario_abstentions=sum(r["counts"]["abstentions"] for r in rr),
                scenario_mismatches=sum(r["counts"]["mismatches"] for r in rr),
                applied_faults=sum(r["applied"] for r in rr),
                scenario_cost=sum(r["report"]["spent"] for r in rr),
                total_cpu_ns=sum(s["total_cpu_ns"] for s in ss),
                max_peak_rss_kib=max((s["peak_rss_kib"] or 0 for s in ss),default=0) or None,
                unresolved=sum(r["report"]["status"]=="UNRESOLVED_PLANNER" for r in rr))
    return dict(protocol="ODE-X-ROBUST-EVIDENCE-DEVELOPMENT-013",blind=False,
                summary=summary,sessions=sessions,
                limits=dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT,wall_seconds=WALL_LIMIT),
                limitations=["same five public matrices as 012; no independent family test",
                    "all five entry calls mandatory and exact; only one probe-response fault",
                    "repeats cost four units each and assume no persistent systematic bias",
                    "global probe outcomes indirectly depend on reserved values",
                    "uniform latent matrix/fault-position prior is not calibrated",
                    "all methods use the same robust version-space decoder",
                    "physical costs, authenticated measurement and energy not measured"])

if __name__=="__main__":
    if sys.argv[1:]==["--worker"]:
        result=session(*json.load(sys.stdin))
    elif not sys.argv[1:]:
        result=benchmark()
    else:
        raise SystemExit("unknown arguments")
    print(json.dumps(result,indent=2,allow_nan=False))
