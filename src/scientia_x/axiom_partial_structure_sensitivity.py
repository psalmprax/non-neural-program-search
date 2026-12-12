"""Rank-assumption sensitivity: bounded, nested model classes, no promotion.

Do not infer a rank ceiling from a finite fit. A robust bit must survive the
entire declared rank <=3 envelope, which is still an explicit assumption.
"""
from itertools import combinations, product
from .axiom_partial_structure import (
    validate, Work, Exhausted, CAP, row_domains, consensus, digest,
)

CEILINGS=(1,2,3)

def rref_spaces(width,rank,work):
    # Every rank-r subspace has exactly one reduced row echelon basis.
    for pivots in combinations(range(width),rank):
        free=[(i,j) for i,p in enumerate(pivots) for j in range(p+1,width)
              if j not in pivots]
        for bits in product((0,1),repeat=len(free)):
            work.charge(1+len(free))
            basis=[1<<p for p in pivots]
            for (i,j),v in zip(free,bits):
                if v:
                    basis[i]|=1<<j
            span=[0]
            for v in basis:
                span+= [x^v for x in span]
            yield tuple(span)

def support(domains,spaces,work):
    supports=[set() for _ in domains]
    feasible=0
    for s in spaces:
        local=[]
        for d in domains:
            work.charge(len(s))
            candidates=d.intersection(s)
            if not candidates:
                break
            local.append(candidates)
        if len(local)==len(domains):
            feasible+=1
            for out,ins in zip(supports,local):
                out.update(ins)
    return supports if feasible else None,feasible

def learn_sensitivity(matrix,cap=CAP):
    rows=validate(matrix)
    work=Work(cap)
    results=[]
    try:
        domains=row_domains(rows,work)
        for rank in CEILINGS:
            s,n=support(domains,rref_spaces(len(rows[0]),rank,work),work)
            results.append(dict(rank_ceiling=rank,feasible_subspaces=n,
                                prediction=consensus(s,len(rows[0]))))
        status="NO_MODEL" if results[-1]["prediction"] is None else "COMPLETE_BOUNDED"
        robust=results[-1]["prediction"]
    except Exhausted:
        # Never publish a narrower rank's prediction as robust on exhaustion.
        results=[]
        robust=None
        status="UNRESOLVED_BUDGET"
    body=dict(status=status,source_sha256=digest(rows),cap=cap,work=work.units,
              ceilings=list(CEILINGS),results=results,robust_prediction=robust,
              scope="GF2_rank_at_most_3")
    return dict(body,sha256=digest(body))

def independent_spaces(width,rank):
    # Independent generator-extension enumeration instead of RREF bases.
    spaces={frozenset((0,))}
    for _ in range(rank):
        spaces={s|frozenset(v^x for x in s) for s in spaces
                for v in range(1,1<<width) if v not in s}
    return spaces

def independent_result(rows,rank):
    w=len(rows[0])
    feasible=0
    values=[[set() for _ in r] for r in rows]
    for space in independent_spaces(w,rank):
        words=[tuple(v>>j&1 for j in range(w)) for v in space]
        local=[[word for word in words if all(x is None or x==y for x,y in zip(r,word))]
               for r in rows]
        if all(local):
            feasible+=1
            for i,words in enumerate(local):
                for word in words:
                    for j,v in enumerate(word):
                        values[i][j].add(v)
    pred=[[next(iter(s)) if len(s)==1 else None for s in r] for r in values] if feasible else None
    return dict(rank_ceiling=rank,feasible_subspaces=feasible,prediction=pred)

def audit_sensitivity(matrix,report,evaluation):
    rows=validate(matrix)
    if report["source_sha256"]!=digest(rows) or digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("sensitivity report binding")
    if report["ceilings"]!=list(CEILINGS) or report["scope"]!="GF2_rank_at_most_3" or type(report["cap"]) is not int or not 1<=report["cap"]<=CAP or type(report["work"]) is not int or not 0<=report["work"]<=report["cap"]:
        raise ValueError("invalid sensitivity envelope")
    if report["status"]=="UNRESOLVED_BUDGET":
        if report["results"] or report["robust_prediction"] is not None:
            raise ValueError("partial result advertised")
    else:
        expected=[independent_result(rows,r) for r in CEILINGS]
        pred=expected[-1]["prediction"]
        status="NO_MODEL" if pred is None else "COMPLETE_BOUNDED"
        if report["results"]!=expected or report["robust_prediction"]!=pred or report["status"]!=status:
            raise ValueError("rank sensitivity mismatch")
    missing={(i,j) for i,r in enumerate(rows) for j,v in enumerate(r) if v is None}
    if len(evaluation)!=len(missing) or {(i,j) for i,j,_ in evaluation}!=missing or any(
        type(v) is not int or v not in (0,1) for _,_,v in evaluation):
        raise ValueError("reserved evidence contract")
    counts=dict(matches=0,mismatches=0,abstentions=0)
    pred=report["robust_prediction"]
    for i,j,v in evaluation:
        p=pred[i][j] if pred is not None else None
        counts["abstentions" if p is None else "matches" if p==v else "mismatches"]+=1
    return counts

def benchmark():
    from .axiom_partial_structure_benchmark import FAMILIES,fixture
    import time
    import resource
    from .axiom_adaptive_gap_benchmark import proc_memory
    initial_memory=proc_memory()
    started=time.process_time_ns()
    results={}
    for name in FAMILIES:
        partial,evaluation=fixture(name)
        start=time.process_time_ns()
        report=learn_sensitivity(partial)
        counts=audit_sensitivity(partial,report,evaluation)
        results[name]=dict(report=report,counts=counts,total_cpu_ns=time.process_time_ns()-start,
                           reserved_sha256=digest(evaluation))
    return dict(protocol="ODE-X-RANK-SENSITIVITY-DEVELOPMENT-010B",blind=False,
                results=results,total_cpu_ns=time.process_time_ns()-started,
                initial_memory=initial_memory,peak_rss_kib=proc_memory()["hwm_kib"],
                resource_limits=dict(address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                                     cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU)[0]),
                limits=["nested rank ceilings are supplied, not learned",
                    "conservative robustness means consensus within rank <=3 only",
                    "withheld cells are public development evidence, not independent review"])

def isolated_benchmark():
    import json
    import subprocess
    import sys
    import time
    from .axiom_partial_structure_benchmark import limits,WALL_LIMIT
    if sys.platform!="linux":
        raise RuntimeError("resource-limited sensitivity benchmark requires Linux")
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,"-m","scientia_x.axiom_partial_structure_sensitivity","--worker"],
                     capture_output=True,text=True,check=True,timeout=WALL_LIMIT,preexec_fn=limits)
    result=json.loads(p.stdout)
    result["parent_elapsed_ns"]=time.perf_counter_ns()-start
    return result

if __name__=="__main__":
    import json
    import sys
    if sys.argv[1:]==["--worker"]:
        report=benchmark()
    elif not sys.argv[1:]:
        report=isolated_benchmark()
    else:
        raise SystemExit("unknown arguments")
    print(json.dumps(report,indent=2,allow_nan=False))
