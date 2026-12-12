"""Public structural-evidence comparison 012."""
import json
import resource
import subprocess
import sys
import time
from .axiom_kernel_evidence import ARMS,discover,audit,response,catalog,universe,consensus,digest,fault_sensitivity,audit_fault_sensitivity
from .axiom_active_envelope import rank
from .axiom_partial_structure_benchmark import limits,MEMORY_LIMIT,CPU_LIMIT,WALL_LIMIT
from .axiom_adaptive_gap_benchmark import proc_memory

DESIGNS=(
    ("rank3",28077,(2,3,4,6,7,9,12,15),(0,1,5,10,13),(8,11,14)),
    ("rank2",48053,(1,3,5,8,9,10,12,15),(2,4,6,11,14),(0,7,13)),
    ("rank1",3549,(0,1,3,5,7,10,14,15),(2,6,8,9,12),(4,11,13)),
)
CASES=DESIGNS+(
    ("rank4",0x8421,*DESIGNS[1][2:]),
    ("zero",0,*DESIGNS[2][2:]),
    ("corrupted_probe",48053,*DESIGNS[1][2:]),
)
BUDGETS=(8,16)

def fixture(case):
    name,m,obs,qs,ts=case
    return tuple((i,m>>i&1) for i in obs),qs,ts,tuple((i,m>>i&1) for i in ts)

def session(case,arm,budget):
    name,m,*_=case
    source,entries,targets,evaluation=fixture(case)
    allowed=catalog(source,entries,targets)
    calls=[]
    corrupted=False
    def execute(q):
        nonlocal corrupted
        if q not in allowed or q in calls:
            raise ValueError("unapproved measurement")
        calls.append(q)
        v=response(m,q)
        if name=="corrupted_probe" and q[0]=="kernel" and not corrupted:
            corrupted=True
            v^=1
        return v
    initial_memory=proc_memory()
    start=time.process_time_ns()
    report=discover(source,entries,targets,execute,arm,budget)
    learner_cpu=time.process_time_ns()-start
    frozen=digest(report)
    counts=audit(source,entries,targets,report,evaluation)
    sensitivity=fault_sensitivity(source,entries,targets,report)
    robust_counts=audit_fault_sensitivity(source,entries,targets,report,sensitivity,evaluation)
    if robust_counts['mismatches']:
        raise ValueError('wrong prediction within one-probe fault envelope')
    if calls!=[tuple(e["query"]) for e in report["trace"]] or frozen!=digest(report):
        raise ValueError("measurement accounting")
    if name!="corrupted_probe" and counts["mismatches"]:
        raise ValueError("wrong trusted-envelope prediction")
    if name!="corrupted_probe" and report["certified_upper_rank"]<rank(m):
        raise ValueError("false upper rank")
    return dict(case=name,true_rank=rank(m),arm=arm,budget=budget,report=report,counts=counts,
                corrupted=corrupted,sensitivity=sensitivity,robust_counts=robust_counts,learner_cpu_ns=learner_cpu,total_cpu_ns=time.process_time_ns()-start,
                initial_memory=initial_memory,peak_rss_kib=proc_memory()["hwm_kib"],
                limits=dict(address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                            cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU)[0]),
                reserved_sha256=digest(evaluation))

def isolated(case,arm,budget):
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,"-m","scientia_x.axiom_kernel_evidence_benchmark","--worker"],
        input=json.dumps([case,arm,budget]),text=True,capture_output=True,check=True,
        timeout=WALL_LIMIT,preexec_fn=limits)
    result=json.loads(p.stdout)
    result["parent_elapsed_ns"]=time.perf_counter_ns()-start
    return result

def benchmark():
    if sys.platform!="linux":
        raise RuntimeError("Linux required")
    records=[isolated(case,arm,budget) for case in CASES for budget in BUDGETS for arm in ARMS]
    summary={}
    for budget in BUDGETS:
        summary[str(budget)]={}
        for arm in ARMS:
            rr=[r for r in records if r["budget"]==budget and r["arm"]==arm]
            clean=[r for r in rr if r["case"]!="corrupted_probe"]
            bad=next(r for r in rr if r["case"]=="corrupted_probe")
            summary[str(budget)][arm]=dict(
                clean={k:sum(r["counts"][k] for r in clean) for k in ("matches","mismatches","abstentions")},
                robust_clean={k:sum(r["robust_counts"][k] for r in clean) for k in ("matches","mismatches","abstentions")},
                clean_spent=sum(r["report"]["spent"] for r in clean),
                corrupted=dict(counts=bad["counts"],applied=bad["corrupted"],robust_counts=bad["robust_counts"],status=bad["report"]["status"]),
                cases={r["case"]:dict(counts=r["counts"],upper=r["report"]["certified_upper_rank"],
                        ranks=r["report"]["possible_ranks"],spent=r["report"]["spent"],
                        status=r["report"]["status"]) for r in rr})
    return dict(protocol="ODE-X-KERNEL-EVIDENCE-DEVELOPMENT-012",blind=False,summary=summary,records=records,
                limits=dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT,wall_seconds=WALL_LIMIT),
                limitations=["public selected binary matrices, exact trusted probe semantics",
                             "global probes indirectly depend on reserved values; not independent held-out evidence",
                             "declared row-parity cost, not measured physical expense",
                             "uniform completion prior uncalibrated",
                             "one-fault sensitivity is post-acquisition, not fault-aware adaptive optimization",
                             "independent implementation audit, not independently authenticated measurement",
                             "no rank envelope assumed; fixed 4x4 binary semantics remain supplied"])

if __name__=="__main__":
    if sys.argv[1:]==["--worker"]:
        report=session(*json.load(sys.stdin))
    elif not sys.argv[1:]:
        report=benchmark()
    else:
        raise SystemExit("unknown arguments")
    print(json.dumps(report,indent=2,allow_nan=False))
