"""Disjoint operator-support and coefficient challenge; no fitter modification."""
import argparse
import json
import numpy as np
from scipy.integrate import solve_ivp
import bench_raw_multiscale_discovery as bench
from bench_raw_weak_discovery import T,X,solve

OOD={
    "affine_decay": (.17,-.87,0.,0.),
    "cubic_decay": (0.,-.3,0.,-.6),
    "bistable": (0.,-.15,.6,-.45),
    "diffusion": (0.,0.,0.,0.,0.,.16),
    "advection_reaction": (0.,-.28,0.,0.,.32,.07),
    "cubic_reaction_diffusion": (0.,.31,0.,-.42,0.,.12),
}


def ood_traces(regime,rng):
    c=OOD.get(regime)
    pde=c is not None and len(c)==6
    out=[]
    for i in range(5):
        if c is None:
            if regime=="random":
                y=rng.normal(0,1,len(T))
            elif regime=="flat":
                y=np.full(len(T),.4)
            else:
                phase=rng.uniform(0,6)
                init=rng.uniform(.15,1.3)
                # Omitted external forcing creates trajectories inconsistent
                # with one scalar autonomous model.
                def rhs(t,u): return -.3*u+.8*np.sin(3*t+phase)
                y=solve_ivp(rhs,(T[0],T[-1]),[init],t_eval=T,rtol=2e-8,atol=1e-10,method="DOP853").y[0]
        elif pde:
            base=rng.uniform(.25,.7)
            init=base+.12*np.sin(X+rng.uniform(0,6))+.09*np.cos(2*X+rng.uniform(0,6))+.05*np.sin(4*X+rng.uniform(0,6))
            y=solve(c,init,True,True)
        else:
            y=solve(c,[rng.uniform(.12,1.4)],False,True)
        out.append(y)
    return out,pde

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args()
    # Bench's hidden negative is now an independent forced system.
    bench.TRUTH=OOD
    bench.traces=ood_traces
    rows=bench.experiment(range(20271101,20271107),["local"])
    summary=bench.summarize(rows,["local"])
    with open(a.out,"w") as f: json.dump(dict(summary=summary,trials=rows),f,indent=2,allow_nan=False)
    print(json.dumps(summary,indent=2))
