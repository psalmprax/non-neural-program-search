"""Public ODE-X 009: prechecked adaptive gap, structural acquisition, isolated costs."""
import json
import random
import resource
import statistics
import subprocess
import sys
import time
from .axiom_adaptive_gap import (
    ARMS, Exact, acquire_tree, verify_tree, structural_compile, balanced_compile,
    verify_program, fixed_optimum, precheck, run, audit, digest,
)

PROTOCOL="ODE-X-ADAPTIVE-GAP-DEVELOPMENT-009"
FAMILIES=(("balanced8",8,101),("balanced16",16,307),("path8",8,911),
          ("irregular8",8,509),("star8",8,701))

def fixture(name,n,seed):
    if name.startswith("balanced"):
        edges=[(s,s+length//2) for length in (n//(2**i) for i in range(n.bit_length()-1))
               for s in range(0,n,length)]
    elif name.startswith("path"):
        edges=[(i,i+1) for i in range(n-1)]
    elif name.startswith("star"):
        edges=[(0,i) for i in range(1,n)]
    elif name=="irregular8":
        edges=[(0,1),(0,2),(0,3),(1,4),(1,5),(2,6),(6,7)]
    else:
        raise ValueError("unknown fixture")
    # Simulator exposes a prediction matrix, not its generating tree.
    cols=[]
    for a,b in edges:
        seen={b}
        while True:
            new=seen|{v for u,v in edges if (u,v)!=(a,b) and u in seen}|{
                u for u,v in edges if (u,v)!=(a,b) and v in seen}
            if new==seen:
                break
            seen=new
        cols.append([int(i in seen) for i in range(n)])
    rng=random.Random(seed)
    rows=list(range(n))
    rng.shuffle(rows)
    order=list(range(n-1))
    rng.shuffle(order)
    flip=[rng.randrange(2) for _ in order]
    return tuple(tuple(cols[q][i]^v for q,v in zip(order,flip)) for i in rows)

def proc_memory():
    """Linux executable RSS/high-water measurements; never estimate if unavailable."""
    if sys.platform!="linux":
        return {"rss_kib":None,"hwm_kib":None}
    try:
        with open("/proc/self/status",encoding="ascii") as f:
            vals={line.split(":",1)[0]:int(line.split()[1]) for line in f
                  if line.startswith(("VmRSS:","VmHWM:"))}
        return {"rss_kib":vals.get("VmRSS"),"hwm_kib":vals.get("VmHWM")}
    except (OSError,ValueError,IndexError):
        return {"rss_kib":None,"hwm_kib":None}

def session(arm,matrix,erasures,bound):
    initial_memory=proc_memory()
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    tree=None
    program=None
    design=None
    cert=None
    work=None
    if arm=="fixed":
        design=fixed_optimum(matrix,erasures)
        if design is None:
            raise ValueError("unsupported fixed design")
    elif arm=="balanced":
        program=balanced_compile(matrix)
    elif arm=="exact":
        planner=Exact(matrix)
        program=planner.compile()
        work=planner.work
    elif arm=="structural":
        tree=acquire_tree(matrix)
        if tree is None:
            raise ValueError("unsupported structural model")
        verify_tree(matrix,tree)
        program=structural_compile(matrix,tree)
    else:
        raise ValueError("unknown arm")
    if program is not None:
        cert=verify_program(matrix,program)
    acquisition_cpu=time.process_time_ns()-cpu
    # Compare under both a shared generous budget and a shared tight adaptive
    # budget. Every feasible erasure location, including none, is covered.
    records=[]
    generous=bound["fixed_erasure" if erasures else "fixed_clean"]
    tight=bound["adaptive_erasure" if erasures else "adaptive_clean"]
    for mode,budget in (("generous",generous),("tight",tight)):
        for hidden,row in enumerate(matrix):
            positions=range(-1,generous) if erasures else (-1,)
            for erase_at in positions:
                calls=[]
                def measure(q):
                    v=None if len(calls)==erase_at else row[q]
                    calls.append(q)
                    return v
                r=run(matrix,arm,measure,erasures,budget,program,design)
                if calls!=[e["query"] for e in r["trace"]] or hidden not in r["survivors"]:
                    raise ValueError("evidence accounting or truth preservation")
                records.append(dict(r,mode=mode,hidden=hidden,erase_at=erase_at,
                                    verification=audit(matrix,r,hidden)))
    return dict(arm=arm,erasures=erasures,tree=tree,program=program,certificate=cert,
                exact_work=work,acquisition_cpu_ns=acquisition_cpu,
                total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,
                peak_rss_kib=proc_memory()["hwm_kib"],
                initial_memory=initial_memory,
                rusage_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if sys.platform=="linux" else None,
                records=records)

def isolated(arm,matrix,erasures,bound):
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,"-m","scientia_x.axiom_adaptive_gap_benchmark","--worker"],
                     input=json.dumps([arm,matrix,erasures,bound]),text=True,
                     capture_output=True,check=True,timeout=60)
    result=json.loads(p.stdout)
    result["parent_elapsed_ns"]=time.perf_counter_ns()-start
    return result

