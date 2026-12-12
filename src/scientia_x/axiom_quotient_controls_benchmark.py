"""Public ODE-X 004B: stronger controls and witness-contamination stress."""
import json
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from .axiom_quotient import solve,verify,digest,source_id,validate
from .axiom_quotient_benchmark import datasets,FAMILIES
from .axiom_quotient_controls import ARMS,acquire_control,replay_control

PROTOCOL="ODE-X-QUOTIENT-CONTROLS-DEVELOPMENT-004B"
REGIMES=("clean","accidental_collision","nonrepeated_witnesses")

def source_regime(seed,a,regime):
    src,tasks=datasets(seed,a)
    if regime=="clean":
        return src,tasks
    if regime=="accidental_collision":
        # A non-injective but valid ridge polynomial has equal outputs for
        # opposite projected coordinates. This is not a symmetry displacement.
        xs=tuple((i,0,0) for i in (-1,0,1,3,5))
        extra=tuple((x,(a[0]*x[0])**2) for x in xs)
        return src+(extra,),tasks
    if regime=="nonrepeated_witnesses":
        return src[::2],tasks
    raise ValueError("invalid regime")

def session(arm,source_rows,tasks):
    source_rows=tuple(validate(r) for r in source_rows)
    tasks=tuple((name,validate(train),validate(test)) for name,train,test in tasks)
    if not 1<=len(tasks)<=64 or len({name for name,_,_ in tasks})!=len(tasks):
        raise ValueError("invalid tasks")
    if any({x for x,_ in train}&{x for x,_ in test} for _,train,test in tasks):
        raise ValueError("evaluation overlap")
    if {source_id(r) for r in source_rows}&{source_id(train) for _,train,_ in tasks}:
        raise ValueError("source/target duplication")
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    memory=acquire_control(source_rows,arm)
    with TemporaryDirectory() as d:
        path=Path(d)/"memory.json"
        path.write_text(json.dumps(memory,sort_keys=True),encoding="utf-8")
        selected=replay_control(json.loads(path.read_text(encoding="utf-8")),source_rows)
    acquisition_cpu=time.process_time_ns()-cpu
    records=[]
    for name,train,test in tasks:
        # Use the same frozen representation and identical target solver for
        # all three acquisition methods. No target labels enter acquisition.
        report=solve(train,"obstruction",selected)
        outcome=verify(report,train,test)
        records.append(dict(report,task=name,verification=outcome,
                            evidence_sha256=digest([train,test])))
    return dict(arm=arm,selected=list(selected) if selected else None,memory=memory,
                acquisition_cpu_ns=acquisition_cpu,total_cpu_ns=time.process_time_ns()-cpu,
                total_wall_ns=time.perf_counter_ns()-start,records=records)

def benchmark(rounds=3):
    if type(rounds) is not int or not 1<=rounds<=6:
        raise ValueError("invalid rounds")
    sessions=[]
    manifest={}
    for regime in REGIMES:
        for seed,a in FAMILIES:
            src,tasks=source_regime(seed,a,regime)
            manifest[f"{regime}:{seed}"]=dict(source_sha256=digest(src),task_sha256=digest(tasks))
            for i in range(rounds):
                order=ARMS[i%len(ARMS):]+ARMS[:i%len(ARMS)]
                for arm in order:
                    sessions.append(dict(session(arm,src,tasks),regime=regime,seed=seed,round=i))
    summary={}
    comparisons={}
    for regime in REGIMES:
        subset=[s for s in sessions if s["regime"]==regime]
        summary[regime]={}
        comparisons[regime]={}
        for arm in ARMS:
            ss=[s for s in subset if s["arm"]==arm]
            rows=[r for s in ss for r in s["records"]]
            summary[regime][arm]=dict(
                directions={str(seed):next(s["selected"] for s in ss if s["seed"]==seed) for seed,_ in FAMILIES},
                ridge_matches=sum(r["verification"]=="EVALUATION_MATCH" and r["task"].startswith("ridge-") for r in rows),
                matches=sum(r["verification"]=="EVALUATION_MATCH" for r in rows),
                mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in rows),
                abstentions=sum(r["verification"]=="ABSTAIN" for r in rows),
                training_mismatches=sum(r["verification"]=="TRAINING_MISMATCH" for r in rows),
                median_acquisition_cpu_ns=statistics.median(s["acquisition_cpu_ns"] for s in ss),
                median_total_cpu_ns=statistics.median(s["total_cpu_ns"] for s in ss))
            if arm!="obstruction":
                ratios=[]
                matched=True
                for s in ss:
                    o=next(t for t in subset if t["arm"]=="obstruction" and
                           t["seed"]==s["seed"] and t["round"]==s["round"])
                    matched &= [r["verification"] for r in s["records"]]==[r["verification"] for r in o["records"]]
                    ratios.append(o["total_cpu_ns"]/max(1,s["total_cpu_ns"]))
                comparisons[regime][arm]=dict(matched_outcomes=matched,median_cpu_ratio=statistics.median(ratios))
    return dict(protocol=PROTOCOL,blind=False,rounds=rounds,manifest=manifest,
                summary=summary,comparisons=comparisons,sessions=sessions,
                limitations=["constructed public ridge families and collision interventions",
                             "same target tasks across regimes; repeated rounds not independent",
                             "finite validation does not certify invariance",
                             "only bounded linear coordinates and cubic links",
                             "no optimized native or external independent baselines",
                             "source generation and validation excluded; no isolated RSS or energy"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
