"""Public ODE-X 003: paired acquisition-inclusive prefix comparisons."""
import json
import random
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from .axiom_factor_cache import ARMS, FactorCache, cached_solve
from .axiom_obstruction_transfer import acquire, replay, verify, validate, source_id, digest
from .axiom_obstruction_transfer_benchmark import points, sources

PROTOCOL="ODE-X-AMORTIZATION-DEVELOPMENT-003"
SEEDS=(101,307,911)
REGIMES=("repeated_design","changing_design")
PREFIXES=(8,16,32,64)
THRESHOLD=0.20

def stream(seed,regime):
    if regime not in REGIMES or type(seed) is not int:
        raise ValueError("invalid stream")
    rng=random.Random(seed)
    for i in range(PREFIXES[-1]):
        shift=7 if regime=="repeated_design" else 7+i
        xs=points(shift)
        evaluation=((shift+3,shift-2,shift+4,shift),
                    (shift-3,shift+4,shift+2,shift-1),
                    (shift+5,shift+3,shift-2,shift+4))
        a=[rng.randint(-9,9) for _ in range(5)]
        c=rng.choice(tuple(range(-7,0))+tuple(range(1,8)))
        mode=i%8
        terms=(((0,2,c),),((1,3,c),),((0,2,c),(1,3,-c)),
               ((3,3,c),),(),(),(),())[mode]
        def f(x):
            return a[0]+sum(v*z for v,z in zip(a[1:],x))+sum(v*x[j]*x[k] for j,k,v in terms)
        if mode==5:
            # Cubic alias: all training first-coordinate offsets are -1,0,1.
            def f(x):
                return (x[0]-shift)**3+a[0]
        if mode==6:
            xs=xs[:3]
        train=tuple((x,f(x)) for x in xs)
        if mode==7:
            extra=(shift+2,)*4
            train+=((extra,f(extra)+1),)
        yield f"{i:02d}",train,tuple((x,f(x)) for x in evaluation)

def session(arm,source_rows,tasks):
    tasks=tuple((name,validate(train),validate(test)) for name,train,test in tasks)
    source_rows=tuple(validate(r) for r in source_rows)
    if len(tasks)!=PREFIXES[-1] or len({name for name,_,_ in tasks})!=len(tasks):
        raise ValueError("invalid task stream")
    if any({x for x,_ in train}&{x for x,_ in test} for _,train,test in tasks):
        raise ValueError("training/evaluation overlap")
    if {source_id(r) for r in source_rows}&{source_id(train) for _,train,_ in tasks}:
        raise ValueError("source/target duplication")
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    cache=FactorCache()
    selected=()
    memory=None
    if arm in ("cached_successful","cached_obstruction"):
        memory=acquire(source_rows,arm.removeprefix("cached_"))
        with TemporaryDirectory() as d:
            path=Path(d)/"memory.json"
            path.write_text(json.dumps(memory,sort_keys=True),encoding="utf-8")
            selected=replay(json.loads(path.read_text(encoding="utf-8")),source_rows)
    acquisition_cpu=time.process_time_ns()-cpu
    records=[]
    prefixes=[]
    for i,(name,train,test) in enumerate(tasks,1):
        report=cached_solve(train,arm,cache,selected)
        outcome=verify(report,train,test)
        records.append(dict(report,task=name,verification=outcome,
                            evidence_sha256=digest([train,test])))
        if i in PREFIXES:
            prefixes.append(dict(n=i,cpu_ns=time.process_time_ns()-cpu,
                                 wall_ns=time.perf_counter_ns()-start,
                                 matches=sum(r["verification"]=="EVALUATION_MATCH" for r in records),
                                 mismatches=sum(r["verification"]=="EVALUATION_MISMATCH" for r in records),
                                 abstentions=sum(r["verification"]=="ABSTAIN" for r in records),
                                 training_mismatches=sum(r["verification"]=="TRAINING_MISMATCH" for r in records),
                                 hits=cache.hits,misses=cache.misses,evictions=cache.evictions))
    return dict(arm=arm,selected=[list(k) for k in selected],memory=memory,
                acquisition_cpu_ns=acquisition_cpu,prefixes=prefixes,records=records)

def benchmark(rounds=3,seeds=SEEDS):
    seeds=tuple(seeds)
    if type(rounds) is not int or not 1<=rounds<=6 or not 1<=len(seeds)<=8 or len(set(seeds))!=len(seeds):
        raise ValueError("invalid benchmark size")
    src=sources()
    sessions=[]
    for seed in seeds:
        for regime in REGIMES:
            tasks=tuple(stream(seed,regime))
            for i in range(rounds):
                shift=(i+seed)%len(ARMS)
                order=ARMS[shift:]+ARMS[:shift]
                for arm in order:
                    sessions.append(dict(session(arm,src,tasks),seed=seed,regime=regime,round=i))
    summary={}
    gates={}
    for regime in REGIMES:
        ss=[s for s in sessions if s["regime"]==regime]
        summary[regime]={}
        gates[regime]={}
        for n in PREFIXES:
            idx=PREFIXES.index(n)
            per={}
            for arm in ARMS:
                group=[s for s in ss if s["arm"]==arm]
                p=[s["prefixes"][idx] for s in group]
                per[arm]=dict(median_cpu_ns=statistics.median(v["cpu_ns"] for v in p),
                              median_wall_ns=statistics.median(v["wall_ns"] for v in p),
                              median_acquisition_cpu_ns=statistics.median(s["acquisition_cpu_ns"] for s in group),
                              matches=sum(v["matches"] for v in p),
                              mismatches=sum(v["mismatches"] for v in p),
                              abstentions=sum(v["abstentions"] for v in p),
                              training_mismatches=sum(v["training_mismatches"] for v in p),
                              median_hits=statistics.median(v["hits"] for v in p),
                              median_misses=statistics.median(v["misses"] for v in p))
            summary[regime][str(n)]=per
            # Compare matched session outcomes task-by-task, not aggregate counts.
            ratios=[]
            matched=True
            for seed in seeds:
                for i in range(rounds):
                    pair={s["arm"]:s for s in ss if s["seed"]==seed and s["round"]==i}
                    ref=[r["verification"] for r in pair["cached_full"]["records"][:n]]
                    matched &= all([r["verification"] for r in s["records"][:n]]==ref for s in pair.values())
                    best=min(s["prefixes"][idx]["cpu_ns"] for a,s in pair.items() if a!="cached_obstruction")
                    ratios.append(pair["cached_obstruction"]["prefixes"][idx]["cpu_ns"]/max(1,best))
            gates[regime][str(n)]=dict(matched_outcomes=matched,median_ratio_to_fastest_control=statistics.median(ratios),
                                       passes_development_threshold=bool(matched and statistics.median(ratios)<=1-THRESHOLD
                                                                         and per["cached_obstruction"]["training_mismatches"]==0))
    return dict(protocol=PROTOCOL,blind=False,seeds=list(seeds),rounds=rounds,
                threshold=THRESHOLD,source_sha256=digest(src),
                stream_digests={f"{s}:{r}":digest(tuple(stream(s,r))) for s in seeds for r in REGIMES},
                summary=summary,gates=gates,sessions=sessions,
                limitations=["public synthetic streams, one quadratic grammar",
                             "same seed rounds are dependent, no inferential confidence interval",
                             "cache capacity 16, exact input-coordinate reuse only",
                             "no translated-design factorization or optimized native baseline",
                             "CPU includes acquisition, cache, solve, verification and record hashing",
                             "source generation, task validation, interpreter startup and final report excluded",
                             "no independent scientific validation, energy or isolated RSS"])

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
