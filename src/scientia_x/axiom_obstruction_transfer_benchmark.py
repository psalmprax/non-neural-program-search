"""Public ODE-X 002 transfer study; acquisition, persistence and audit included."""
from pathlib import Path
from tempfile import TemporaryDirectory
import itertools
import json
import statistics
import time
from .axiom_obstruction_transfer import (
    DIM, ARMS, acquire, replay, solve, verify, validate, digest, source_id,
)

PROTOCOL="ODE-X-TRANSFER-DEVELOPMENT-002"

def points(shift=0):
    zero=(0,)*DIM
    base=[zero]
    for i in range(DIM):
        for sign in (-1,1):
            base.append(tuple(sign if j==i else 0 for j in range(DIM)))
    for i,j in itertools.combinations(range(DIM),2):
        base.append(tuple(1 if k in (i,j) else 0 for k in range(DIM)))
    return tuple(tuple(v+shift for v in x) for x in base)

def observations(xs, terms, bias):
    return tuple((x,bias+sum((i+1)*v for i,v in enumerate(x))+
                  sum(c*x[i]*x[j] for i,j,c in terms)) for x in xs)

def sources():
    specs=(((0,2,2),),((0,2,-3),),((1,3,4),),((1,3,-2),),(),((0,2,1),(1,3,1)))
    return tuple(observations(points(i-3),terms,i) for i,terms in enumerate(specs))

def fixtures():
    evaluation=((3,-2,4,0),(-3,4,2,-1),(5,3,-2,4))
    specs=(
        ("transfer-a",((0,2,5),)),("transfer-b",((1,3,-5),)),
        ("transfer-mixed",((0,2,3),(1,3,7))),
        ("unrelated-square",((3,3,2),)),("unrelated-cross",((0,3,-4),)),
        ("static-square",((0,0,3),)),("affine",()),
        ("transfer-shifted",((0,2,-7),)),
    )
    for i,(name,terms) in enumerate(specs):
        yield name,observations(points(i+7),terms,i),observations(evaluation,terms,i)
    # A finite alias outside the declared polynomial grammar, deliberate negative.
    train=tuple((x,x[0]**3) for x in points())
    test=tuple((x,x[0]**3) for x in evaluation)
    yield "cubic-alias",train,test
    yield "rank-deficient",observations(points()[:3],(),0),observations(evaluation,(),0)
    # Redundant extra observation contradicts the unique full quadratic.
    train=observations(points(),(),0)+(((2,2,2,2),999),)
    yield "outside-grammar",train,observations(evaluation,(),0)

def session(arm,source_rows,tasks):
    source_rows=tuple(validate(r) for r in source_rows)
    tasks=tuple((name,validate(train),validate(test)) for name,train,test in tasks)
    if len({name for name,_,_ in tasks})!=len(tasks) or not 1<=len(tasks)<=64:
        raise ValueError("invalid task set")
    if any({x for x,_ in train}&{x for x,_ in test} for _,train,test in tasks):
        raise ValueError("training/evaluation overlap")
    if {source_id(r) for r in source_rows}&{source_id(train) for _,train,_ in tasks}:
        raise ValueError("source/target duplication")
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    selected=()
    memory=None
    before=time.perf_counter_ns()
    if arm in ("successful","obstruction"):
        memory=acquire(source_rows,arm)
        # Actual persistence and reload, not merely an in-memory object copy.
        with TemporaryDirectory() as d:
            path=Path(d)/"memory.json"
            path.write_text(json.dumps(memory,sort_keys=True),encoding="utf-8")
            selected=replay(json.loads(path.read_text(encoding="utf-8")),source_rows)
    acquisition_ns=time.perf_counter_ns()-before
    records=[]
    for name,train,test in tasks:
        before=time.perf_counter_ns()
        report=solve(train,arm,selected)
        search_ns=time.perf_counter_ns()-before
        before=time.perf_counter_ns()
        outcome=verify(report,train,test)
        verification_ns=time.perf_counter_ns()-before
        records.append(dict(report,task=name,verification=outcome,
                            search_ns=search_ns,verification_ns=verification_ns,
                            evidence_sha256=digest([train,test])))
    total=time.perf_counter_ns()-start
    return dict(arm=arm,selected=[list(k) for k in selected],memory=memory,
                acquisition_ns=acquisition_ns,total_wall_ns=total,
                total_cpu_ns=time.process_time_ns()-cpu,
                overhead_ns=total-acquisition_ns-sum(r["search_ns"]+r["verification_ns"] for r in records),
                records=records)

def benchmark(rounds=5):
    if type(rounds) is not int or not 1<=rounds<=20:
        raise ValueError("invalid rounds")
    src=sources()
    tasks=tuple(fixtures())
    sessions=[]
    for i in range(rounds):
        order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
        for arm in order:
            sessions.append(dict(session(arm,src,tasks),round=i))
    summary={}
    for arm in ARMS:
        ss=[s for s in sessions if s["arm"]==arm]
        rows=[r for s in ss for r in s["records"]]
        summary[arm]=dict(selected=ss[0]["selected"],
            matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rows),
            mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rows),
            abstentions=sum(r["verification"]=="ABSTAIN" for r in rows),
            training_mismatches=sum(r["verification"]=="TRAINING_MISMATCH" for r in rows),
            fallback_count=sum(r["fallback"] for r in rows),
            median_acquisition_ns=statistics.median(s["acquisition_ns"] for s in ss),
            median_total_cpu_ns=statistics.median(s["total_cpu_ns"] for s in ss),
            median_total_wall_ns=statistics.median(s["total_wall_ns"] for s in ss))
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,source_sha256=digest(src),
                fixture_sha256=digest(tasks),summary=summary,sessions=sessions,
                limitations=["public quadratic feature meta-grammar","no frozen independent families",
                             "small hand-designed full-rank training designs",
                             "per-task logical caps not matched physical CPU budgets",
                             "source generation and external review excluded",
                             "no peak RSS or energy","replay is not externally anchored",
                             "finite agreement is not a theorem or scientific promotion"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
