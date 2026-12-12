"""Public structural representation experiment 004, not blind science."""
import itertools
import json
import random
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from .axiom_quotient import ARMS, acquire, replay, solve, verify, validate, source_id, digest

PROTOCOL="ODE-X-QUOTIENT-DEVELOPMENT-004"
FAMILIES=((101,(1,2,-1)),(307,(2,-1,1)),(911,(1,-1,2)))

def datasets(seed,a):
    rng=random.Random(seed)
    def coord(x):
        return sum(v*w for v,w in zip(a,x))
    def distinct(n,low,high):
        out=[]
        seen=set()
        while len(out)<n:
            x=tuple(rng.randint(low,high) for _ in range(3))
            t=coord(x)
            if t not in seen:
                out.append(x)
                seen.add(t)
        return tuple(out)
    def cubic(x,k,b,c):
        t=coord(x)
        return k*t**3+b*t+c
    ds=[]
    # Each source contains only five observations, four distinct projected
    # coordinates, and a single controlled collision. The two independent
    # displacement families are each repeated on two distinct source tasks.
    displacements=((a[1],-a[0],0),(a[2],0,-a[0]))
    for i in range(4):
        base=distinct(4,-5,5)
        d=displacements[i//2]
        shifted=tuple(v+w for v,w in zip(base[0],d))
        xs=base+(shifted,)
        ds.append(tuple((x,cubic(x,i+1,i+2,i-3)) for x in xs))
    tasks=[]
    for i in range(8):
        n=(4,5,6,7)[i%4]
        train=distinct(n,10,20)
        test=distinct(5,-20,-10)
        # New coefficients and a new observation region; no target label
        # or projection is supplied to solve or acquire.
        k=rng.choice((-3,-2,-1,1,2,3))
        b=rng.randint(-6,6)
        c=rng.randint(-20,20)
        f=lambda x:cubic(x,k,b,c)
        tasks.append((f"ridge-{i}",tuple((x,f(x)) for x in train),tuple((x,f(x)) for x in test)))
    # Full-rank dense cubic design for an unrelated function.
    xs=tuple((10+i,10+j,10+k) for i,j,k in itertools.product(range(4),repeat=3) if i+j+k<=3)
    test=((20,21,22),(17,19,23),(-3,4,5))
    f=lambda x:x[0]*x[1]+x[2]**2+3*x[0]**3
    tasks.append(("dense-unrelated",tuple((x,f(x)) for x in xs),tuple((x,f(x)) for x in test)))
    # Only three observations: no unique projected cubic.
    train=distinct(3,10,20)
    test=distinct(5,-20,-10)
    f=lambda x:cubic(x,2,1,3)
    tasks.append(("insufficient",tuple((x,f(x)) for x in train),tuple((x,f(x)) for x in test)))
    # A shift in the generating law at evaluation; no fit may be promoted.
    train=distinct(7,10,20)
    test=distinct(5,-20,-10)
    tasks.append(("regime-change",tuple((x,f(x)) for x in train),tuple((x,f(x)+1) for x in test)))
    # A coordinate collision contradicting the inherited ridge representation.
    train=distinct(4,10,20)
    shifted=tuple(v+w for v,w in zip(train[0],displacements[0]))
    tasks.append(("broken-invariance",tuple((x,f(x)) for x in train)+((shifted,f(shifted)+1),),
                  tuple((x,f(x)) for x in test)))
    return tuple(ds),tuple(tasks)

def session(arm,sources,tasks):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    sources=tuple(validate(r) for r in sources)
    tasks=tuple((name,validate(train),validate(test)) for name,train,test in tasks)
    if not 1<=len(tasks)<=64 or len({name for name,_,_ in tasks})!=len(tasks):
        raise ValueError("invalid tasks")
    if any({x for x,_ in train}&{x for x,_ in test} for _,train,test in tasks):
        raise ValueError("evaluation overlap")
    if {source_id(r) for r in sources}&{source_id(train) for _,train,_ in tasks}:
        raise ValueError("source/target duplication")
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    memory=None
    selected=None
    if arm in ("successful","joint_ridge","obstruction"):
        memory=acquire(sources,arm)
        with TemporaryDirectory() as d:
            p=Path(d)/"memory.json"
            p.write_text(json.dumps(memory,sort_keys=True),encoding="utf-8")
            selected=replay(json.loads(p.read_text(encoding="utf-8")),sources)
    acquisition_cpu=time.process_time_ns()-cpu
    records=[]
    for name,train,test in tasks:
        report=solve(train,arm,selected)
        outcome=verify(report,train,test)
        records.append(dict(report,task=name,verification=outcome,
                            n_training=len(train),n_evaluation=len(test),
                            evidence_sha256=digest([train,test])))
    return dict(arm=arm,selected=list(selected) if selected else None,memory=memory,
                acquisition_cpu_ns=acquisition_cpu,total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,records=records)

def benchmark(rounds=3):
    if type(rounds) is not int or not 1<=rounds<=6:
        raise ValueError("invalid rounds")
    sessions=[]
    manifest={}
    for seed,a in FAMILIES:
        sources,tasks=datasets(seed,a)
        manifest[str(seed)]=dict(source_sha256=digest(sources),task_sha256=digest(tasks))
        for i in range(rounds):
            order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
            for arm in order:
                sessions.append(dict(session(arm,sources,tasks),seed=seed,round=i))
    summary={}
    for arm in ARMS:
        runs=[s for s in sessions if s["arm"]==arm]
        rows=[r for s in runs for r in s["records"]]
        summary[arm]=dict(
            directions={str(seed):next(s["selected"] for s in runs if s["seed"]==seed) for seed,_ in FAMILIES},
            matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rows),
            ridge_matches=sum(r["verification"]=="EVALUATION_MATCH" and r["task"].startswith("ridge-") for r in rows),
            mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rows),
            abstentions=sum(r["verification"]=="ABSTAIN" for r in rows),
            training_mismatches=sum(r["verification"]=="TRAINING_MISMATCH" for r in rows),
            median_acquisition_cpu_ns=statistics.median(s["acquisition_cpu_ns"] for s in runs),
            median_total_cpu_ns=statistics.median(s["total_cpu_ns"] for s in runs),
            median_total_wall_ns=statistics.median(s["total_wall_ns"] for s in runs))
    # Compare coverage on the very same tasks, rather than calling an
    # abstaining method faster at equivalent mathematical work.
    comparisons={}
    for arm in ("dense","direct_ridge","successful","joint_ridge"):
        pairs=[]
        for s in sessions:
            if s["arm"]!="obstruction":
                continue
            t=next(t for t in sessions if t["arm"]==arm and t["seed"]==s["seed"] and t["round"]==s["round"])
            pairs.append(([r["verification"] for r in s["records"]]==[r["verification"] for r in t["records"]],
                          s["total_cpu_ns"]/max(1,t["total_cpu_ns"])))
        comparisons[arm]=dict(matched_outcomes=all(v for v,_ in pairs),
                              median_cpu_ratio=statistics.median(r for _,r in pairs))
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,manifest=manifest,
                summary=summary,comparisons=comparisons,sessions=sessions,
                limitations=["public constructed collision interventions and ridge polynomials",
                             "bounded integer direction meta-grammar and cubic degree supplied",
                             "collision equality does not prove a global symmetry",
                             "joint bounded search is not an optimized general ridge recovery algorithm",
                             "no independent scientific adjudication or inferential uncertainty",
                             "source generation, validation, interpreter startup and report aggregation excluded",
                             "no isolated RSS or energy"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
