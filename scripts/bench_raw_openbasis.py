"""Frozen synthetic structural discovery comparison with exact PR #58 baselines."""
import argparse
import json
import time
import numpy as np
from scipy.integrate import solve_ivp
from bench_raw_weak_discovery import T,DT,noise
from umsd.raw_weak_discovery import discover_raw
from umsd.raw_multiscale_discovery import discover_multiscale
from umsd.raw_openbasis_discovery import Law,discover_openbasis

TRUTH={
 "affine":Law("polynomial",0.,(.15,-.65,0.,0.)),
 "cubic":Law("polynomial",0.,(0.,-.35,0.,-.18)),
 "sine":Law("sin",1.5,(0.,0.,0.,0.,-.7)),
 "cosine":Law("cos",1.,(-.4,0.,0.,0.,.6)),
 "tanh":Law("tanh",1.5,(0.,0.,0.,0.,-.85)),
 "exponential":Law("expm1",-1.,(0.,0.,0.,0.,.45)),
 "rational_even":Law("rational",0.,(0.,-.8,0.,0.),(0.,.35)),
 "rational_mixed":Law("rational",0.,(.2,-.6,0.,0.),(.22,.25)),
}
NEGATIVE=("forced","flat","weak_excitation","nonsmooth")

def solve(rhs,init,reference):
    calls=0
    def f(t,u):
        nonlocal calls
        calls+=1
        if calls>10000 or not np.isfinite(u).all() or np.max(np.abs(u))>50: raise FloatingPointError
        return rhs(t,u)
    try: sol=solve_ivp(f,(T[0],T[-1]),[init],t_eval=T,rtol=2e-8,atol=1e-10,method="DOP853" if reference else "RK45")
    except (FloatingPointError,ValueError,OverflowError): return None
    return sol.y[0] if sol.success and len(sol.y[0])==len(T) else None

def traces(regime,rng):
    # Three diverse training initial states; heldout initial states distinct
    # and fifth spans wider amplitude. All models receive same raw arrays.
    initials=[rng.uniform(-1.7,-1.2),rng.uniform(1.2,1.7),rng.uniform(-.45,.45),
              rng.uniform(-1.9,1.9),rng.choice([-1.,1.])*rng.uniform(1.8,2.)]
    out=[]
    for init in initials:
        if regime in TRUTH:
            rhs=lambda t,u:TRUTH[regime].rhs(u)
            y=solve(rhs,init,True)
        elif regime=="forced":
            phase=rng.uniform(0,6)
            y=solve(lambda t,u:-.3*u+.8*np.sin(3*t+phase),init,True)
        elif regime=="flat": y=np.full(len(T),.4)
        elif regime=="weak_excitation": y=.4+1e-4*np.exp(-T)*rng.uniform(-1,1)
        else:
            # Piecewise exact trace: du/dt = -sgn(u)*sqrt(abs(u)).
            y=np.sign(init)*np.maximum(0,np.sqrt(abs(init))-T/2)**2
        if y is None: raise RuntimeError("truth integration failed: "+regime)
        out.append(y)
    return out

def experiment(seeds):
    rows=[]
    for regime in (*TRUTH,*NEGATIVE):
        modes=("clean","iid","correlated") if regime in TRUTH else ("clean",)
        for mode in modes:
            for seed in seeds:
                rng=np.random.default_rng(seed)
                clean=traces(regime,rng)
                raw=[noise(a,mode,rng) for a in clean[:4]]
                for method in ("strong","weak_gated","multiscale","openbasis"):
                    start=time.perf_counter()
                    if method=="openbasis":
                        r=discover_openbasis(tuple(raw[:3]),raw[3],dt=DT)
                        law=r.law; status=r.status; count=r.screened; finalists=r.finalists
                    else:
                        r=discover_multiscale(tuple(raw[:3]),raw[3],dt=DT,mode="local") if method=="multiscale" else discover_raw(tuple(raw[:3]),raw[3],dt=DT,method=method)
                        law=Law("polynomial",0.,r.coefficients);status=r.status;count=None;finalists=None
                    elapsed=time.perf_counter()-start
                    row=dict(regime=regime,noise=mode,seed=seed,method=method,status=status,
                             law=None if law is None else dict(family=law.family,scale=law.scale,coefficients=law.coefficients,denominator=law.denominator),
                             seconds=elapsed,screened=count,finalists=finalists)
                    if regime in TRUTH:
                        target=TRUTH[regime]
                        support=law is not None and law.family==target.family and law.scale==target.scale and np.array_equal(np.array(law.coefficients)!=0,np.array(target.coefficients)!=0) and np.array_equal(np.array(law.denominator)!=0,np.array(target.denominator)!=0)
                        ce=None
                        if support:
                            a=np.array(law.coefficients+law.denominator);b=np.array(target.coefficients+target.denominator)
                            ce=float(np.linalg.norm(a-b)/np.linalg.norm(b))
                        pred=solve(lambda t,u:law.rhs(u),clean[4][0],False) if status=="ADMITTED" and law is not None else None
                        rmse=None if pred is None else float(np.sqrt(np.mean((pred-clean[4])**2))/max(np.std(clean[4]),1e-12))
                        row.update(support=bool(support),coefficient_error=ce,rollout_rmse=rmse,
                                   success=bool(status=="ADMITTED" and support and ce is not None and ce<.15 and rmse is not None and rmse<.15))
                    rows.append(row)
    return rows

def summarize(rows):
    out={}
    for m in ("strong","weak_gated","multiscale","openbasis"):
        p=[r for r in rows if r["method"]==m and "success" in r]
        n=[r for r in rows if r["method"]==m and "success" not in r]
        out[m]=dict(total=len(p),success=sum(r["success"] for r in p),
          wrong_admissions=sum(r["status"]=="ADMITTED" and not r["support"] for r in p),
          negative_admissions=sum(r["status"]=="ADMITTED" for r in n),negatives=len(n),
          median_seconds=float(np.median([r["seconds"] for r in p])),
          panels={k:[sum(r["success"] for r in p if pred(r)),sum(pred(r) for r in p)] for k,pred in (
          ("polynomial",lambda r:TRUTH[r["regime"]].family=="polynomial"),
          ("polynomial_clean",lambda r:TRUTH[r["regime"]].family=="polynomial" and r["noise"]=="clean"),
          ("rational",lambda r:TRUTH[r["regime"]].family=="rational"),
          ("nonpolynomial",lambda r:TRUTH[r["regime"]].family not in ("polynomial","rational")),
          ("clean",lambda r:r["noise"]=="clean"),("iid",lambda r:r["noise"]=="iid"),("correlated",lambda r:r["noise"]=="correlated"))})
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);p.add_argument("--start",type=int,required=True);p.add_argument("--seeds",type=int,required=True)
    a=p.parse_args();rows=experiment(range(a.start,a.start+a.seeds));s=summarize(rows)
    with open(a.out,"w") as f:json.dump(dict(summary=s,trials=rows),f,indent=2,allow_nan=False)
    print(json.dumps(s,indent=2))