def benchmark(rounds=2):
    if type(rounds) is not int or not 1<=rounds<=4:
        raise ValueError("invalid rounds")
    prechecks={}
    sessions=[]
    for name,n,seed in FAMILIES:
        matrix=fixture(name,n,seed)
        bound=precheck(matrix)
        prechecks[name]=dict(bound,matrix_sha256=digest(matrix))
        # Deliberate star negative control: no adaptive advantage.
        if name=="star8":
            if bound["status"]!="NO_GAP":
                raise ValueError("negative precheck failed")
            continue
        if bound["status"]!="STRICT_GAP":
            raise ValueError("precheck gate failed")
        for errors in (0,1):
            for i in range(rounds):
                order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
                for arm in order:
                    sessions.append(dict(isolated(arm,matrix,errors,bound),family=name,round=i))
    summary={}
    for name,_,_ in FAMILIES[:-1]:
        summary[name]={}
        for e in (0,1):
            summary[name][str(e)]={}
            for arm in ARMS:
                ss=[s for s in sessions if s["family"]==name and s["erasures"]==e and s["arm"]==arm]
                rr=[r for s in ss for r in s["records"]]
                generous=[r for r in rr if r["mode"]=="generous"]
                tight=[r for r in rr if r["mode"]=="tight"]
                summary[name][str(e)][arm]=dict(
                    generous_matches=sum(r["verification"]=="EVALUATION_MATCH" for r in generous),
                    generous_records=len(generous),
                    tight_matches=sum(r["verification"]=="EVALUATION_MATCH" for r in tight),
                    tight_records=len(tight),
                    mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rr),
                    worst_generous_cost=max(r["spent"] for r in generous),
                    median_total_cpu_ns=statistics.median(s["total_cpu_ns"] for s in ss),
                    median_acquisition_cpu_ns=statistics.median(s["acquisition_cpu_ns"] for s in ss),
                    median_parent_elapsed_ns=statistics.median(s["parent_elapsed_ns"] for s in ss),
                    peak_rss_kib=max((s["peak_rss_kib"] or 0 for s in ss),default=0) or None)
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,prechecks=prechecks,summary=summary,
                sessions=sessions,limitations=[
                "complete public prediction matrix supplied to every arm, not inferred hidden dynamics",
                "tree cuts, unit costs, detectable erasure only; prior one-lie study remains separate",
                "structural compiler is balanced split on an acquired tree, generic balanced control has same inputs",
                "fixed lower bound certified only when every query has a private witness",
                "exact planner cap and subprocess timeout; no hard memory enforcement",
                "Linux /proc/self/status VmHWM measures executable high-water RSS including imports; rusage high-water is reported separately",
                "no energy or physical intervention cost",
                "public synthetic families and repeated scenarios, no external blind evaluation"])

if __name__=="__main__":
    if sys.argv[1:]==["--worker"]:
        print(json.dumps(session(*json.load(sys.stdin)),allow_nan=False))
    elif not sys.argv[1:]:
        print(json.dumps(benchmark(),indent=2,allow_nan=False))
    else:
        raise SystemExit("unknown arguments")
