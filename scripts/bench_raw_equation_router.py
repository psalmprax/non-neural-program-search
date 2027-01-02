"""New coefficient and noise OOD panel; fixed prior discovery gates retained."""
import argparse
import json
import time
import numpy as np
from bench_raw_openbasis import T, DT, solve
from umsd.raw_openbasis_discovery import Law,discover_openbasis
from umsd.raw_multiscale_discovery import discover_multiscale
from umsd.raw_equation_router import discover_routed

BASE={
 "linear":Law("polynomial",0.,(0.,-.7,0.,0.)),
 "affine":Law("polynomial",0.,(.18,-.72,0.,0.)),
 "quadratic":Law("polynomial",0.,(.13,-.65,-.08,0.)),
 "cubic":Law("polynomial",0.,(0.,-.48,0.,-.14)),
 "sine":Law("sin",1.,(0.,0.,0.,0.,-.62)),
 "cosine":Law("cos",1.5,(-.35,0.,0.,0.,.48)),
 "tanh":Law("tanh",2.,(0.,0.,0.,0.,-.73)),
 "exponential":Law("expm1",.5,(0.,0.,0.,0.,-.9)),
 "rational_even":Law("rational",0.,(0.,-.72,0.,0.),(0.,.5)),
 "rational_mixed":Law("rational",0.,(.14,-.59,0.,0.),(.12,.38)),
}
NEGATIVE=("forced","flat","weak_excitation","nonsmooth","offgrid_freq")

def data(regime,rng):
    law=None
    if regime in BASE:
        base=BASE[regime]
        c=np.array(base.coefficients)*rng.uniform(.87,1.13,len(base.coefficients))
        q=np.array(base.denominator)*rng.uniform(.87,1.13,2)
        law=Law(base.family,base.scale,tuple(c),tuple(q))
    initials=[rng.uniform(-1.6,-1.15),rng.uniform(1.15,1.6),rng.uniform(-.45,.45),
              rng.uniform(-1.8,1.8),rng.choice([-1.,1.])*rng.uniform(1.81,2.)]
    out=[]
    for init in initials:
        if law is not None: y=solve(lambda t,u:law.rhs(u),init,True)
        elif regime=="forced":
            phase=rng.uniform(0,6);y=solve(lambda t,u:-.3*u+.8*np.sin(3*t+phase),init,True)
        elif regime=="flat": y=np.full(len(T),.4)
        elif regime=="weak_excitation": y=.4+1e-4*np.exp(-T)*rng.uniform(-1,1)
        elif regime=="nonsmooth": y=np.sign(init)*np.maximum(0,np.sqrt(abs(init))-T/2)**2
        else: y=solve(lambda t,u:-.7*np.sin(1.3*u),init,True)
        if y is None: raise RuntimeError("truth integration failure "+regime)
        out.append(y)
    return law,out

def noise(a,mode,rng):
    if mode=="clean":return a.copy()
    eps=rng.normal(size=len(a));sd=max(np.std(a),1e-12)
    if mode=="iid":return a+.03*sd*eps
    # Previously unseen observation process: stationary AR(1) + heteroscedasticity.
    for j in range(1,len(a)):eps[j]=.8*eps[j-1]+.6*eps[j]
    eps/=max(np.std(eps),1e-12)
    return a+.04*sd*(.5+np.abs(a)/max(np.max(np.abs(a)),1e-12))*eps

def experiment(seeds,modes):
    rows=[]
    for regime in (*BASE,*NEGATIVE):
        noises=("clean","iid","ar1") if regime in BASE else ("clean",)
        for n in noises:
            for seed in seeds:
                rng=np.random.default_rng(seed);truth,clean=data(regime,rng)
                raw=[noise(a,n,rng) for a in clean[:4]]
                for method in ("multiscale","openbasis",*modes):
                    start=time.perf_counter()
                    if method=="multiscale":
                        r=discover_multiscale(tuple(raw[:3]),raw[3],dt=DT,mode="local")
                        law=Law("polynomial",0.,r.coefficients);route="polynomial";screened=None
                    elif method=="openbasis":
                        r=discover_openbasis(tuple(raw[:3]),raw[3],dt=DT)
                        law=r.law;route="open";screened=r.screened
                    else:
                        r=discover_routed(tuple(raw[:3]),raw[3],dt=DT,mode=method)
                        law=r.law;route=r.route;screened=r.screened
                    seconds=time.perf_counter()-start
                    row=dict(regime=regime,noise=n,seed=seed,method=method,status=r.status,route=route,
                             seconds=seconds,screened=screened,law=None if law is None else dict(family=law.family,scale=law.scale,coefficients=law.coefficients,denominator=law.denominator))
                    if truth is not None:
                        support=law is not None and law.family==truth.family and law.scale==truth.scale and np.array_equal(np.array(law.coefficients)!=0,np.array(truth.coefficients)!=0) and np.array_equal(np.array(law.denominator)!=0,np.array(truth.denominator)!=0)
                        ce=None
                        if support: ce=float(np.linalg.norm(np.array(law.coefficients+law.denominator)-np.array(truth.coefficients+truth.denominator))/np.linalg.norm(truth.coefficients+truth.denominator))
                        pred=solve(lambda t,u:law.rhs(u),clean[4][0],False) if r.status=="ADMITTED" and law is not None else None
                        rmse=None if pred is None else float(np.sqrt(np.mean((pred-clean[4])**2))/max(np.std(clean[4]),1e-12))
                        row.update(support=bool(support),coefficient_error=ce,rollout_rmse=rmse,
                                   truth=dict(family=truth.family,scale=truth.scale,coefficients=truth.coefficients,denominator=truth.denominator),
                                   success=bool(r.status=="ADMITTED" and support and ce is not None and ce<.15 and rmse is not None and rmse<.15))
                    rows.append(row)
    return rows

def summarize(rows,modes):
    out={}
    for m in ("multiscale","openbasis",*modes):
        p=[r for r in rows if r["method"]==m and "success" in r];n=[r for r in rows if r["method"]==m and "success" not in r]
        out[m]=dict(total=len(p),success=sum(r["success"] for r in p),
          wrong_admissions=sum(r["status"]=="ADMITTED" and not r["support"] for r in p),
          negative_admissions=sum(r["status"]=="ADMITTED" for r in n),negatives=len(n),
          median_seconds=float(np.median([r["seconds"] for r in p])),
          total_seconds=sum(r["seconds"] for r in p),route_poly=sum(r["route"]=="polynomial" for r in p),
          panels={k:[sum(r["success"] for r in p if f(r)),sum(f(r) for r in p)] for k,f in (
          ("polynomial",lambda r:BASE[r["regime"]].family=="polynomial"),
          ("polynomial_clean",lambda r:BASE[r["regime"]].family=="polynomial" and r["noise"]=="clean"),
          ("rational",lambda r:BASE[r["regime"]].family=="rational"),
          ("nonpolynomial",lambda r:BASE[r["regime"]].family not in ("polynomial","rational")),
          ("clean",lambda r:r["noise"]=="clean"),("iid",lambda r:r["noise"]=="iid"),("ar1",lambda r:r["noise"]=="ar1"))})
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);p.add_argument("--start",type=int,required=True);p.add_argument("--seeds",type=int,required=True);p.add_argument("--mode",nargs="+",choices=("fast_open","router"),required=True)
    a=p.parse_args();rows=experiment(range(a.start,a.start+a.seeds),a.mode);s=summarize(rows,a.mode)
    with open(a.out,"w") as f:json.dump(dict(summary=s,trials=rows),f,indent=2,allow_nan=False)
    print(json.dumps(s,indent=2))
