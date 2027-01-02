"""Prospective paired raw multiscale challenger; inherits PR #58 sealed cases."""
import argparse
import json
import time
import numpy as np
from bench_raw_weak_discovery import T, X, DT, DX, TRUTH, traces, noise, solve
from umsd.raw_weak_discovery import discover_raw
from umsd.raw_multiscale_discovery import discover_multiscale


def experiment(seeds,modes):
    trials=[]
    for regime in (*TRUTH,"random","flat","hidden"):
        noises=("clean","iid","correlated") if regime in TRUTH else ("clean",)
        for n in noises:
            for seed in seeds:
                rng=np.random.default_rng(seed)
                clean,pde=traces(regime,rng)
                raw=[noise(a,n,rng) for a in clean[:4]]
                for method in ("strong","weak_gated",*modes):
                    start=time.perf_counter()
                    args=dict(dt=DT,dx=DX if pde else None)
                    if method in ("local","spectral"):
                        r=discover_multiscale(tuple(raw[:3]),raw[3],mode=method,**args)
                    else:
                        r=discover_raw(tuple(raw[:3]),raw[3],method=method,**args)
                    elapsed=time.perf_counter()-start
                    row=dict(regime=regime,noise=n,seed=seed,method=method,status=r.status,
                             coefficients=r.coefficients,validation=r.validation_error,seconds=elapsed)
                    if regime in TRUTH:
                        c=np.array(r.coefficients); target=np.array(TRUTH[regime])
                        ce=float(np.linalg.norm(c-target)/np.linalg.norm(target))
                        support=bool(np.array_equal(c!=0,target!=0))
                        predicted=solve(c,clean[4][0],pde,False) if r.status=="ADMITTED" else None
                        rmse=None if predicted is None else float(np.sqrt(np.mean((predicted-clean[4])**2))/max(np.std(clean[4]),1e-12))
                        row.update(support=support,coefficient_error=ce,rollout_rmse=rmse,
                                   success=bool(r.status=="ADMITTED" and support and ce<.15 and rmse is not None and rmse<.15))
                    trials.append(row)
    return trials


def summarize(rows,modes):
    result={}
    for m in ("strong","weak_gated",*modes):
        pos=[r for r in rows if r["method"]==m and "success" in r]
        neg=[r for r in rows if r["method"]==m and "success" not in r]
        result[m]=dict(total=len(pos),success=sum(r["success"] for r in pos),
             wrong_admissions=sum(r["status"]=="ADMITTED" and not r["support"] for r in pos),
             negative_admissions=sum(r["status"]=="ADMITTED" for r in neg),negatives=len(neg),
             median_seconds=float(np.median([r["seconds"] for r in pos])),
             panels={n:sum(r["success"] for r in pos if r["noise"]==n) for n in ("clean","iid","correlated")})
    for m in modes:
        paired={}
        for seed in sorted(set(r["seed"] for r in rows)):
            w=[r for r in rows if r["method"]=="weak_gated" and r["seed"]==seed and r["noise"]=="correlated"]
            v=[r for r in rows if r["method"]==m and r["seed"]==seed and r["noise"]=="correlated"]
            paired[seed]=np.mean([int(a["success"])-int(b["success"]) for a,b in zip(v,w)])
        rng=np.random.default_rng(20270901)
        ci=np.quantile(rng.choice(list(paired.values()),(10000,len(paired)),replace=True).mean(axis=1),[.025,.975])
        r=result[m]; strong=result["strong"]; weak=result["weak_gated"]
        r.update(correlated_delta_ci=ci.tolist(),cost_ratio_strong=r["median_seconds"]/strong["median_seconds"],
                 passes_gate=bool(r["panels"]["clean"]>=strong["panels"]["clean"] and ci[0]>0
                   and r["success"]>=weak["success"] and r["negative_admissions"]==0 and
                   r["wrong_admissions"]<=strong["wrong_admissions"] and r["median_seconds"]<=2*strong["median_seconds"]))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",required=True); p.add_argument("--start",type=int,required=True)
    p.add_argument("--seeds",type=int,required=True); p.add_argument("--mode",nargs="+",choices=("local","spectral"),required=True)
    a=p.parse_args()
    rows=experiment(range(a.start,a.start+a.seeds),a.mode)
    s=summarize(rows,a.mode)
    with open(a.out,"w") as f: json.dump(dict(summary=s,trials=rows),f,indent=2,allow_nan=False)
    print(json.dumps(s,indent=2))
