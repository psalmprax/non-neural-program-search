"""014 public synthetic comparison. Not blind; no physical cost claims."""
import json
import time
from .axiom_operator_synthesis import acquire,audit,synthesize,evaluate_terms,distance
from .axiom_kernel_evidence_benchmark import fixture
from .axiom_robust_evidence_benchmark import FAMILIES
from .axiom_robust_evidence import prepare,distance_bounds

def benchmark():
    result={}
    for arm,slots in (("nonlinear",6),("parity",6),("parity",8),("unrestricted_parity",6)):
        started=time.process_time_ns()
        status,schedule,work=synthesize(arm,slots)
        compilation_ns=time.process_time_ns()-started
        rows=[]
        for case in FAMILIES:
            source,entries,targets,evaluation=fixture(case)
            m=case[1]
            values=tuple(m>>i&1 for i in entries)
            x=sum((m>>i&1)<<j for j,i in enumerate(targets))
            ms,qs=prepare(source,entries,targets,values)
            kernel=distance_bounds(ms,qs,targets,m)
            records=[]
            for f in range(-1,slots):
                calls=[]
                def measure(terms):
                    v=evaluate_terms(terms,x)^int(len(calls)==f)
                    calls.append(terms)
                    return v
                r=acquire(source,entries,targets,values,measure,arm,slots)
                p=audit(source,entries,targets,values,r)
                if any(a is not None and a!=b for a,(_,b) in zip(p,evaluation)):
                    raise ValueError("false prediction inside fault envelope")
                records.append(dict(fault_position=f,report=r))
            rows.append(dict(case=case[0],kernel_distances=kernel,records=records))
        guaranteed=sum(all(r["report"]["prediction"][j] is not None for r in row["records"])
                       for row in rows for j in range(3))
        result[f"{arm}_{slots}"]=dict(status=status,schedule=schedule,
            distance=distance(schedule) if schedule else None,work=work,
            guaranteed_matches=guaranteed,compilation_cpu_ns=compilation_ns,
            scenario_cost=sum(r["report"]["spent"] for row in rows for r in row["records"]),
            per_case_measurement_cost=rows[0]["records"][0]["report"]["spent"],rows=rows)
    return dict(protocol="ODE-X-OPERATOR-SYNTHESIS-DEVELOPMENT-014",blind=False,
        summary={k:{a:b for a,b in v.items() if a!="rows"} for k,v in result.items()},
        details=result,limitations=[
          "all models after exact entries form a public three-bit cube",
          "simulator directly evaluates predicates of reserved coordinates; not independent holdout",
          "balanced truth-table grammar is supplied; search is conventional codebook synthesis",
          "same declared four units per call; actual operator complexity and physical cost not matched",
          "one response fault only; no independent measurement authentication or external evaluation",
          "parity six-call arm is all-or-nothing code design, not an optimal partial coverage planner",
          "compilation timing includes only synthesize and may depend on cache state",
          "no scientific verdict authority"])
if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
