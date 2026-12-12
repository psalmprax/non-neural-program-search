"""Public ODE-X 010: incomplete prediction matrices, exact matched controls."""
import json
import random
import resource
import statistics
import subprocess
import sys
import time
from .axiom_partial_structure import ARMS,learn,audit,digest
from .axiom_adaptive_gap_benchmark import proc_memory

PROTOCOL="ODE-X-PARTIAL-STRUCTURE-DEVELOPMENT-010"
MEMORY_LIMIT=2*1024**3
CPU_LIMIT=20
WALL_LIMIT=30
FAMILIES=("cross_rank2","scattered_rank2","rank1","ambiguous","observed_rank3","hidden_regime_shift")

def fixture(name):
    if name not in FAMILIES:
        raise ValueError("unknown fixture")
    # Two independent row factors; no factors or complete matrix are given
    # to the learner. The cross gives only 20 of the 36 entries.
    u=(1,2,3,1,2,3)
    v=(1,2,3,2,1,3)
    if name=="rank1":
        u=(1,1,0,1,0,1)
        v=(1,0,1,1,0,1)
    full=[[(a&b).bit_count()%2 for b in v] for a in u]
    observed={(i,j) for i in range(6) for j in range(6) if i<2 or j<2}
    if name=="scattered_rank2":
        # No complete source row or column; retain enough overlapping local
        # constraints to test, not assume, completion identifiability.
        observed={(i,j) for i in range(6) for j in range(6)
                  if (i+j)%3!=0}
    elif name=="ambiguous":
        observed={(i,j) for i in range(2) for j in range(2)}
    elif name=="observed_rank3":
        full[2][2]^=1
        observed.add((2,2))
    elif name=="hidden_regime_shift":
        full[4][4]^=1
    # Deterministic anonymization, not independent families or blind data.
    rng=random.Random(301+FAMILIES.index(name))
    ri=list(range(6));ci=list(range(6))
    rng.shuffle(ri);rng.shuffle(ci)
    partial=tuple(tuple(full[i][j] if (i,j) in observed else None for j in ci) for i in ri)
    evaluation=tuple((a,b,full[i][j]) for a,i in enumerate(ri)
                     for b,j in enumerate(ci) if (i,j) not in observed)
    return partial,evaluation

def session(arm,partial,evaluation):
    initial_memory=proc_memory()
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    report=learn(partial,arm)
    learn_cpu=time.process_time_ns()-cpu
    frozen=digest(report)
    # Evaluation is not an argument to learn and cannot trigger refitting.
    counts=audit(partial,report,evaluation)
    if digest(report)!=frozen:
        raise ValueError("evaluation mutated prediction")
    return dict(report=report,counts=counts,learn_cpu_ns=learn_cpu,
                total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,
                initial_memory=initial_memory,peak_rss_kib=proc_memory()["hwm_kib"],
                limits=dict(address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                            cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU)[0]))

def limits():
    # Applied before exec in the child. Address-space limit is not an RSS cap.
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY_LIMIT,MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU,(CPU_LIMIT,CPU_LIMIT))

def isolated(arm,partial,evaluation):
    if sys.platform!="linux":
        raise RuntimeError("resource-limited benchmark requires Linux")
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,"-m","scientia_x.axiom_partial_structure_benchmark","--worker"],
        input=json.dumps([arm,partial,evaluation]),text=True,capture_output=True,
        check=True,timeout=WALL_LIMIT,preexec_fn=limits)
    result=json.loads(p.stdout)
    result["parent_elapsed_ns"]=time.perf_counter_ns()-start
    return result

def benchmark(rounds=2):
    if type(rounds) is not int or not 1<=rounds<=4:
        raise ValueError("invalid rounds")
    records=[]
    manifest={}
    for name in FAMILIES:
        partial,evaluation=fixture(name)
        manifest[name]=dict(source_sha256=digest(partial),reserved_sha256=digest(evaluation),
                            observed=sum(v is not None for r in partial for v in r),
                            reserved=len(evaluation))
        for i in range(rounds):
            order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
            for arm in order:
                records.append(dict(isolated(arm,partial,evaluation),family=name,round=i,arm=arm))
    summary={}
    for name in FAMILIES:
        summary[name]={}
        for arm in ARMS:
            rr=[r for r in records if r["family"]==name and r["arm"]==arm]
            summary[name][arm]=dict(
                status=rr[0]["report"]["status"],
                **{k:sum(r["counts"][k] for r in rr) for k in ("matches","mismatches","abstentions")},
                median_learn_cpu_ns=statistics.median(r["learn_cpu_ns"] for r in rr),
                median_total_cpu_ns=statistics.median(r["total_cpu_ns"] for r in rr),
                median_work=statistics.median(r["report"]["work"] for r in rr),
                relation_events=len(rr[0]["report"]["trace"]),
                peak_rss_kib=max((r["peak_rss_kib"] or 0 for r in rr),default=0) or None)
    matched=all(len({digest(r["report"]["prediction"]) for r in records
                     if r["family"]==name and r["round"]==i and r["arm"]!="unconstrained"})==1
                for name in FAMILIES for i in range(rounds))
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,manifest=manifest,
                matched_rank_predictions=matched,summary=summary,records=records,
                limits=dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT,wall_seconds=WALL_LIMIT),
                limitations=["public rank-two GF(2) envelope supplied, not arbitrary structure invention",
                             "observed cells include partial target rows; completion not independent cross-task transfer",
                             "same rank prior and partial observations supplied to all rank-bounded controls",
                             "unconstrained diagnostic has a broader hypothesis class",
                             "exact consensus conditional on rank assumption, hidden misspecification can yield wrong predictions",
                             "independent implementation audit but no external evidence authority",
                             "child address-space and CPU caps, wall timeout; not physical intervention costs or energy",
                             "child CPU includes audit, parent elapsed includes startup and serialization"])

if __name__=="__main__":
    if sys.argv[1:]==["--worker"]:
        print(json.dumps(session(*json.load(sys.stdin)),allow_nan=False))
    elif not sys.argv[1:]:
        print(json.dumps(benchmark(),indent=2,allow_nan=False))
    else:
        raise SystemExit("unknown arguments")
