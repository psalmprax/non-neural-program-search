"""Public nonlinear relation composition experiment 005."""
import json
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from .axiom_relations import ARMS,acquire,replay,solve,verify,verify_certificate,digest

PROTOCOL="ODE-X-RELATIONS-DEVELOPMENT-005"
FAMILIES=(0,1,2)

def fixtures(family):
    if family not in FAMILIES:
        raise ValueError("unknown family")
    def a(x,y):
        return (family+1)*x*x+y+1
    def b(x,y):
        return x+(family+2)*y*y-1
    def z(u,v):
        if family==0:
            return u*v+u
        if family==1:
            return u*u-v
        return u*v+v*v
    points=((0,0),(1,0),(0,1),(2,0),(0,2),(1,1))
    # Each separate panel is rank deficient; the complete local signature
    # becomes identifiable only by combining the two partial observations.
    panels=[]
    for inputs,output,fn in ((("x","y"),"a",a),(("x","y"),"b",b),(("a","b"),"z",z)):
        rows=tuple((p,fn(*p)) for p in points)
        for subset in (rows[:3],rows[3:]):
            panels.append(dict(inputs=inputs,output=output,rows=subset))
    def coordinate(x):
        return z(a(*x),b(*x))
    train_points=((1,2),(2,3),(3,4),(4,5),(5,6))
    eval_points=((-3,2),(2,-4),(6,2),(-2,-3))
    tasks=[]
    for i in range(6):
        def fn(x):
            t=coordinate(x)
            return i-2+(i+1)*t+(i+2)*t*t
        tasks.append((f"compose-{i}",tuple((x,fn(x)) for x in train_points[:3+i%3]),
                      tuple((x,fn(x)) for x in eval_points)))
    def fn(x):
        t=coordinate(x)
        return t*t+t+1
    tasks.append(("insufficient",tuple((x,fn(x)) for x in train_points[:2]),
                  tuple((x,fn(x)) for x in eval_points)))
    tasks.append(("regime-change",tuple((x,fn(x)) for x in train_points),
                  tuple((x,fn(x)+1) for x in eval_points)))
    # More than three distinct projected inputs; no quadratic link can fit.
    tasks.append(("outside-link",tuple((x,coordinate(x)**3) for x in train_points),
                  tuple((x,coordinate(x)**3) for x in eval_points)))
    return tuple(panels),tuple(tasks)

def session(arm,panels,tasks):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    if any({x for x,_ in train}&{x for x,_ in test} for _,train,test in tasks):
        raise ValueError("evaluation overlap")
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    memory=None
    degree=None
    if arm in ("dag","flat"):
        memory=acquire(panels)
        with TemporaryDirectory() as d:
            p=Path(d)/"memory.json"
            p.write_text(json.dumps(memory,sort_keys=True),encoding="utf-8")
            memory=replay(json.loads(p.read_text(encoding="utf-8")),panels)
        if memory["status"]=="SOURCE_CONSISTENT":
            degree=verify_certificate(memory)
    acquisition_cpu=time.process_time_ns()-cpu
    records=[]
    for name,train,test in tasks:
        report=solve(train,arm,memory)
        outcome=verify(report,memory,train,test)
        c=report["coefficients"]
        # Exact polynomial degree is multiplicative for nonconstant
        # univariate composition over Q[x,y], an integral domain.
        target_degree=None
        if report["basis"] in ("dag","flat") and c is not None:
            from fractions import Fraction
            target_degree=degree*max((i for i,v in enumerate(c) if Fraction(v)),default=0)
        records.append(dict(report,task=name,verification=outcome,
                            target_degree=target_degree,evidence_sha256=digest([train,test])))
    return dict(arm=arm,memory=memory,coordinate_degree=degree,
                acquisition_cpu_ns=acquisition_cpu,total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,records=records)

def benchmark(rounds=3):
    if type(rounds) is not int or not 1<=rounds<=6:
        raise ValueError("invalid rounds")
    sessions=[]
    manifest={}
    for family in FAMILIES:
        panels,tasks=fixtures(family)
        manifest[str(family)]=dict(source_sha256=digest(panels),target_sha256=digest(tasks))
        for i in range(rounds):
            order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
            for arm in order:
                sessions.append(dict(session(arm,panels,tasks),family=family,round=i))
    summary={}
    for arm in ARMS:
        ss=[s for s in sessions if s["arm"]==arm]
        rows=[r for s in ss for r in s["records"]]
        summary[arm]=dict(
            matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rows),
            mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rows),
            abstentions=sum(r["verification"]=="ABSTAIN" for r in rows),
            training_mismatches=sum(r["verification"]=="TRAINING_MISMATCH" for r in rows),
            degree8_matches=sum(r["verification"]=="EVALUATION_MATCH" and r["target_degree"]==8 for r in rows),
            median_acquisition_cpu_ns=statistics.median(s["acquisition_cpu_ns"] for s in ss),
            median_total_cpu_ns=statistics.median(s["total_cpu_ns"] for s in ss))
    pairs=[]
    for s in sessions:
        if s["arm"]=="dag":
            t=next(t for t in sessions if t["arm"]=="flat" and t["family"]==s["family"] and t["round"]==s["round"])
            pairs.append(([r["verification"] for r in s["records"]]==[r["verification"] for r in t["records"]],
                          s["total_cpu_ns"]/max(1,t["total_cpu_ns"])))
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,manifest=manifest,
                summary=summary,dag_flat=dict(matched_outcomes=all(v for v,_ in pairs),
                    median_cpu_ratio=statistics.median(r for _,r in pairs)),sessions=sessions,
                limitations=["public constructed source panels with supplied channel roles and local degree ceiling",
                             "dense controls use target data only and cannot exploit source channel structure",
                             "flat control receives identical source relations and exact expansion",
                             "no general symbolic program synthesis or e-graph comparison",
                             "exact algebraic equivalence conditional on fitted local rules, not empirical truth",
                             "source interventions, external review, isolated RSS and energy not measured"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
