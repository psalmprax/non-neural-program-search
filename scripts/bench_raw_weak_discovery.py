"""Frozen synthetic raw-trace benchmark against the exact stage STLSQ."""
import argparse
import json
import time
import numpy as np
from scipy.integrate import solve_ivp
from scipy.ndimage import gaussian_filter
from umsd.raw_weak_discovery import discover_raw

T = np.linspace(0, 3, 151)
X = np.arange(48) * 2*np.pi/48
DT = T[1]-T[0]
DX = X[1]-X[0]
K = np.fft.fftfreq(len(X), DX / (2*np.pi))
TRUTH = {
    "decay": (0., -.65, 0., 0.),
    "logistic": (0., .9, -.8, 0.),
    "advection": (0.,0.,0.,0.,-.45,.11),
    "fisher": (0.,.65,-.7,0.,0.,.08),
}


def solve(c, init, pde, reference):
    def rhs(t,u):
        y = c[0] + c[1]*u + c[2]*u*u + c[3]*u*u*u
        if pde:
            if reference:
                f = np.fft.fft(u)
                ux = np.fft.ifft(1j*K*f).real
                uxx = np.fft.ifft(-K*K*f).real
            else:
                # Independent 4th-order finite-difference discretization.
                a,b,d,e = [np.roll(u,s) for s in (2,1,-1,-2)]
                ux = (a-8*b+8*d-e)/(12*DX)
                uxx = (-a+16*b-30*u+16*d-e)/(12*DX**2)
            y = y + c[4]*ux + c[5]*uxx
        return y
    sol = solve_ivp(rhs, (T[0],T[-1]), np.atleast_1d(init), t_eval=T,
                    rtol=2e-8, atol=1e-10, method="DOP853" if reference else "RK45")
    if not sol.success or sol.y.shape[1] != len(T):
        return None
    return sol.y.T if pde else sol.y[0]


def traces(regime, rng):
    pde = regime in ("advection","fisher")
    c = TRUTH.get(regime, TRUTH["decay"])
    out = []
    for i in range(5):
        if pde:
            base = rng.uniform(.25,.7)
            init = base + .15*np.sin(X+rng.uniform(0,6)) + .1*np.cos(2*X+rng.uniform(0,6)) + .04*np.sin(3*X+rng.uniform(0,6))
            y = solve(c, init, True, True)
        elif regime == "random":
            y = rng.normal(0,1,len(T))
        elif regime == "flat":
            y = np.full(len(T), .4)
        elif regime == "hidden":
            # independent hidden oscillator state and varying phases generate
            # mutually incompatible scalar trajectories; no autonomous u'=f(u).
            y = .4+.35*np.sin(2.1*T+rng.uniform(0,6))
        else:
            y = solve(c, [rng.uniform(.12,1.4)], False, True)
        out.append(y)
    return out, pde


def noise(a, mode, rng):
    if mode == "clean": return a.copy()
    eps = rng.normal(size=a.shape)
    sd = max(np.std(a),1e-12)
    if mode == "iid": return a + .03*sd*eps
    eps = gaussian_filter(eps, 2, mode="nearest")
    eps /= max(np.std(eps),1e-12)
    return a + .05*sd*(.5+np.abs(a)/max(np.max(np.abs(a)),1e-12))*eps


def experiment(seeds, challenger="weak"):
    trials=[]
    for regime in (*TRUTH,"random","flat","hidden"):
        modes = ("clean","iid","correlated") if regime in TRUTH else ("clean",)
        for mode in modes:
            for seed in seeds:
                rng=np.random.default_rng(seed)
                traces_clean,pde=traces(regime,rng)
                raw=[noise(a,mode,rng) for a in traces_clean[:4]]
                for method in ("strong",challenger):
                    begin=time.perf_counter()
                    r=discover_raw(tuple(raw[:3]),raw[3],dt=DT,dx=DX if pde else None,method=method)
                    elapsed=time.perf_counter()-begin
                    row=dict(regime=regime,noise=mode,seed=seed,method=method,
                             status=r.status,threshold=r.threshold,validation=r.validation_error,
                             coefficients=r.coefficients,seconds=elapsed)
                    if regime in TRUTH:
                        c=np.array(r.coefficients); target=np.array(TRUTH[regime])
                        ce=float(np.linalg.norm(c-target)/np.linalg.norm(target))
                        support=bool(np.array_equal(c!=0,target!=0))
                        # Never pass the untouched initial condition/trace to the fitter.
                        predicted=solve(c,traces_clean[4][0],pde,False) if r.status=="ADMITTED" else None
                        rmse=None if predicted is None else float(np.sqrt(np.mean((predicted-traces_clean[4])**2))/max(np.std(traces_clean[4]),1e-12))
                        row.update(support=support,coefficient_error=ce,rollout_rmse=rmse,
                                   success=bool(r.status=="ADMITTED" and support and ce<.15 and rmse is not None and rmse<.15))
                    trials.append(row)
    return trials


def summarize(rows, challenger="weak"):
    pos=[r for r in rows if r["regime"] in TRUTH]
    neg=[r for r in rows if r["regime"] not in TRUTH]
    strong=[r for r in pos if r["method"]=="strong"]; weak=[r for r in pos if r["method"]==challenger]
    delta=np.array([int(w["success"])-int(s["success"]) for s,w in zip(strong,weak)])
    rng=np.random.default_rng(20270102)
    ci=np.quantile(rng.choice(delta,(10000,len(delta)),replace=True).mean(axis=1),[.025,.975])
    out={}
    for m in ("strong",challenger):
        p=[r for r in pos if r["method"]==m]; n=[r for r in neg if r["method"]==m]
        out[m]={"positive_count":len(p),"success":sum(r["success"] for r in p),
                "admissions":sum(r["status"]=="ADMITTED" for r in p),
                "support_correct":sum(r["support"] for r in p),"negative_count":len(n),
                "negative_admissions":sum(r["status"]=="ADMITTED" for r in n),
                "median_sec":float(np.median([r["seconds"] for r in p]))}
    ratio=out[challenger]["median_sec"]/out["strong"]["median_sec"]
    return dict(methods=out,paired_ci=ci.tolist(),delta=float(delta.mean()),median_ratio=ratio,
                passes_bounded_gate=bool(ci[0]>0 and out[challenger]["negative_admissions"]<=out["strong"]["negative_admissions"] and ratio<=2),
                default_promoted=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--out",required=True); p.add_argument("--seeds",type=int,default=12)
    p.add_argument("--start",type=int,default=20270102); p.add_argument("--challenger",choices=("weak","weak_corrected","weak_gated"),default="weak"); args=p.parse_args()
    rows=experiment(range(args.start,args.start+args.seeds),args.challenger)
    result=dict(summary=summarize(rows,args.challenger),trials=rows)
    with open(args.out,"w") as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result["summary"],indent=2))
